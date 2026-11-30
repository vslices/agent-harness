"""Bounded single-response intervention on a recorded local tool-return boundary.

Replaying an observable request is not restoring hidden model state. No tool
handler, agent graph, recorded command, remote endpoint or external action runs.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import hashlib
import json
import math
import os
import random
import re
import time
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from .lab import strict_json
from .local_config import local_origin, verify_local_models
from .replay import load_trace, require

FORMAT = 'agent-harness-counterfactual-v1'
CONDITIONS = ('original', 'withheld', 'alternative')
SCHEMA_PATH = Path(__file__).resolve().parents[1] / 'contracts' / 'capabilities.schema.json'
TOOLS = {'list_capabilities', 'delegate', 'matching_lines'}
CAPABILITIES = {'research': 'ResearchResult', 'extract': 'ExtractionResult'}
BODY_KEYS = {'model', 'messages', 'tools', 'tool_choice', 'parallel_tool_calls', 'stream', 'temperature',
             'max_tokens', 'seed', 'reasoning_effort', 'keep_alive', 'top_p', 'stop', 'presence_penalty',
             'frequency_penalty', 'response_format', 'n'}
MESSAGE_KEYS = {'role', 'content', 'name', 'tool_call_id', 'tool_calls', 'reasoning', 'reasoning_content', 'refusal'}


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, value):
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as f:
        f.write(canonical(value) + b'\n')
        f.flush()
        os.fsync(f.fileno())


def text_content(value):
    return value is None or isinstance(value, str) or (
        isinstance(value, list) and all(isinstance(p, dict) and set(p) == {'type', 'text'}
                                        and p['type'] == 'text' and isinstance(p['text'], str) for p in value))


def validate_wire(body):
    """A strict subset of current Harness principal requests; reject new surfaces."""
    require(isinstance(body, dict) and set(body) <= BODY_KEYS, 'Unsupported wire request fields')
    require(isinstance(body.get('model'), str) and bool(body['model']), 'Invalid wire model')
    require(body.get('stream', False) is False and body.get('n', 1) == 1, 'Only single nonstreaming responses')
    require(type(body.get('max_tokens')) is int and 0 < body['max_tokens'] <= 32768,
            'Wire request requires bounded max_tokens <= 32768')
    require(body.get('response_format', {'type': 'text'}) == {'type': 'text'}, 'Only principal text output')
    messages = body.get('messages')
    require(isinstance(messages, list) and bool(messages), 'Missing wire message history')
    for m in messages:
        require(isinstance(m, dict) and set(m) <= MESSAGE_KEYS
                and m.get('role') in ('system', 'developer', 'user', 'assistant', 'tool')
                and text_content(m.get('content')), 'Only known text-only message types')
        require(all(m.get(k) is None or isinstance(m[k], str)
                    for k in ('name', 'tool_call_id', 'reasoning', 'reasoning_content', 'refusal')),
                'Non-text message metadata')
        if 'tool_calls' in m:
            require(m['role'] == 'assistant' and isinstance(m['tool_calls'], list), 'Invalid tool-call history')
            for call in m['tool_calls']:
                require(isinstance(call, dict) and call.get('type') == 'function'
                        and isinstance(call.get('function'), dict)
                        and call['function'].get('name') in TOOLS
                        and isinstance(call['function'].get('arguments'), str)
                        and isinstance(call.get('id'), str), 'Unknown historical tool')
    tools = body.get('tools', [])
    require(isinstance(tools, list), 'Invalid tool catalog')
    for tool in tools:
        require(isinstance(tool, dict) and set(tool) == {'type', 'function'}
                and tool['type'] == 'function' and isinstance(tool['function'], dict)
                and tool['function'].get('name') in TOOLS, 'Only Harness function descriptions are allowed')
    choice = body.get('tool_choice', 'auto')
    require(choice in ('auto', 'none', 'required') if isinstance(choice, str) else
            isinstance(choice, dict) and choice.get('type') == 'function'
            and isinstance(choice.get('function'), dict) and choice['function'].get('name') in TOOLS,
            'Unknown tool-choice mode')
    return messages


def accepted_boundary(trace, sequence):
    require(trace.complete and trace.hash_verified and trace.header['mode'] == 'full',
            'Require complete hash-verified full trace')
    require(type(sequence) is int and 1 <= sequence <= len(trace.rows), 'Invalid delegation sequence')
    event = trace.rows[sequence - 1]
    data = event['data']
    require(event['kind'] == 'delegation_end' and event['scope']['role'] == 'principal'
            and data.get('outcome') == 'accepted' and data.get('capability') in CAPABILITIES
            and isinstance(data.get('result'), dict), 'Select an accepted principal delegation_end event')
    target = next((r for r in trace.rows[sequence:] if r['kind'] == 'wire_request'
                   and r['scope'] == event['scope']), None)
    require(target is not None, 'No following captured principal wire request')
    rid = target['data']['request_id']
    require(any(r['kind'] == 'model_response' and r['scope'] == target['scope']
                and r['data']['request_id'] == rid for r in trace.rows[target['seq']:]),
            'No observed original response at this boundary')
    body = target['data']['body']
    messages = validate_wire(body)
    require(body['model'] == target['scope']['model_id'], 'Wire model and trace scope disagree')
    call_id = data.get('tool_call_id')
    require(isinstance(call_id, str) and bool(call_id), 'Missing delegate tool call ID')
    indices = [i for i, m in enumerate(messages) if m['role'] == 'tool' and m.get('tool_call_id') == call_id]
    require(len(indices) == 1, 'Ambiguous or absent delegate tool return on wire')
    index = indices[0]
    require(isinstance(messages[index].get('content'), str)
            and strict_json(messages[index]['content']) == data['result'],
            'Wire return is not exactly the accepted structured contribution')
    calls = [call for m in messages[:index] if m['role'] == 'assistant' for call in m.get('tool_calls', [])
             if call['id'] == call_id]
    require(len(calls) == 1 and calls[0]['function']['name'] == 'delegate',
            'Missing or ambiguous original delegate call')
    return event, target, index


def build_plan(trace, sequence, alternative, hypothesis, repetitions=1, order_seed=42, seconds=180):
    require(isinstance(hypothesis, str) and bool(re.fullmatch(r'[A-Za-z0-9._-]{1,100}', hypothesis)),
            'Use a hypothesis ID, not a prompt')
    require(isinstance(alternative, dict), 'Alternative contribution must be a JSON object')
    require(type(repetitions) is int and 1 <= repetitions <= 100, 'Repetitions must be 1..100')
    require(type(order_seed) is int and type(seconds) in (int, float) and math.isfinite(seconds)
            and 0 < seconds <= 3600, 'Invalid seed/deadline')
    event, target, index = accepted_boundary(trace, sequence)
    data, body = event['data'], target['data']['body']
    identity = trace.header['identity']
    require(isinstance(identity.get('ollama_version'), str) and bool(identity['ollama_version']),
            'Source wire trace must record its Ollama version')
    models = [m for m in identity.get('models', []) if m.get('name') == body['model']]
    require(len(models) == 1 and isinstance(models[0].get('digest'), str) and bool(models[0]['digest']),
            'Source model digest missing or ambiguous')
    variants = {'original': copy.deepcopy(body), 'withheld': copy.deepcopy(body), 'alternative': copy.deepcopy(body)}
    variants['withheld']['messages'][index]['content'] = canonical(
        {'intervention': 'contribution withheld; no subordinate evidence provided'}).decode()
    variants['alternative']['messages'][index]['content'] = json.dumps(alternative, ensure_ascii=False,
                                                                        separators=(',', ':'), allow_nan=False)
    require(alternative != data['result'], 'Alternative must differ from original contribution')
    planned = [(rep, condition) for rep in range(repetitions) for condition in CONDITIONS]
    random.Random(order_seed).shuffle(planned)
    plan = {'format': FORMAT, 'hypothesis_id': hypothesis, 'source_trace_id': trace.header['trace_id'],
            'source_trace_sha256': trace.sha256, 'source_identity': identity, 'source_delegation_sequence': sequence,
            'source_wire_sequence': target['seq'], 'source_request_id': target['data']['request_id'],
            'tool_call_id': data['tool_call_id'], 'tool_message_index': index,
            'capability': data['capability'], 'model': models[0],
            'ollama_version': identity['ollama_version'], 'contract_sha256': file_hash(SCHEMA_PATH),
            'alternative': alternative, 'seconds': seconds, 'order_seed': order_seed, 'repetitions': repetitions,
            'trials': [{'index': i, 'repetition': rep, 'condition': condition, 'body_sha256': digest(variants[condition])}
                       for i, (rep, condition) in enumerate(planned)],
            'scope': 'one-new-principal-response-no-tool-execution',
            'limitations': ['Original control is a fresh inference, not restoration of model or cache state.',
                            'Withholding is a marked replacement of one tool result, not removal of delegation history.',
                            'Alternative is researcher-chosen; structure is validated, semantic truth is not presumed.',
                            'Subsequent tool proposals are retained but never executed; this is not full agent continuation.']}
    return plan, variants, data['result']


def verify_plan(plan, trace):
    try:
        rebuilt, variants, original = build_plan(trace, plan['source_delegation_sequence'], plan['alternative'],
                                                 plan['hypothesis_id'], plan['repetitions'], plan['order_seed'],
                                                 plan['seconds'])
    except (KeyError, TypeError) as exc:
        raise ValueError('Malformed counterfactual plan') from exc
    require(plan == rebuilt, 'Counterfactual plan does not match source evidence or design')
    return variants, original


async def execute(plan_path, trace_path, results_path, endpoint, *, evidence_kind='local-provider-unattested'):
    import httpx2
    from jsonschema import Draft202012Validator

    plan = strict_json(plan_path.read_text(encoding='utf-8'))
    require(isinstance(plan, dict) and plan.get('format') == FORMAT, 'Unsupported counterfactual plan')
    trace = load_trace(trace_path, plan['source_trace_sha256'])
    variants, original = verify_plan(plan, trace)
    # No model invocation before all interventions pass the original response contract.
    schema = strict_json(SCHEMA_PATH.read_text(encoding='utf-8'))[CAPABILITIES[plan['capability']]]
    validator = Draft202012Validator(schema)
    require(validator.is_valid(original) and validator.is_valid(plan['alternative']),
            'Original/alternative contribution violates response schema')
    origin = local_origin(endpoint)
    require(evidence_kind in ('local-provider-unattested', 'scripted-test'), 'Unknown evidence classification')
    model = plan['model']['name']
    plan_hash = file_hash(plan_path)
    execution_id = uuid4().hex
    async with httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=plan['seconds']) as http:
        async def preflight():
            installed, = await verify_local_models(http, origin, model, require_principal_tools=True)
            require(asdict(installed) == plan['model'], 'Source model metadata changed')
            response = await http.get(origin + '/api/version')
            response.raise_for_status()
            require(response.json()['version'] == plan['ollama_version'], 'Ollama version changed')
        await preflight()
        with os.fdopen(os.open(results_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as stream:
            previous = None
            for trial in plan['trials']:
                started = time.monotonic()
                result, error = None, None
                try:
                    await preflight()
                    response = await http.post(origin + '/v1/chat/completions', json=variants[trial['condition']],
                                               headers={'Authorization': 'Bearer local-only'})
                    response.raise_for_status()
                    received = strict_json(response.text)
                    require(isinstance(received, dict) and received.get('model') == model
                            and isinstance(received.get('choices'), list) and len(received['choices']) == 1,
                            'Unexpected model response')
                    result = received
                except Exception as exc:
                    error = type(exc).__name__
                row = {'format': FORMAT, 'execution_id': execution_id, 'plan_sha256': plan_hash,
                       'source_trace_sha256': trace.sha256, 'hypothesis_id': plan['hypothesis_id'],
                       'evidence_kind': evidence_kind, 'trial': trial, 'elapsed_seconds': time.monotonic() - started,
                       'response': result, 'error': error, 'previous_sha256': previous,
                       'tool_execution': False, 'provider_may_still_be_running': error is not None}
                row['record_sha256'] = digest(row)
                stream.write(canonical(row) + b'\n')
                stream.flush()
                os.fsync(stream.fileno())
                previous = row['record_sha256']
                print(f"{trial['index'] + 1}/{len(plan['trials'])} {trial['condition']} error={error}")
                if error:
                    return 1
    return 0


def inspect_results(plan_path, results_path):
    plan = strict_json(plan_path.read_text(encoding='utf-8'))
    require(isinstance(plan, dict) and plan.get('format') == FORMAT, 'Unsupported counterfactual plan')
    previous, execution_id, rows, evidence_kind = None, None, [], None
    lines = results_path.read_bytes().splitlines(keepends=True)
    incomplete = bool(lines and not lines[-1].endswith(b'\n'))
    if incomplete:
        lines.pop()
    for i, line in enumerate(lines):
        row = strict_json(line.decode('utf-8'))
        require(isinstance(row, dict) and i < len(plan['trials']), 'Invalid counterfactual record')
        recorded = row.pop('record_sha256', None)
        require(digest(row) == recorded and row.get('previous_sha256') == previous
                and row.get('format') == FORMAT and row.get('plan_sha256') == file_hash(plan_path)
                and row.get('source_trace_sha256') == plan['source_trace_sha256']
                and row.get('hypothesis_id') == plan['hypothesis_id']
                and row.get('trial') == plan['trials'][i] and row.get('tool_execution') is False,
                'Counterfactual result lineage mismatch')
        require(isinstance(row.get('execution_id'), str) and row.get('evidence_kind') in
                ('scripted-test', 'local-provider-unattested'), 'Invalid result identity')
        execution_id = execution_id or row['execution_id']
        evidence_kind = evidence_kind or row['evidence_kind']
        require(execution_id == row['execution_id'] and evidence_kind == row['evidence_kind'],
                'Mixed result executions')
        require(not rows or rows[-1]['error'] is None, 'Unexpected result after stopped execution')
        previous = recorded
        response = row.get('response')
        choice = response['choices'][0] if response else {}
        message = choice.get('message') or {}
        rows.append({'trial': row['trial'], 'error': row['error'], 'elapsed_seconds': row['elapsed_seconds'],
                     'finish_reason': choice.get('finish_reason'), 'usage': response.get('usage') if response else None,
                     'proposed_tool_calls': len(message.get('tool_calls') or []), 'record_sha256': recorded})
    return {'format': FORMAT, 'hypothesis_id': plan['hypothesis_id'], 'plan_sha256': file_hash(plan_path),
            'source_trace_sha256': plan['source_trace_sha256'], 'evidence_kind': evidence_kind,
            'planned': len(plan['trials']), 'observed': len(rows), 'missing': len(plan['trials']) - len(rows),
            'incomplete_tail': incomplete, 'trials': rows, 'limitations': plan['limitations']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    p = commands.add_parser('plan')
    p.add_argument('--trace', type=Path, required=True)
    p.add_argument('--trace-sha256', required=True)
    p.add_argument('--delegation-sequence', type=int, required=True)
    p.add_argument('--alternative', type=Path, required=True)
    p.add_argument('--hypothesis', required=True)
    p.add_argument('--repetitions', type=int, default=1)
    p.add_argument('--order-seed', type=int, default=42)
    p.add_argument('--seconds', type=float, default=180)
    p.add_argument('--plan', type=Path, required=True)
    p = commands.add_parser('run')
    p.add_argument('--trace', type=Path, required=True)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--results', type=Path, required=True)
    p.add_argument('--endpoint', default='http://127.0.0.1:11434/v1')
    p = commands.add_parser('inspect')
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--results', type=Path, required=True)
    args = parser.parse_args()
    if args.action == 'plan':
        trace = load_trace(args.trace, args.trace_sha256)
        plan, _, _ = build_plan(trace, args.delegation_sequence,
                                strict_json(args.alternative.read_text(encoding='utf-8')),
                                args.hypothesis, args.repetitions, args.order_seed, args.seconds)
        write_new(args.plan, plan)
        return 0
    if args.action == 'run':
        return asyncio.run(execute(args.plan, args.trace, args.results, args.endpoint))
    print(json.dumps(inspect_results(args.plan, args.results), indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
