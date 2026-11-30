from __future__ import annotations

import copy
import json

import pytest

from agent_harness.behavior import Recorder
from agent_harness.counterfactual import build_plan, digest, inspect_results, validate_wire, verify_plan, write_new
from agent_harness.replay import load_trace


def fixture(path, *, version='synthetic'):
    original = {'constraints': [{'evidence': 'Name must be unique', 'rule': 'unique', 'kind': 'required'}],
                'unresolved': []}
    alternative = copy.deepcopy(original)
    alternative['constraints'][0]['rule'] = 'not unique'
    rec = Recorder(path, 'full', {'evidence_kind': 'scripted-test', 'ollama_version': version,
                                   'models': [{'name': 'p', 'digest': 'test', 'quantization': None,
                                               'parameter_size': None}]})
    scope = {'role': 'principal', 'model_id': 'p', 'invocation_id': 'i', 'execution_id': rec.root_id,
             'parent_id': None, 'tool_call_id': None, 'delegation_id': None}
    common = {'delegation_id': 'd', 'tool_call_id': 'call-1', 'capability': 'extract'}
    body = {'model': 'p', 'max_tokens': 100, 'temperature': 0, 'stream': False, 'seed': 42,
            'tools': [{'type': 'function', 'function': {'name': 'delegate', 'parameters': {}}}],
            'messages': [{'role': 'user', 'content': 'Name must be unique'},
                         {'role': 'assistant', 'content': None, 'tool_calls': [
                             {'id': 'call-1', 'type': 'function',
                              'function': {'name': 'delegate', 'arguments': '{}'}}]},
                         {'role': 'tool', 'tool_call_id': 'call-1', 'content': json.dumps(original)}]}
    rec.record('invocation_start', scope, lambda: {})
    rec.record('delegation_start', scope, lambda: {**common, 'payload': {'source': 'Name must be unique'}})
    rec.record('delegation_end', scope, lambda: {**common, 'outcome': 'accepted', 'result': original})
    rec.record('model_request', scope, lambda: {'request_id': 'r', 'messages': [], 'function_tools': [],
                                                'output_tools': []})
    rec.record('wire_request', scope, lambda: {'request_id': 'r', 'body': body})
    rec.record('model_response', scope, lambda: {'request_id': 'r', 'message': {'kind': 'response', 'parts': []}})
    rec.record('invocation_end', scope, lambda: {'history': [], 'new_message_start': 0, 'native_error': None})
    rec.finish(error=None, drained=True)
    rec.close()
    return rec, alternative, body


def test_variants_change_only_one_tool_return(tmp_path):
    rec, alternative, body = fixture(tmp_path / 'test.behavior.jsonl')
    trace = load_trace(rec.path, rec.reference()['sha256'])
    plan, variants, original = build_plan(trace, 4, alternative, 'H1', repetitions=2)
    assert variants['original'] == body
    assert len(plan['trials']) == 6 and len({t['body_sha256'] for t in plan['trials']}) == 3
    for key in ('withheld', 'alternative'):
        modified = copy.deepcopy(variants[key])
        modified['messages'][2]['content'] = body['messages'][2]['content']
        assert modified == body
    assert json.loads(variants['alternative']['messages'][2]['content']) == alternative
    assert verify_plan(plan, trace)[0] == variants
    persisted = tmp_path / 'persisted-plan.json'
    write_new(persisted, plan)
    assert verify_plan(json.loads(persisted.read_text()), trace)[0] == variants
    bad = copy.deepcopy(plan)
    bad['trials'][0]['body_sha256'] = 'forged'
    with pytest.raises(ValueError, match='does not match'):
        verify_plan(bad, trace)


def test_requires_verified_source_and_version(tmp_path):
    rec, alternative, _ = fixture(tmp_path / 'test.behavior.jsonl', version=None)
    with pytest.raises(ValueError, match='hash-verified'):
        build_plan(load_trace(rec.path), 4, alternative, 'H1')
    with pytest.raises(ValueError, match='Ollama version'):
        build_plan(load_trace(rec.path, rec.reference()['sha256']), 4, alternative, 'H1')


@pytest.mark.parametrize('mutate', [
    lambda b: b.update(stream=True),
    lambda b: b.update(web_search_options={}),
    lambda b: b.update(max_tokens=0),
    lambda b: b['messages'][0].update(content=[{'type': 'image_url', 'image_url': {'url': 'https://invalid'}}]),
    lambda b: b['tools'][0]['function'].update(name='shell'),
])
def test_reject_unbounded_or_unknown_wire_surface(tmp_path, mutate):
    _, _, body = fixture(tmp_path / 'test.behavior.jsonl')
    mutate(body)
    with pytest.raises(ValueError):
        validate_wire(body)


def test_inspect_partial_results_and_reject_tampering(tmp_path):
    rec, alternative, _ = fixture(tmp_path / 'test.behavior.jsonl')
    plan, _, _ = build_plan(load_trace(rec.path, rec.reference()['sha256']), 4, alternative, 'H1')
    path, results = tmp_path / 'plan.json', tmp_path / 'results.jsonl'
    write_new(path, plan)
    import hashlib
    row = {'format': plan['format'], 'execution_id': 'x', 'evidence_kind': 'scripted-test',
           'plan_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
           'source_trace_sha256': plan['source_trace_sha256'], 'hypothesis_id': 'H1',
           'trial': plan['trials'][0], 'error': None, 'response': {'choices': [{'finish_reason': 'tool_calls',
                     'message': {'tool_calls': [{}]}}]}, 'elapsed_seconds': 1, 'tool_execution': False,
           'previous_sha256': None}
    row['record_sha256'] = digest(row)
    results.write_text(json.dumps(row) + '\n{"partial":', encoding='utf-8')
    report = inspect_results(path, results)
    assert report['planned'] == 3 and report['observed'] == 1 and report['missing'] == 2
    assert report['incomplete_tail'] and report['trials'][0]['proposed_tool_calls'] == 1
    row['elapsed_seconds'] = 2
    results.write_text(json.dumps(row) + '\n')
    with pytest.raises(ValueError, match='lineage mismatch'):
        inspect_results(path, results)
