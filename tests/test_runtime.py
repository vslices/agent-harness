from __future__ import annotations

import asyncio
from copy import deepcopy
from dataclasses import replace

import pytest

from agent_harness.runtime import Capability, DelegationRejected, Policy, Runtime, Scope


class TextContract:
    """Synthetic test double for the contract protocol, not a production validator."""

    schema = {'type': 'object', 'properties': {'text': {'type': 'string'}}, 'required': ['text']}

    def validate(self, value: object) -> dict:
        if not isinstance(value, dict) or set(value) != {'text'} or not isinstance(value['text'], str):
            raise ValueError('invalid text object')
        return deepcopy(value)


async def echo(scope: Scope, payload: dict) -> dict:
    return {'text': scope.model_id + ':' + payload['text']}


def cap(id='research', model='worker-4b', worker=echo, allowed=frozenset()):
    return Capability(id, f'{id} capability', model, TextContract(), TextContract(), worker, allowed)


def policy(*allowed, **kwargs):
    return Policy(frozenset(allowed), **kwargs)


async def rejected(code, call):
    with pytest.raises(DelegationRejected) as error:
        await call
    assert error.value.code == code


def test_discover_select_and_trace_heterogeneous_workers():
    async def run():
        runtime = Runtime([cap(), cap('extract', 'worker-0.8b'), cap('private')], policy('research', 'extract'))
        assert [c['id'] for c in runtime.list_capabilities()] == ['research', 'extract']
        assert await runtime.delegate('extract', {'text': 'task'}) == {'text': 'worker-0.8b:task'}
        assert await runtime.delegate('research', {'text': 'task'}) == {'text': 'worker-4b:task'}
        assert [e.outcome for e in runtime.events] == ['started', 'succeeded', 'started', 'succeeded']
        assert runtime.events[0].execution_id == runtime.events[1].execution_id
        assert runtime.events[0].execution_id != runtime.events[2].execution_id
        assert [runtime.events[i].model_id for i in (0, 2)] == ['worker-0.8b', 'worker-4b']
        assert 'task' not in repr(runtime.events)
    asyncio.run(run())


def test_reject_invalid_input_unauthorized_and_exhausted_budget_before_worker():
    async def run():
        invoked = 0
        async def worker(scope, payload):
            nonlocal invoked
            invoked += 1
            return payload
        runtime = Runtime([cap(worker=worker), cap('private', worker=worker)], policy('research', max_attempts=2))
        await rejected('not_authorized', runtime.delegate('private', {'text': 'x'}))
        await rejected('invalid_request', runtime.delegate('research', {'text': 3}))
        await rejected('attempt_budget', runtime.delegate('research', {'text': 'x'}))
        assert invoked == 0
        assert runtime.attempts == 2
        assert [e.reason for e in runtime.events] == ['not_authorized', 'invalid_request', 'attempt_budget']
    asyncio.run(run())


def test_reject_invalid_worker_result():
    async def run():
        async def bad(scope, payload):
            return {'text': 3}
        runtime = Runtime([cap(worker=bad)], policy('research'))
        await rejected('invalid_response', runtime.delegate('research', {'text': 'x'}))
        assert [e.outcome for e in runtime.events] == ['started', 'failed']
    asyncio.run(run())


def test_nested_permission_intersection_and_depth():
    async def run():
        seen = []
        async def child(scope, payload):
            seen.append(scope)
            await rejected('depth_budget', runtime.delegate('child', payload, parent=scope))
            return payload
        async def root(scope, payload):
            seen.append(scope)
            assert [c['id'] for c in runtime.list_capabilities(scope)] == ['child']
            await rejected('not_authorized', runtime.delegate('private', payload, parent=scope))
            return await runtime.delegate('child', payload, parent=scope)
        runtime = Runtime([
            cap('root', worker=root, allowed=frozenset({'child', 'private'})),
            cap('child', worker=child, allowed=frozenset({'child'})), cap('private'),
        ], policy('root', 'child', max_attempts=5, max_depth=2, max_concurrency=2))
        assert await runtime.delegate('root', {'text': 'x'}) == {'text': 'x'}
        assert seen[1].parent_id == seen[0].execution_id
        assert seen[1].depth == 2
        await rejected('invalid_parent', runtime.delegate('child', {'text': 'x'}, parent=seen[0]))
    asyncio.run(run())


def test_forged_parent_cannot_delegate():
    async def run():
        async def root(scope, payload):
            forged = replace(scope, allowed=frozenset({'private'}))
            await rejected('invalid_parent', runtime.delegate('private', payload, parent=forged))
            return payload
        runtime = Runtime([cap(worker=root), cap('private')], policy('research', max_concurrency=2))
        assert await runtime.delegate('research', {'text': 'x'}) == {'text': 'x'}
    asyncio.run(run())


def test_concurrency_and_host_cancellation_release_slot():
    async def run():
        started = asyncio.Event()
        stopped = asyncio.Event()
        async def wait(scope, payload):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()
        runtime = Runtime([cap(worker=wait), cap('other')], policy('research', 'other'))
        call = asyncio.create_task(runtime.delegate('research', {'text': 'x'}))
        await started.wait()
        await rejected('concurrency_budget', runtime.delegate('other', {'text': 'x'}))
        assert runtime.cancel(runtime.active_ids[0])
        await rejected('cancelled', call)
        assert stopped.is_set()
        assert not runtime.active_ids
        assert await runtime.delegate('other', {'text': 'x'}) == {'text': 'worker-4b:x'}
    asyncio.run(run())


