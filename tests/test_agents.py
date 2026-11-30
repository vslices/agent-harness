from __future__ import annotations

import asyncio

import pytest
from pydantic_ai import RequestUsage, UsageLimits
from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import FunctionModel

from agent_harness.agents import Harness
from agent_harness.runtime import Policy


def returns(messages):
    return [part for message in messages if isinstance(message, ModelRequest)
            for part in message.parts if isinstance(part, ToolReturnPart)]


def response(part):
    return ModelResponse(parts=[part], usage=RequestUsage(input_tokens=10, output_tokens=2))


def models(choice, payload, *, bad_output=False, bad_evidence=False):
    called = []
    def research(messages, info):
        called.append('research')
        return response(ToolCallPart(info.output_tools[0].name, {
            'findings': [{'claim': 'a', 'evidence': 'b', 'confidence': 0.5}],
            'unresolved': [], 'status': 'invalid' if bad_output else 'partial',
        }))
    def extract(messages, info):
        called.append('extract')
        return response(ToolCallPart(info.output_tools[0].name, {
            'constraints': [{'evidence': 'invented' if bad_evidence else 'must be unique',
                             'rule': 'unique', 'kind': 'required'}], 'unresolved': [],
        }))
    def principal(messages, info):
        history = returns(messages)
        if not history:
            assert {t.name for t in info.function_tools} == {'list_capabilities', 'delegate'}
            return response(ToolCallPart('list_capabilities', {}))
        if history[-1].tool_name == 'list_capabilities':
            assert isinstance(history[-1].content, list)
            return response(ToolCallPart('delegate', {'capability': choice, 'payload': payload}))
        assert history[-1].tool_name == 'delegate'
        return response(TextPart('Integrated' if history[-1].outcome == 'success' else 'Rejected'))
    return Harness(FunctionModel(principal, model_name='principal-9b'),
                   FunctionModel(research, model_name='research-4b'),
                   FunctionModel(extract, model_name='extract-0.8b'), worker_output='tool'), called


def run(harness, allowed=frozenset({'research', 'extract'}), request_limit=12):
    return asyncio.run(harness.run('synthetic task', policy=Policy(allowed),
                                   limits=UsageLimits(request_limit=request_limit, total_tokens_limit=1000)))


@pytest.mark.parametrize('choice,payload', [('research', {'question': 'why?'}),
                                           ('extract', {'source': 'Name must be unique'})])
def test_model_selects_one_of_two_heterogeneous_workers(choice, payload):
    harness, called = models(choice, payload)
    turn = run(harness)
    assert turn.error is None and turn.output == 'Integrated'
    assert called == [choice]
    assert [e.outcome for e in turn.events] == ['started', 'succeeded']
    assert turn.model_usage[0].counts.requests == 3
    assert turn.model_usage[1].role == choice
    assert turn.model_usage[1].counts.requests == 1
    assert turn.counts.requests == 4
    assert turn.counts.input_tokens == 40
    assert turn.counts.output_tokens == 8


@pytest.mark.parametrize('choice,payload,allowed,reason', [
    ('research', {'question': ''}, frozenset({'research'}), 'invalid_request'),
    ('extract', {'source': 'Name must be unique'}, frozenset({'research'}), 'not_authorized'),
])
def test_model_cannot_bypass_contract_or_permission(choice, payload, allowed, reason):
    harness, called = models(choice, payload)
    turn = run(harness, allowed)
    assert turn.output == 'Rejected' and turn.error is None
    assert called == []
    assert turn.events[0].reason == reason


@pytest.mark.parametrize('choice,payload,kwargs', [
    ('research', {'question': 'x'}, {'bad_output': True}),
    ('extract', {'source': 'Name must be unique'}, {'bad_evidence': True}),
])
def test_invalid_or_ungrounded_worker_result_is_not_integrated(choice, payload, kwargs):
    harness, called = models(choice, payload, **kwargs)
    turn = run(harness)
    assert called and turn.output == 'Rejected' and turn.error is None
    assert turn.events[-1].outcome == 'failed'


def test_shared_native_request_budget_limits_worker():
    harness, called = models('research', {'question': 'x'})
    turn = run(harness, request_limit=2)
    assert turn.error == 'UsageLimitExceeded' and turn.output is None
    assert called == []
    assert turn.counts.requests == 2


@pytest.mark.parametrize('tools,review,requests', [(False, False, 1), (True, False, 1), (True, True, 2)])
def test_baseline_tool_exposure_and_shared_review_budget(tools, review, requests):
    calls = []
    def principal(messages, info):
        calls.append(messages)
        assert {t.name for t in info.function_tools} == ({'matching_lines'} if tools else set())
        return response(TextPart('Reviewed' if len(calls) == 2 else 'Initial'))
    def forbidden(messages, info):
        pytest.fail('Baseline must not delegate')
    harness = Harness(FunctionModel(principal), FunctionModel(forbidden), FunctionModel(forbidden),
                      worker_output='tool', delegation_tools=False, deterministic_tools=tools, self_review=review)
    turn = run(harness, frozenset())
    assert turn.error is None and turn.counts.requests == requests
    assert turn.output == ('Reviewed' if review else 'Initial')
    assert not turn.events


@pytest.mark.parametrize('mode', ['native', 'prompted', 'tool'])
def test_principal_accepts_external_output_contract(mode):
    import json
    from pydantic_ai.external_contracts import ExternalContract
    contract = ExternalContract('PilotResult', {'type': 'object', 'required': ['answer'],
                                 'additionalProperties': False, 'properties': {'answer': {'type': 'string'}}})
    def principal(messages, info):
        value = {'answer': 'valid'}
        return response(ToolCallPart(info.output_tools[0].name, value)) if mode == 'tool' else response(
            TextPart(json.dumps(value)))
    def forbidden(messages, info):
        pytest.fail('No worker allowed')
    h = Harness(FunctionModel(principal), FunctionModel(forbidden), FunctionModel(forbidden),
                delegation_tools=False, principal_contract=contract, principal_output_mode=mode,
                principal_output_retries=0)
    turn = run(h, frozenset())
    assert turn.error is None and json.loads(turn.output) == {'answer': 'valid'}
    assert turn.counts.requests == 1


def test_principal_contract_rejects_invalid_without_retry():
    from pydantic_ai.external_contracts import ExternalContract
    contract = ExternalContract('PilotResult', {'type': 'object', 'required': ['answer'],
                                 'additionalProperties': False, 'properties': {'answer': {'type': 'string'}}})
    def bad(messages, info):
        return response(TextPart('{"answer":1}'))
    h = Harness(FunctionModel(bad), FunctionModel(bad), FunctionModel(bad), delegation_tools=False,
                principal_contract=contract, principal_output_mode='native', principal_output_retries=0)
    turn = run(h, frozenset())
    assert turn.error is not None and turn.output is None and turn.counts.requests == 1
