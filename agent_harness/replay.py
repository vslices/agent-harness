"""Offline inspection of observed agent behavior. Never executes recorded content."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .behavior import FORMAT, MODES
from .lab import strict_json

SCOPED = {'invocation_start', 'invocation_end', 'model_request', 'model_response', 'model_error',
          'delegation_start', 'delegation_end', 'wire_request'}
GLOBAL = {'trace_start', 'trace_end', 'capture_truncated'}
KINDS = SCOPED | GLOBAL | {'capture_error'}
METRICS = ('invocations', 'invocation_errors', 'model_requests', 'model_responses', 'model_errors',
           'text_parts', 'thinking_parts', 'thinking_nonempty_parts', 'function_tool_calls',
           'output_tool_calls', 'unknown_tool_calls', 'tool_returns', 'retried_tool_returns',
           'retry_feedback', 'unattributed_histories', 'delegations_started', 'delegations_accepted',
           'delegations_rejected', 'delegations_errored')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def is_text(value):
    return isinstance(value, str) and bool(value)


def check_reference(reference, mode):
    if mode == 'operational':
        require(reference is None, 'Operational result must not reference content')
        return
    require(mode in MODES[1:] and isinstance(reference, dict), 'Missing detailed trace reference')
    require(set(reference) == {'file', 'sha256', 'trace_id', 'mode', 'complete'}, 'Malformed trace reference')
    for key, pattern in [('file', r'[0-9a-f]{32}\.behavior\.jsonl'), ('sha256', r'[0-9a-f]{64}'),
                         ('trace_id', r'[0-9a-f]{32}')]:
        require(isinstance(reference[key], str) and bool(re.fullmatch(pattern, reference[key])),
                'Invalid trace reference field: ' + key)
    require(reference['mode'] == mode and type(reference['complete']) is bool, 'Trace mode/completeness mismatch')


@dataclass(frozen=True)
class Trace:
    rows: tuple[dict, ...]
    sha256: str
    complete: bool
    warnings: tuple[str, ...]
    hash_verified: bool

    @property
    def header(self):
        return self.rows[0]['data']

    @property
    def footer(self):
        return self.rows[-1]['data'] if self.rows[-1]['kind'] == 'trace_end' else None


def messages_shape(messages):
    require(isinstance(messages, list), 'Invalid message history')
    for message in messages:
        require(isinstance(message, dict) and message.get('kind') in ('request', 'response')
                and isinstance(message.get('parts'), list), 'Invalid native message')
        require(all(isinstance(part, dict) and is_text(part.get('part_kind')) for part in message['parts']),
                'Invalid native message part')


def scope_shape(scope):
    require(isinstance(scope, dict) and scope.get('role') in ('principal', 'research', 'extract')
            and all(is_text(scope.get(key)) for key in ('model_id', 'invocation_id', 'execution_id')),
            'Invalid execution scope')
    require(all(scope.get(key) is None or is_text(scope[key])
                for key in ('parent_id', 'tool_call_id', 'delegation_id')), 'Invalid execution linkage')


def load_trace(path: Path, expected_sha256=None):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None:
        require(digest == expected_sha256, 'Trace SHA-256 mismatch')
    lines = raw.splitlines(keepends=True)
    warnings = []
    if lines and not lines[-1].endswith(b'\n'):
        lines.pop()
        warnings.append('Incomplete final JSONL line excluded.')
    rows, last_elapsed = [], -1
    try:
        for i, line in enumerate(lines, 1):
            row = strict_json(line.decode('utf-8'))
            require(isinstance(row, dict) and set(row) == {'seq', 'elapsed_seconds', 'kind', 'scope', 'data'},
                    'Malformed trace event')
            require(type(row['seq']) is int and row['seq'] == i, 'Noncontiguous trace sequence')
            elapsed = row['elapsed_seconds']
            require(type(elapsed) in (int, float) and math.isfinite(elapsed)
                    and elapsed >= max(0, last_elapsed), 'Invalid trace clock')
            last_elapsed = elapsed
            require(row['kind'] in KINDS and isinstance(row['data'], dict), 'Invalid trace event kind/data')
            if row['kind'] in SCOPED or (row['kind'] == 'capture_error' and row['scope'] is not None):
                scope_shape(row['scope'])
            else:
                require(row['scope'] is None, 'Unexpected global event scope')
            rows.append(row)
        require(bool(rows) and rows[0]['kind'] == 'trace_start', 'Trace header missing')
        header = rows[0]['data']
        require(header.get('format') == FORMAT and header.get('mode') in MODES[1:]
                and is_text(header.get('trace_id')) and is_text(header.get('root_id'))
                and isinstance(header.get('identity'), dict), 'Unsupported trace header')
        require(not any(r['kind'] == 'trace_start' for r in rows[1:]), 'Duplicate trace header')
        require(not any(r['kind'] == 'trace_end' for r in rows[:-1]), 'Events after trace footer')
        footer = rows[-1]['data'] if rows[-1]['kind'] == 'trace_end' else None
        if footer is None:
            warnings.append('No completed trace footer.')
        else:
            require(all(type(footer.get(k)) is bool for k in ('complete', 'drained', 'truncated', 'capture_error')),
                    'Invalid trace footer')
            require(not footer['complete'] or (footer['drained'] and not footer['truncated'] and not footer['capture_error']),
                    'Contradictory trace completion flags')
            require(isinstance(footer.get('runtime_events'), list)
                    and all(isinstance(e, dict) and is_text(e.get('outcome')) for e in footer['runtime_events']),
                    'Invalid runtime outcome evidence')
            if not footer['complete']:
                warnings.append('Recorder marked capture incomplete.')
        if any(r['kind'] == 'capture_error' for r in rows):
            warnings.append('One or more events could not be serialized.')
        if any(r['kind'] == 'capture_truncated' for r in rows):
            warnings.append('Capture reached its byte limit.')
        problems = validate_lifecycle(rows, header)
        if footer and footer['complete']:
            require(not warnings and not problems, 'Complete trace contradicts incomplete evidence')
        warnings.extend(problems)
    except (KeyError, TypeError, OverflowError, UnicodeError) as exc:
        raise ValueError('Malformed trace event') from exc
    return Trace(tuple(rows), digest, bool(footer and footer['complete'] and not warnings),
                 tuple(dict.fromkeys(warnings)), expected_sha256 is not None)


def validate_lifecycle(rows, header):
    invocations, requests, delegations = {}, {}, {}
    ended, answered, delegation_ends = set(), set(), set()
    wire_ids = set()
    problems = []
    for row in rows:
        kind, scope, data = row['kind'], row['scope'], row['data']
        if kind not in SCOPED:
            continue
        iid = scope['invocation_id']
        if scope['role'] == 'principal':
            require(scope['execution_id'] == header['root_id'] and scope.get('parent_id') is None,
                    'Principal scope mismatch')
        else:
            require(scope.get('parent_id') == header['root_id'], 'Worker parent scope mismatch')
        if kind == 'invocation_start':
            require(iid not in invocations, 'Duplicate invocation ID')
            invocations[iid] = scope
            if scope['role'] != 'principal':
                link = delegations.get(scope.get('delegation_id'))
                if link is None:
                    problems.append('Worker invocation has no observed delegation start.')
                else:
                    parent, tool_call, capability = link
                    require(parent['execution_id'] == scope['parent_id'] and tool_call == scope.get('tool_call_id')
                            and capability == scope['role'], 'Worker/delegation linkage mismatch')
        elif iid not in invocations:
            problems.append('Event has no observed invocation start.')
        else:
            require(invocations[iid] == scope and iid not in ended, 'Invocation scope or ordering mismatch')
        if kind == 'invocation_end':
            require(iid not in ended, 'Duplicate invocation end')
            messages_shape(data['history'])
            start = data.get('new_message_start')
            require(start is None or (type(start) is int and 0 <= start <= len(data['history'])),
                    'Invalid new-message boundary')
            ended.add(iid)
        elif kind == 'model_request':
            rid = data['request_id']
            require(is_text(rid) and rid not in requests, 'Duplicate/invalid model request ID')
            messages_shape(data['messages'])
            for key in ('function_tools', 'output_tools'):
                require(isinstance(data[key], list) and all(isinstance(t, dict) and is_text(t.get('name'))
                        for t in data[key]), 'Invalid tool catalog')
            requests[rid] = scope
        elif kind == 'wire_request':
            rid = data['request_id']
            require(header['mode'] == 'full' and rid in requests and rid not in wire_ids and rid not in answered
                    and requests[rid] == scope and isinstance(data.get('body'), dict), 'Invalid wire request linkage')
            wire_ids.add(rid)
        elif kind in ('model_response', 'model_error'):
            rid = data['request_id']
            require(is_text(rid) and rid not in answered, 'Duplicate/invalid model response ID')
            if rid not in requests:
                problems.append('Model result has no observed request.')
            else:
                require(requests[rid] == scope, 'Model response scope mismatch')
            if kind == 'model_response':
                messages_shape([data['message']])
                require(data['message']['kind'] == 'response', 'Model response message kind mismatch')
            answered.add(rid)
        elif kind == 'delegation_start':
            did = data['delegation_id']
            require(scope['role'] == 'principal' and is_text(did) and did not in delegations,
                    'Invalid or duplicate delegation start')
            delegations[did] = (scope, data.get('tool_call_id'), data.get('capability'))
        elif kind == 'delegation_end':
            did = data['delegation_id']
            require(is_text(did) and did not in delegation_ends
                    and data.get('outcome') in ('accepted', 'rejected', 'error'), 'Invalid delegation result')
            if did not in delegations:
                problems.append('Delegation result has no observed start.')
            else:
                require(delegations[did] == (scope, data.get('tool_call_id'), data.get('capability')),
                        'Delegation result linkage mismatch')
            delegation_ends.add(did)
    for pending, message in [(set(invocations) - ended, 'One or more invocations have no recorded end.'),
                             (set(requests) - answered, 'One or more model requests have no recorded result.'),
                             (set(delegations) - delegation_ends, 'One or more delegation attempts have no recorded result.')]:
        if pending:
            problems.append(message)
    return problems


def new_messages(row):
    history = row['data']['history']
    start = row['data'].get('new_message_start')
    if start is not None:
        return history[start:], False
    matches = [m for m in history if m.get('run_id') == row['scope']['invocation_id']]
    return matches, bool(history and not matches)


def analyze(trace, *, timeline=True, show_content=False):
    per_role = defaultdict(Counter)
    tools, choices = Counter(), Counter()
    requests, chronology = {}, []
    for row in trace.rows:
        kind, scope, data = row['kind'], row['scope'], row['data']
        detail = {}
        if scope:
            role, model = scope['role'], scope['model_id']
            counts = per_role[(role, model)]
        if kind == 'model_request':
            counts['model_requests'] += 1
            requests[data['request_id']] = data
            detail = {'request_id': data['request_id'], 'history_messages': len(data['messages']),
                      'function_tools': [t['name'] for t in data['function_tools']],
                      'output_tools': [t['name'] for t in data['output_tools']], 'output_mode': data.get('output_mode')}
        elif kind == 'wire_request':
            detail = {'request_id': data['request_id'], 'body_captured': True}
        elif kind == 'model_response':
            counts['model_responses'] += 1
            request = requests.get(data['request_id'], {})
            functions = {t['name'] for t in request.get('function_tools', [])}
            outputs = {t['name'] for t in request.get('output_tools', [])}
            parts = []
            for part in data['message']['parts']:
                part_kind = part['part_kind']
                item = {'part_kind': part_kind}
                if part_kind == 'text':
                    counts['text_parts'] += 1
                elif part_kind == 'thinking':
                    counts['thinking_parts'] += 1
                    counts['thinking_nonempty_parts'] += is_text(part.get('content'))
                    item['content_captured'] = 'content' in part and not part.get('omitted')
                elif part_kind == 'tool-call':
                    name = part.get('tool_name')
                    name = name if is_text(name) else '<unknown>'
                    category = 'output' if name in outputs else 'function' if name in functions else 'unknown'
                    counts[category + '_tool_calls'] += 1
                    tools[(role, model, category, name)] += 1
                    item.update(tool_name=name, tool_call_id=part.get('tool_call_id'), category=category)
                    if name == 'delegate' and category == 'function':
                        args = part.get('args')
                        if isinstance(args, str):
                            try:
                                args = strict_json(args)
                            except ValueError:
                                args = None
                        chosen = args.get('capability') if isinstance(args, dict) else None
                        chosen = chosen if chosen in ('research', 'extract') else '<other-or-unparseable>'
                        choices[chosen] += 1
                        item['selected_capability'] = chosen
                if show_content:
                    for key in ('content', 'args'):
                        if key in part:
                            preview = json.dumps(part[key], ensure_ascii=True, allow_nan=False)
                            item[key + '_preview'] = preview[:240] + ('...' if len(preview) > 240 else '')
                parts.append(item)
            detail = {'request_id': data['request_id'], 'finish_reason': data['message'].get('finish_reason'), 'parts': parts}
        elif kind == 'model_error':
            counts['model_errors'] += 1
            detail = {'request_id': data['request_id'], 'error_type': data.get('error_type')}
        elif kind == 'invocation_start':
            counts['invocations'] += 1
        elif kind == 'invocation_end':
            counts['invocation_errors'] += data.get('native_error') is not None
            messages, unattributed = new_messages(row)
            counts['unattributed_histories'] += unattributed
            local = Counter()
            for message in messages:
                for part in message['parts']:
                    if part['part_kind'] == 'tool-return':
                        local['tool_returns'] += 1
                        local['retried_tool_returns'] += part.get('outcome') == 'retried'
                    elif part['part_kind'] in ('retry-feedback', 'retry-prompt'):
                        local['retry_feedback'] += 1
            counts.update(local)
            detail = {'native_error': data.get('native_error'), 'new_history_messages': len(messages),
                      'history_unattributed': unattributed, **local}
        elif kind == 'delegation_start':
            counts['delegations_started'] += 1
            detail = {'delegation_id': data['delegation_id'], 'tool_call_id': data.get('tool_call_id'),
                      'capability': data['capability'] if data.get('capability') in ('research', 'extract') else '<other>'}
        elif kind == 'delegation_end':
            outcome = data['outcome']
            counts['delegations_' + ('errored' if outcome == 'error' else outcome)] += 1
            detail = {'delegation_id': data['delegation_id'], 'tool_call_id': data.get('tool_call_id'),
                      'outcome': outcome, 'reason': data.get('reason')}
        elif kind == 'capture_error':
            detail = {'event': data.get('event'), 'error_type': data.get('error_type')}
        if timeline:
            chronology.append({'seq': row['seq'], 'elapsed_seconds': row['elapsed_seconds'],
                               'kind': kind, 'scope': scope, 'detail': detail})
    metrics = []
    for (role, model), counts in sorted(per_role.items()):
        item = {'role': role, 'model_id': model, **{key: counts[key] for key in METRICS}}
        if trace.header['mode'] == 'behavioral':
            item['thinking_nonempty_parts'] = None
        metrics.append(item)
    footer = trace.footer
    result = {
        'format': 'agent-harness-behavior-analysis-v1', 'trace_id': trace.header['trace_id'],
        'mode': trace.header['mode'], 'evidence_kind': trace.header['identity'].get('evidence_kind'),
        'sha256': trace.sha256, 'hash_verified': trace.hash_verified, 'complete': trace.complete,
        'warnings': list(trace.warnings), 'events_observed': len(trace.rows),
        'run_error': footer.get('error') if footer else None, 'run_footer_present': footer is not None,
        'runtime_outcomes': dict(Counter(e['outcome'] for e in footer['runtime_events'])) if footer else None,
        'by_role': metrics, 'observed_tool_calls': [
            {'role': role, 'model_id': model, 'category': category, 'tool': name, 'count': count}
            for (role, model, category, name), count in sorted(tools.items())],
        'observed_delegate_choices': dict(choices),
        'limitations': [
            'Observed messages and runtime actions do not reveal latent cognition or motives.',
            'Repeated history snapshots are not counted as new generations.',
            'Retries are counted in new native invocation histories; unattributed failed histories may undercount.',
            'Absent thinking content does not mean absence of reasoning.',
            'Accepted delegation is not proof of semantic correctness or use of the contribution.',
            'Capture may be incomplete even when the run succeeded; capture adds overhead.',
        ],
    }
    if timeline:
        result['timeline'] = chronology
    return result


def emit_json(value, output=None):
    text = json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False) + '\n'
    if output is None:
        print(text, end='')
    else:
        with output.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(text)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trace', type=Path, required=True)
    p.add_argument('--sha256')
    p.add_argument('--sequence', type=int, help='Inspect one exact normalized event')
    p.add_argument('--show-content', action='store_true', help='Include short model response previews')
    p.add_argument('--json-out', type=Path)
    args = p.parse_args()
    trace = load_trace(args.trace, args.sha256)
    if args.sequence is not None:
        require(1 <= args.sequence <= len(trace.rows), 'Sequence not present in trace')
        value = trace.rows[args.sequence - 1]
    else:
        value = analyze(trace, show_content=args.show_content)
    emit_json(value, args.json_out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