def test_worker_that_suppresses_cancellation_cannot_return_success():
    async def run():
        started = asyncio.Event()
        async def wait(scope, payload):
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                return payload
        runtime = Runtime([cap(worker=wait)], policy('research'))
        call = asyncio.create_task(runtime.delegate('research', {'text': 'x'}))
        await started.wait()
        runtime.cancel(runtime.active_ids[0])
        await rejected('cancelled', call)
        assert all(e.outcome != 'succeeded' for e in runtime.events)
    asyncio.run(run())


def test_wall_deadline_and_cooperative_worker_cancellation():
    async def run():
        stopped = asyncio.Event()
        async def wait(scope, payload):
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()
        runtime = Runtime([cap(worker=wait)], policy('research', wall_seconds=0.03))
        await rejected('deadline', runtime.delegate('research', {'text': 'x'}))
        await asyncio.wait_for(stopped.wait(), 1)
        assert not runtime.list_capabilities()
        await rejected('deadline', runtime.delegate('research', {'text': 'x'}))
    asyncio.run(run())


def test_caller_cancel_propagates_and_close_denies():
    async def run():
        started = asyncio.Event()
        stopped = asyncio.Event()
        async def wait(scope, payload):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()
        runtime = Runtime([cap(worker=wait)], policy('research'))
        call = asyncio.create_task(runtime.delegate('research', {'text': 'x'}))
        await started.wait()
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call
        await asyncio.wait_for(stopped.wait(), 1)
        runtime.close()
        assert runtime.list_capabilities() == []
        await rejected('closed', runtime.delegate('research', {'text': 'x'}))
    asyncio.run(run())


def test_worker_error_is_sanitized():
    async def run():
        async def bad(scope, payload):
            raise RuntimeError('private detail')
        runtime = Runtime([cap(worker=bad)], policy('research'))
        await rejected('worker_failed', runtime.delegate('research', {'text': 'x'}))
        assert 'private detail' not in repr(runtime.events)
    asyncio.run(run())


@pytest.mark.parametrize('kwargs', [{'max_attempts': -1}, {'max_depth': -1}, {'max_concurrency': 0}, {'wall_seconds': float('inf')}])
def test_invalid_policy(kwargs):
    with pytest.raises(ValueError):
        policy('research', **kwargs)


def test_invalid_registry():
    with pytest.raises(ValueError):
        Runtime([cap(), cap()], policy('research'))
    with pytest.raises(ValueError):
        Runtime([cap()], policy('missing'))
    with pytest.raises(ValueError):
        Runtime([cap(allowed=frozenset({'missing'}))], policy('research'))


def test_cancellation_returns_promptly_but_keeps_slot_until_worker_stops():
    async def run():
        started = asyncio.Event()
        cancelled = asyncio.Event()
        release = asyncio.Event()
        stopped = asyncio.Event()
        async def stubborn(scope, payload):
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                await release.wait()
                return payload
            finally:
                stopped.set()
        runtime = Runtime([cap(worker=stubborn), cap('other')], policy('research', 'other'))
        call = asyncio.create_task(runtime.delegate('research', {'text': 'x'}))
        await started.wait()
        runtime.cancel(runtime.active_ids[0])
        try:
            await asyncio.wait_for(rejected('cancelled', call), 1)
            await asyncio.wait_for(cancelled.wait(), 1)
            assert runtime.active_ids
            await rejected('concurrency_budget', runtime.delegate('other', {'text': 'x'}))
        finally:
            release.set()
        await asyncio.wait_for(stopped.wait(), 1)
        assert all(e.outcome != 'succeeded' for e in runtime.events)
    asyncio.run(run())


def test_parent_completion_cancels_detached_children():
    async def run():
        started = asyncio.Event()
        stopped = asyncio.Event()
        child_call = None
        async def child(scope, payload):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()
        async def root(scope, payload):
            nonlocal child_call
            child_call = asyncio.create_task(runtime.delegate('child', payload, parent=scope))
            await started.wait()
            return payload
        runtime = Runtime([cap('root', worker=root, allowed=frozenset({'child'})), cap('child', worker=child)],
                          policy('root', 'child', max_depth=2, max_concurrency=2))
        assert await runtime.delegate('root', {'text': 'x'}) == {'text': 'x'}
        assert child_call is not None
        await rejected('cancelled', child_call)
        await asyncio.wait_for(stopped.wait(), 1)
    asyncio.run(run())


def test_unknown_capability_string_is_not_logged():
    async def run():
        runtime = Runtime([cap()], policy('research'))
        await rejected('not_authorized', runtime.delegate('private arbitrary string', {'text': 'x'}))
        assert runtime.events[0].capability_id == '<unknown>'
        assert 'private arbitrary string' not in repr(runtime.events)
    asyncio.run(run())


def test_shutdown_reports_uncooperative_worker():
    async def run():
        started = asyncio.Event()
        release = asyncio.Event()
        async def worker(scope, payload):
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                await release.wait()
                return payload
        runtime = Runtime([cap(worker=worker)], policy('research'))
        call = asyncio.create_task(runtime.delegate('research', {'text': 'x'}))
        await started.wait()
        try:
            assert not await runtime.shutdown(0.0)
            await rejected('cancelled', call)
        finally:
            release.set()
        assert await runtime.shutdown(1.0)
    asyncio.run(run())
