from __future__ import annotations

import json

import pytest

from agent_harness.behavior import Recorder
from agent_harness.replay import analyze, check_reference, load_trace


def make_trace(path, mode='full', partial=False):
    rec = Recorder(path, mode, {'evidence_kind': 'scripted-test'})
    scope = {'role': 'principal', 'model_id': 'p', 'invocation_id': 'i', 'execution_id': rec.root_id,
             'parent_id': None, 'tool_call_id': None, 'delegation_id': None}
    request = {'kind': 'request', 'parts': [{'part_kind': 'user-prompt', 'content': 'private example'}]}
    response = {'kind': 'response', 'parts': [
        {'part_kind': 'thinking', **({'content': 'example thinking'} if mode == 'full' else {'omitted': True})},
        {'part_kind': 'text', 'content': 'example answer'}]}
    rec.record('invocation_start', scope, lambda: {})
    rec.record('model_request', scope, lambda: {'request_id': 'r1', 'messages': [request],
                                               'function_tools': [], 'output_tools': []})
    rec.record('model_response', scope, lambda: {'request_id': 'r1', 'message': response})
    if not partial:
        rec.record('invocation_end', scope, lambda: {'native_error': None, 'history': [request, response],
                                                     'new_message_start': 0})
        rec.finish(error=None, drained=True)
    rec.close()
    return rec


@pytest.mark.parametrize('mode,nonempty', [('behavioral', None), ('full', 1)])
def test_analysis_counts_only_new_responses_and_omits_content(tmp_path, mode, nonempty):
    rec = make_trace(tmp_path / 'test.behavior.jsonl', mode)
    trace = load_trace(rec.path, rec.reference()['sha256'])
    report = analyze(trace)
    assert report['complete'] and report['hash_verified']
    role, = report['by_role']
    assert role['model_requests'] == role['model_responses'] == role['text_parts'] == role['thinking_parts'] == 1
    assert role['thinking_nonempty_parts'] == nonempty
    assert 'private example' not in json.dumps(report)
    assert 'example answer' not in json.dumps(report)
    assert 'example answer' in json.dumps(analyze(trace, show_content=True))
    assert trace.rows[2]['data']['messages'][0]['parts'][0]['content'] == 'private example'


def test_interrupted_and_truncated_trace_is_not_complete(tmp_path):
    rec = make_trace(tmp_path / 'test.behavior.jsonl', partial=True)
    assert not load_trace(rec.path).complete
    lines = rec.path.read_bytes().splitlines(keepends=True)
    rec.path.write_bytes(b''.join(lines[:-1]) + b'{"partial":')
    trace = load_trace(rec.path)
    assert not trace.complete and any('Incomplete final' in w for w in trace.warnings)
    assert analyze(trace)['by_role'][0]['model_responses'] == 1


@pytest.mark.parametrize('mutation,message', [
    ('hash', 'SHA-256'), ('seq', 'sequence'), ('scope', 'scope'), ('unmatched', 'incomplete evidence'),
    ('footer', 'completion flags'),
])
def test_bad_trace_rejected(tmp_path, mutation, message):
    rec = make_trace(tmp_path / 'test.behavior.jsonl')
    rows = [json.loads(line) for line in rec.path.read_text().splitlines()]
    if mutation == 'seq':
        rows[1]['seq'] = 3
    elif mutation == 'scope':
        rows[3]['scope']['execution_id'] = 'forged'
    elif mutation == 'unmatched':
        rows[3]['data']['request_id'] = 'unknown'
    elif mutation == 'footer':
        rows[-1]['data']['truncated'] = True
    rec.path.write_text(''.join(json.dumps(row) + '\n' for row in rows) + (' ' if mutation == 'hash' else ''))
    with pytest.raises(ValueError, match=message):
        load_trace(rec.path, rec.reference()['sha256'] if mutation == 'hash' else None)


def test_reference_requires_mode_and_safe_filename(tmp_path):
    rec = make_trace(tmp_path / 'a.behavior.jsonl')
    ref = {**rec.reference(), 'file': 'a' * 32 + '.behavior.jsonl'}
    check_reference(ref, 'full')
    check_reference(None, 'operational')
    with pytest.raises(ValueError, match='Operational'):
        check_reference(ref, 'operational')
    with pytest.raises(ValueError, match='filename|field'):
        check_reference({**ref, 'file': '../private.jsonl'}, 'full')
