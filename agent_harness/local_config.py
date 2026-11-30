"""Fail-closed Ollama preflight, separate from the model framework."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class LocalModel:
    name: str
    digest: str
    quantization: str | None
    parameter_size: str | None


def local_origin(url: str) -> str:
    """Only explicit HTTP loopback literals and the OpenAI-compatible /v1 path."""
    parts = urlsplit(url)
    try:
        address = ipaddress.ip_address(parts.hostname or '')
        port = parts.port
    except ValueError as exc:
        raise ValueError('Endpoint must be an explicit loopback IP and port') from exc
    if (parts.scheme != 'http' or not address.is_loopback or port is None or port < 1 or
            parts.username is not None or parts.password is not None or parts.query or parts.fragment or
            parts.path not in ('/v1', '/v1/')):
        raise ValueError('Only a local http://loopback:port/v1 endpoint is allowed')
    return f'http://{parts.netloc}'


async def verify_local_models(client, origin: str, principal: str, *workers: str, require_principal_tools: bool = True) -> tuple[LocalModel, ...]:
    """Require current Ollama cloud-disabled status and exact installed nonremote tags."""
    status = await client.get(f'{origin}/api/status')
    status.raise_for_status()
    if status.json().get('cloud', {}).get('disabled') is not True:
        raise ValueError('Ollama cloud must be explicitly disabled (OLLAMA_NO_CLOUD=1)')
    response = await client.get(f'{origin}/api/tags')
    response.raise_for_status()
    tags = {m['name']: m for m in response.json()['models']}
    result = []
    for name in dict.fromkeys((principal, *workers)):
        entry = tags.get(name)
        if (not entry or entry.get('remote_model') or entry.get('remote_host') or
                not entry.get('digest') or not isinstance(entry.get('size'), int) or entry['size'] <= 0):
            raise ValueError('Every configured model must be an exact installed nonremote Ollama tag')
        show = await client.post(f'{origin}/api/show', json={'model': name})
        show.raise_for_status()
        metadata = show.json()
        if metadata.get('remote_model') or metadata.get('remote_host'):
            raise ValueError('Remote Ollama models are not allowed')
        if require_principal_tools and name == principal and 'tools' not in metadata.get('capabilities', []):
            raise ValueError('The principal must advertise tool calling support')
        details = entry.get('details') or {}
        result.append(LocalModel(name, entry['digest'], details.get('quantization_level'), details.get('parameter_size')))
    return tuple(result)
