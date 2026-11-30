from __future__ import annotations

import asyncio

import httpx
import pytest

from agent_harness.doctor import host_facts, inspect


def diagnose(*, endpoint='http://127.0.0.1:11434/v1', cloud=True, missing=False, bad_version=False,
             old_server=False):
    seen = []

    def handle(request):
        seen.append(request.url.path)
        assert request.url.host == '127.0.0.1'
        if request.url.path == '/api/status':
            return httpx.Response(404 if old_server else 200, json={'cloud': {'disabled': cloud}})
        if request.url.path == '/api/tags':
            return httpx.Response(200, json={'models': [
                {'name': name, 'size': 100, 'digest': name + '-hash'}
                for name in ('p', 'r', 'e') if not (missing and name == 'e')]})
        if request.url.path == '/api/show':
            return httpx.Response(200, json={'capabilities': ['tools']})
        if request.url.path == '/api/version':
            return httpx.Response(200, json={'version': None if bad_version else 'test'})
        pytest.fail('Doctor must not generate, pull or unload models')

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle), trust_env=False) as client:
            return await inspect(client, endpoint, 'p', 'r', 'e')

    return asyncio.run(run()), seen


def test_ready_is_not_inference_evidence():
    report, seen = diagnose()
    assert report['ready'] and report['inference_tested'] is False
    assert report['ollama_version'] == 'test'
    assert [m['name'] for m in report['models']] == ['p', 'r', 'e']
    assert seen == ['/api/status', '/api/tags', '/api/show', '/api/show', '/api/show', '/api/version']


@pytest.mark.parametrize('kwargs,stage', [
    ({'endpoint': 'https://remote.example/v1'}, 'endpoint'),
    ({'cloud': False}, 'preflight'),
    ({'missing': True}, 'preflight'),
    ({'old_server': True}, 'preflight'),
    ({'bad_version': True}, 'version'),
])
def test_fail_closed(kwargs, stage):
    report, seen = diagnose(**kwargs)
    assert not report['ready'] and report['stage'] == stage
    if stage == 'endpoint':
        assert not seen
    if kwargs.get('cloud') is False:
        assert seen == ['/api/status']


def test_host_facts_omit_identifiers():
    assert set(host_facts()) == {'system', 'machine', 'logical_cpus', 'python'}
