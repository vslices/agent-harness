from __future__ import annotations

import asyncio
import json

import pytest
from pydantic_ai import RequestUsage, UsageLimits
from pydantic_ai.messages import (ModelRequest, ModelResponse, TextPart, ThinkingPart,
                                  ToolCallPart, ToolReturnPart)
from pydantic_ai.models.function import FunctionModel

from agent_harness.agents import Harness
from agent_harness.behavior import capture_to
from agent_harness.runtime import Policy
from agent_harness.replay import analyze, load_trace


def response(*parts):
    return ModelResponse(parts=list(parts), usage=RequestUsage(input_tokens=10, output_tokens=2))


def make_harness(mode, *, invalid=False, failed=False):
    calls = []
    def principal(messages, info):
        calls.append('principal')
        returns = [p for m in messages if isinstance(m, ModelRequest) for p in m.parts
                   if isinstance(p, ToolReturnPart)]
        if not returns:
            return response(ThinkingPart('synthetic principal thinking'), ToolCallPart(
                'delegate', {'capability': 'extract', 'payload': {'source': 'Name must be unique'}},
                tool_call_id='delegate-1'))
        return response(TextPart('Integrated' if returns[-1].outcome == 'success' else 'Rejected'))
    attempts = 0
    def worker(messages, info):
        nonlocal attempts
        calls.append('extract')
        attempts += 1
        if failed:
            raise RuntimeError('synthetic private exception')
        value = {'constraints': [{'evidence': 'Name must be unique', 'rule': 'unique', 'kind': 'required'}],
                 'unresolved': []}
        if invalid and attempts == 1:
            value['constraints'][0]['kind'] = 'invalid-kind'
        return response(ThinkingPart('synthetic worker thinking'), ToolCallPart(info.output_tools[0].name, value))
    def forbidden(messages, info):
        pytest.fail('Unexpected research call')
    harness = Harness(FunctionModel(principal, model_name='principal'),
                      FunctionModel(forbidden, model_name='research'),
                      FunctionModel(worker, model_name='extract'), worker_output='tool', capture_mode=mode)
    return harness, calls


def run(harness, recorder=None):
    return asyncio.run(harness.run('synthetic task', policy=Policy(frozenset({'extract'})),
                                   limits=UsageLimits(request_limit=12, total_tokens_limit=1000),
                                   recorder=recorder))


@pytest.mark.parametrize('mode', ['behavioral', 'full'])
def test_native_capture_roles_linkage_retry_and_no_extra_requests(tmp_path, mode):
    harness, calls = make_harness(mode, invalid=True)
    with capture_to(tmp_path, mode, {'evidence_kind': 'scripted-test'}) as rec:
        result = run(harness, rec)
    assert result.output == 'Integrated' and result.error is None
    assert calls == ['principal', 'extract', 'extract', 'principal']
    assert rec.reference()['complete']
    raw = rec.path.read_text()
    records = [json.loads(line) for line in raw.splitlines()]
    responses = [row for row in records if row['kind'] == 'model_response']
    assert [r['scope']['role'] for r in responses] == calls
    worker = responses[1]['scope']
    assert worker['execution_id'] == result.events[0].execution_id
    assert worker['parent_id'] == rec.root_id and worker['tool_call_id'] == 'delegate-1'
    assert 'Name must be unique' in raw and 'invalid-kind' in raw
    worker_history = next(r['data']['history'] for r in records
                          if r['kind'] == 'invocation_end' and r['scope']['role'] == 'extract')
    assert any(p.get('part_kind') == 'tool-return' and p.get('outcome') == 'retried'
               for m in worker_history for p in m['parts'])
    started = next(r for r in records if r['kind'] == 'delegation_start')
    ended = next(r for r in records if r['kind'] == 'delegation_end')
    assert worker['delegation_id'] == started['data']['delegation_id'] == ended['data']['delegation_id']
    assert ended['data']['outcome'] == 'accepted'
    summary = analyze(load_trace(rec.path, rec.reference()['sha256']))
    assert summary['complete'] and summary['hash_verified']
    by_role = {item['role']: item for item in summary['by_role']}
    assert by_role['extract']['model_responses'] == 2
    assert by_role['extract']['retried_tool_returns'] == 1
    assert by_role['principal']['delegations_accepted'] == 1
    assert summary['observed_delegate_choices'] == {'extract': 1}
    assert by_role['extract']['thinking_nonempty_parts'] == (2 if mode == 'full' else None)
    assert ('synthetic worker thinking' in raw) == (mode == 'full')
    assert ('synthetic principal thinking' in raw) == (mode == 'full')
    assert records[-1]['data']['runtime_events'][-1]['outcome'] == 'succeeded'
    baseline, baseline_calls = make_harness('operational', invalid=True)
    control = run(baseline)
    assert baseline_calls == calls and control.output == result.output and control.counts == result.counts


def test_failed_worker_trace_keeps_error_and_principal_result(tmp_path):
    harness, calls = make_harness('full', failed=True)
    with capture_to(tmp_path, 'full', {}) as rec:
        turn = run(harness, rec)
    assert turn.output == 'Rejected' and calls == ['principal', 'extract', 'principal']
    records = [json.loads(line) for line in rec.path.read_text().splitlines()]
    assert any(r['kind'] == 'model_error' and r['scope']['role'] == 'extract' for r in records)
    assert 'synthetic private exception' not in rec.path.read_text()
    assert records[-1]['data']['runtime_events'][-1]['outcome'] == 'failed'
