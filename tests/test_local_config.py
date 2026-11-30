from __future__ import annotations

import asyncio

import httpx
import pytest

from agent_harness.local_config import local_origin, verify_local_models


@pytest.mark.parametrize('url,origin', [
    ('http://127.0.0.1:11434/v1', 'http://127.0.0.1:11434'),
    ('http://[::1]:11434/v1/', 'http://[::1]:11434'),
])
def test_valid_local_origin(url, origin):
    assert local_origin(url) == origin


@pytest.mark.parametrize('url', [
    'https://api.openai.com/v1', 'http://192.168.1.10:11434/v1', 'http://localhost:11434/v1',
    'http://127.0.0.1/v1', 'http://127.0.0.1:0/v1', 'http://127.0.0.1:11434/other',
    'http://user@127.0.0.1:11434/v1', 'http://127.0.0.1:11434/v1?x=y',
    'http://127.0.0.1:11434/v1#x', 'http://127.0.0.1.evil.example:11434/v1',
])
def test_reject_nonlocal_or_ambiguous_origin(url):
    with pytest.raises(ValueError):
        local_origin(url)


def preflight(*, cloud=True, remote_tag=False, remote_show=False, missing=False, tools=True, old=False, require_tools=True):
    async def run():
        seen = []
        def handle(request):
            assert request.url.host == '127.0.0.1'
            seen.append(request.url.path)
            if request.url.path == '/api/status':
                return httpx.Response(404 if old else 200, json={'cloud': {'disabled': cloud}})
            if request.url.path == '/api/tags':
                tags = [{'name': n, 'digest': n + '-digest', 'size': 123,
                         'details': {'quantization_level': 'Q4', 'parameter_size': '4B'}}
                        for n in ['principal', 'worker'] if not (missing and n == 'worker')]
                if remote_tag:
                    tags[0]['remote_host'] = 'https://remote.example'
                return httpx.Response(200, json={'models': tags})
            assert request.url.path == '/api/show'
            return httpx.Response(200, json={'capabilities': ['completion', 'tools'] if tools else ['completion'],
                                             'remote_model': 'remote' if remote_show else ''})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle), trust_env=False) as client:
            result = await verify_local_models(client, 'http://127.0.0.1:11434', 'principal', 'worker', 'worker',
                                               require_principal_tools=require_tools)
        assert seen == ['/api/status', '/api/tags', '/api/show', '/api/show']
        return result
    return asyncio.run(run())


def test_local_preflight_records_exact_tags_and_digests():
    result = preflight()
    assert [m.name for m in result] == ['principal', 'worker']
    assert result[0].digest == 'principal-digest'
    assert result[1].quantization == 'Q4'


@pytest.mark.parametrize('kwargs', [{'cloud': False}, {'remote_tag': True}, {'remote_show': True},
                                    {'missing': True}, {'tools': False}])
def test_preflight_denies_cloud_remote_missing_or_unsupported_model(kwargs):
    with pytest.raises(ValueError):
        preflight(**kwargs)


def test_preflight_fails_closed_when_server_cannot_attest_cloud_status():
    with pytest.raises(httpx.HTTPStatusError):
        preflight(old=True)


def test_standalone_principal_does_not_require_tools():
    assert preflight(tools=False, require_tools=False)[0].name == 'principal'
