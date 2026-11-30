"""Local-only conversational CLI. Run from a pinned TSdantic workspace."""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .behavior import MODES, capture_to
from .inference_profile import add_profile_arguments, observe_context, profile_from_args
from .local_config import local_origin, verify_local_models


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', default='http://127.0.0.1:11434/v1')
    parser.add_argument('--principal', default='qwen3.5:9b')
    parser.add_argument('--research', default='qwen3.5:4b')
    parser.add_argument('--extract', default='qwen3.5:0.8b')
    parser.add_argument('--worker-output', choices=('native', 'prompted', 'tool'), default='native')
    parser.add_argument('--seconds', type=float, default=180.0)
    parser.add_argument('--requests', type=int, default=16)
    parser.add_argument('--tokens', type=int, default=16000)
    parser.add_argument('--delegations', type=int, default=4)
    parser.add_argument('--trace', type=Path)
    parser.add_argument('--capture', choices=MODES, default='operational')
    parser.add_argument('--behavior-dir', type=Path, default=Path('results/behavior'))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--prompt')
    mode.add_argument('--stdio-jsonl', action='store_true', help='Versioned local chat bridge; stdout JSONL only')
    add_profile_arguments(parser)
    return parser.parse_args()


async def main(args) -> int:
    import httpx2
    from openai import AsyncOpenAI
    from pydantic_ai import UsageLimits
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.ollama import OllamaProvider

    from .agents import Harness
    from .native_observation import wire_hooks
    from .runtime import Policy

    import sys
    from .chat_bridge import MAX_LINE, ConversationState, emit, parse_request, project_visible

    bridge = getattr(args, 'stdio_jsonl', False)
    if bridge and args.prompt is not None:
        raise ValueError('Choose prompt or stdio bridge')
    state = ConversationState() if bridge else None
    capture_mode = getattr(args, 'capture', 'operational')
    if capture_mode not in MODES:
        raise ValueError('Unknown capture mode')
    origin = local_origin(args.endpoint)
    profile = profile_from_args(args)
    wire_capture = getattr(args, 'capture_wire', False)
    if wire_capture and capture_mode != 'full':
        raise ValueError('Wire capture requires full mode')
    principal_max = getattr(args, 'principal_max_tokens', 2048)
    worker_max = getattr(args, 'worker_max_tokens', 1024)
    if min(args.requests, args.tokens) < 1:
        raise ValueError('Request/token limits must be positive')
    policy = Policy(frozenset({'research', 'extract'}), max_attempts=args.delegations, wall_seconds=args.seconds)
    limits = UsageLimits(request_limit=args.requests, total_tokens_limit=args.tokens)
    async with httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=args.seconds,
                                  event_hooks=wire_hooks(origin, wire_capture)) as http:
        metadata = await verify_local_models(http, origin, args.principal, args.research, args.extract)
        version = None
        if wire_capture:
            response = await http.get(origin + '/api/version')
            response.raise_for_status()
            version = response.json()['version']
            if not isinstance(version, str) or not version:
                raise ValueError('Invalid local Ollama version')
        client = AsyncOpenAI(base_url=f'{origin}/v1', api_key='local-only', organization='', project='',
                             max_retries=0, http_client=http)
        provider = OllamaProvider(openai_client=client)
        harness = Harness(*(OpenAIChatModel(name, provider=provider) for name in
                            (args.principal, args.research, args.extract)), worker_output=args.worker_output,
                          capture_mode=capture_mode, inference_profile=profile,
                          principal_max_tokens=principal_max, worker_max_tokens=worker_max)
        history = []
        if bridge:
            emit(sys.stdout, 'ready', models=[asdict(m) for m in metadata],
                 principal=args.principal, research=args.research, extract=args.extract,
                 policy={'seconds': args.seconds, 'requests': args.requests, 'tokens': args.tokens,
                         'delegations': args.delegations, 'capture': capture_mode,
                         'inference_profile': profile.metadata()})
        while True:
            if bridge:
                line = sys.stdin.buffer.readline(MAX_LINE + 1)
                if not line:
                    return 0
                try:
                    request = parse_request(line)
                    history, history_mode = state.prepare(request, project_visible)
                except (ValueError, UnicodeError, RecursionError):
                    emit(sys.stdout, 'fatal', code='invalid_request_or_transcript_conflict')
                    return 2
                prompt = request.prompt
            elif args.prompt is None:
                try:
                    prompt = input('You> ')
                except EOFError:
                    return 0
                if prompt.strip() in ('/exit', '/quit'):
                    return 0
                if not prompt.strip():
                    continue
            else:
                prompt = args.prompt
            # Fail closed if the trusted local server configuration changed.
            current = await verify_local_models(http, origin, args.principal, args.research, args.extract)
            if current != metadata:
                if bridge:
                    emit(sys.stdout, 'fatal', code='model_metadata_changed')
                    return 2
                raise ValueError('Local model metadata changed; restart the session')
            turn_id = uuid4().hex
            with capture_to(getattr(args, 'behavior_dir', Path('results/behavior')), capture_mode,
                            {'turn_id': turn_id, 'mode': 'chat', 'evidence_kind': 'local-provider-unattested',
                             'models': [asdict(m) for m in metadata],
                             **({'ollama_version': version, 'inference_profile': profile.metadata()}
                                if wire_capture else {})}) as recorder:
                turn = await harness.run(prompt, history=history, policy=policy, limits=limits, recorder=recorder)
            reference = recorder.reference() if recorder else None
            context = await observe_context(http, origin, profile, tuple(m.name for m in metadata))
            if recorder and not bridge:
                print(f'Behavior trace: {recorder.path}')
            if args.trace:
                record = {
                    'id': turn_id, 'utc': datetime.now(timezone.utc).isoformat(), 'mode': 'local-ollama',
                    'models': [asdict(m) for m in metadata], 'worker_output': args.worker_output,
                    'policy': {'seconds': args.seconds, 'requests': args.requests, 'tokens': args.tokens,
                               'delegations': args.delegations, 'inference_profile': profile.metadata(),
                               'principal_max_tokens': principal_max, 'worker_max_tokens': worker_max,
                               'capture': capture_mode, 'wire_capture': wire_capture},
                    'context_observation': context,
                    'elapsed_seconds': turn.elapsed_seconds, 'counts': asdict(turn.counts),
                    'model_usage': [asdict(m) for m in turn.model_usage], 'events': [asdict(e) for e in turn.events],
                    'error': turn.error, 'drained': turn.drained, 'behavior_trace': reference,
                }
                with args.trace.open('a', encoding='utf-8') as stream:
                    stream.write(json.dumps(record, allow_nan=False) + '\n')
            if bridge:
                if turn.error is None:
                    state.commit(request, turn.output, turn.history)
                emit(sys.stdout, 'result', id=request.id, session_id=request.session_id,
                     turn_id=turn_id, history_mode=history_mode, output=turn.output,
                     error=turn.error, drained=turn.drained, counts=asdict(turn.counts),
                     elapsed_seconds=turn.elapsed_seconds, model_usage=[asdict(m) for m in turn.model_usage],
                     events=[asdict(e) for e in turn.events], behavior_trace=reference,
                     context_observation=context)
                if not turn.drained or turn.error == 'worker_not_stopped':
                    return 1
                continue
            if turn.error:
                print(f'Run failed: {turn.error}')
            else:
                print(f'Principal> {turn.output}')
                history = turn.history
            if args.prompt is not None or not turn.drained or turn.error == 'worker_not_stopped':
                return 1 if turn.error else 0


if __name__ == '__main__':
    try:
        raise SystemExit(asyncio.run(main(options())))
    except KeyboardInterrupt:
        raise SystemExit(130)
