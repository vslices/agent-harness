"""Read-only, local-only readiness diagnostics. No model generation or downloads."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
from dataclasses import asdict

from .local_config import local_origin, verify_local_models


def host_facts() -> dict:
    # Deliberately exclude hostname, username, paths, environment and serial numbers.
    return {'system': platform.system(), 'machine': platform.machine(),
            'logical_cpus': os.cpu_count(), 'python': platform.python_version()}


async def inspect(client, endpoint: str, principal: str, *workers: str) -> dict:
    result = {'ready': False, 'inference_tested': False, 'host': host_facts()}
    try:
        origin = local_origin(endpoint)
    except ValueError:
        return {**result, 'stage': 'endpoint', 'reason': 'Explicit HTTP loopback IP and /v1 required'}
    try:
        models = await verify_local_models(client, origin, principal, *workers)
    except ValueError as exc:
        # Only trusted messages from local_config are used; malformed JSON gets a generic failure.
        known = {
            'Ollama cloud must be explicitly disabled (OLLAMA_NO_CLOUD=1)',
            'Every configured model must be an exact installed nonremote Ollama tag',
            'Remote Ollama models are not allowed',
            'The principal must advertise tool calling support',
        }
        reason = str(exc) if str(exc) in known else 'Malformed local server metadata'
        return {**result, 'stage': 'preflight', 'reason': reason}
    except Exception:
        return {**result, 'stage': 'preflight',
                'reason': 'Local Ollama unavailable, unsupported status API, or invalid metadata'}
    try:
        response = await client.get(f'{origin}/api/version')
        response.raise_for_status()
        version = response.json()['version']
        if not isinstance(version, str) or not version:
            raise ValueError('Invalid version')
    except Exception:
        return {**result, 'stage': 'version', 'reason': 'Could not verify local Ollama version'}
    return {**result, 'ready': True, 'stage': 'ready', 'ollama_version': version,
            'models': [asdict(model) for model in models]}


async def main(args) -> int:
    try:
        local_origin(args.endpoint)
    except ValueError:
        report = {'ready': False, 'inference_tested': False, 'stage': 'endpoint',
                  'reason': 'Explicit HTTP loopback IP and /v1 required', 'host': host_facts()}
    else:
        try:
            import httpx2
        except ImportError:
            report = {'ready': False, 'inference_tested': False, 'stage': 'dependencies',
                      'reason': 'Run inside the pinned TSdantic workspace', 'host': host_facts()}
        else:
            async with httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=10.0) as client:
                report = await inspect(client, args.endpoint, args.principal, args.research, args.extract)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['ready'] else 2


def options():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--endpoint', default='http://127.0.0.1:11434/v1')
    p.add_argument('--principal', default='qwen3.5:9b')
    p.add_argument('--research', default='qwen3.5:4b')
    p.add_argument('--extract', default='qwen3.5:0.8b')
    return p.parse_args()


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main(options())))
