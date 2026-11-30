"""Run a comparable A-F experiment against an explicitly local Ollama server."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import subprocess
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .behavior import MODES, capture_to
from .inference_profile import add_profile_arguments, observe_context, profile_from_args
from .doctor import host_facts
from .lab import DIFFICULTIES, FAMILIES, groups, parse_corpus, score, select_cases, strict_json
from .report import prepare_resume
from .trial_plan import FORMAT, build_manifest, require_appendable, result_lock, write_manifest
from .local_config import local_origin, verify_local_models
from .runtime import Policy


async def memory_samples(http, origin, done):
    """Sample loaded-model bytes, not process RSS, device peak, or energy."""
    samples = []
    while not done.is_set():
        try:
            response = await http.get(f'{origin}/api/ps', timeout=2.0)
            response.raise_for_status()
            models = response.json()['models']
            samples.append((sum(m['size'] for m in models), sum(m['size_vram'] for m in models)))
        except Exception:
            pass  # unavailable observations must never become zero measurements
        try:
            await asyncio.wait_for(done.wait(), timeout=0.5)
        except TimeoutError:
            pass
    return {'samples': len(samples), 'loaded_bytes_sample_max': max((x[0] for x in samples), default=None),
            'vram_bytes_sample_max': max((x[1] for x in samples), default=None)}


def options():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--endpoint', default='http://127.0.0.1:11434/v1')
    p.add_argument('--principal', default='qwen3.5:9b')
    p.add_argument('--research', default='qwen3.5:4b')
    p.add_argument('--extract', default='qwen3.5:0.8b')
    p.add_argument('--worker-output', choices=('native', 'prompted', 'tool'), default='native')
    p.add_argument('--groups', default='ABCDEF')
    p.add_argument('--repetitions', type=int, default=1)
    p.add_argument('--order-seed', type=int, default=42)
    p.add_argument('--seconds', type=float, default=180.0)
    p.add_argument('--requests', type=int, default=16)
    p.add_argument('--tokens', type=int, default=16000)
    p.add_argument('--delegations', type=int, default=4)
    p.add_argument('--corpus', type=Path, default=Path('experiments/corpus.json'))
    p.add_argument('--case', action='append', default=[])
    p.add_argument('--family', action='append', choices=FAMILIES, default=[])
    p.add_argument('--difficulty', action='append', choices=DIFFICULTIES, default=[])
    p.add_argument('--results', type=Path, required=True)
    p.add_argument('--capture', choices=MODES, default='operational')
    p.add_argument('--resume-manifest', type=Path, help='Resume only an intact run with identical arguments')
    add_profile_arguments(p)
    return p.parse_args()


async def main(args) -> int:
    with result_lock(args.results):
        return await execute(args)


async def execute(args) -> int:
    import httpx2
    from openai import AsyncOpenAI
    import pydantic_ai
    from pydantic_ai import UsageLimits
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.ollama import OllamaProvider

    from .agents import Harness
    from .native_observation import wire_hooks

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
    profile.settings(principal_max)
    profile.settings(worker_max)
    if not args.groups or len(set(args.groups)) != len(args.groups) or set(args.groups) - set('ABCDEF'):
        raise ValueError('Select unique groups A-F')
    if min(args.repetitions, args.requests, args.tokens) < 1:
        raise ValueError('Repetitions and request/token limits must be positive')
    corpus_bytes = args.corpus.read_bytes()
    cases = select_cases(parse_corpus(corpus_bytes.decode('utf-8')), ids=getattr(args, 'case', ()),
                         families=getattr(args, 'family', ()), difficulties=getattr(args, 'difficulty', ()))
    corpus_sha = hashlib.sha256(corpus_bytes).hexdigest()
    selected = [g for g in groups(args.principal, args.research, args.extract) if g.id in args.groups]
    trials = [(rep, case, group) for rep in range(args.repetitions) for case in cases for group in selected]
    random.Random(args.order_seed).shuffle(trials)
    limits = UsageLimits(request_limit=args.requests, total_tokens_limit=args.tokens)
    root = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=root))
    if dirty:
        raise ValueError('Commit tracked experiment changes before collecting evidence')
    pin = (root / 'tsdantic-revision.txt').read_text().strip()
    fork_path = Path(pydantic_ai.__file__).resolve().parent
    actual_pin = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=fork_path, text=True).strip()
    if actual_pin != pin or subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=fork_path):
        raise ValueError('Install the exact clean TSdantic checkout identified by tsdantic-revision.txt')
    resume_path = getattr(args, 'resume_manifest', None)
    if resume_path is None:
        require_appendable(args.results)
        run_id = uuid4().hex
    else:
        prior = strict_json(resume_path.read_text(encoding='utf-8'))
        if (not isinstance(prior, dict) or prior.get('format') != FORMAT or
                not isinstance(prior.get('run_id'), str) or not prior['run_id']):
            raise ValueError('Invalid resume manifest')
        run_id = prior['run_id']
    segment_id = uuid4().hex
    # Even a loopback server may be scripted. The CLI does not attest model execution.
    evidence_kind = getattr(args, 'evidence_kind', 'local-provider-unattested')
    if evidence_kind not in ('local-provider-unattested', 'scripted-test'):
        raise ValueError('Unknown evidence kind')
    async with httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=args.seconds,
                                  event_hooks=wire_hooks(origin, wire_capture)) as http:
        used_workers = tuple(dict.fromkeys(m for g in selected for m in (g.research, g.extract) if m))
        require_tools = any(g.tools or g.allowed for g in selected)
        metadata = await verify_local_models(http, origin, args.principal, *used_workers,
                                             require_principal_tools=require_tools)
        version = await http.get(f'{origin}/api/version')
        version.raise_for_status()
        server_version = version.json()['version']
        client = AsyncOpenAI(base_url=f'{origin}/v1', api_key='local-only', organization='', project='',
                             max_retries=0, http_client=http)
        provider = OllamaProvider(openai_client=client)
        policy_data = {'seconds': args.seconds, 'requests': args.requests, 'tokens': args.tokens,
                       'delegations': args.delegations, 'principal_max_tokens': principal_max, 'worker_max_tokens': worker_max,
                       'capture': capture_mode, 'wire_capture': wire_capture, 'inference_profile': profile.metadata()}
        common = {
            'run_id': run_id, 'mode': 'local-ollama', 'evidence_kind': evidence_kind,
            'revision': revision, 'tsdantic_revision': actual_pin, 'ollama_version': server_version,
            'corpus_sha256': corpus_sha, 'order_seed': args.order_seed,
            'models': [asdict(m) for m in metadata], 'principal': args.principal,
            'worker_output': args.worker_output, 'policy': policy_data,
        }
        manifest = build_manifest(common, cases, selected, args.repetitions, trials, host_facts())
        if resume_path is None:
            manifest_path, manifest_sha = write_manifest(args.results, manifest)
            completed = 0
        else:
            manifest_path = resume_path
            manifest_sha, completed = prepare_resume(manifest_path, args.results, corpus_bytes, manifest)
        print(f'Manifest: {manifest_path}')
        if completed:
            print(f'Resuming after {completed}/{len(trials)} recorded trials')
        for index, (rep, case, group) in enumerate(trials):
            if index < completed:
                continue
            current = await verify_local_models(http, origin, args.principal, *used_workers,
                                                require_principal_tools=require_tools)
            if current != metadata:
                raise ValueError('Local model metadata changed during experiment')
            def model(name):
                return OpenAIChatModel(name or args.principal, provider=provider)
            harness = Harness(model(args.principal), model(group.research), model(group.extract),
                              worker_output=args.worker_output, delegation_tools=bool(group.allowed),
                              deterministic_tools=group.tools, self_review=group.review, capture_mode=capture_mode,
                              inference_profile=profile, principal_max_tokens=principal_max, worker_max_tokens=worker_max)
            policy = Policy(group.allowed, max_attempts=args.delegations, wall_seconds=args.seconds)
            done = asyncio.Event()
            sampler = asyncio.create_task(memory_samples(http, origin, done))
            try:
                directory = args.results.with_name(args.results.name + '.behavior')
                with capture_to(directory, capture_mode, {
                    'run_id': run_id, 'manifest_sha256': manifest_sha, 'segment_id': segment_id,
                    'trial_index': index, 'case': case.id, 'group': group.id, 'evidence_kind': evidence_kind,
                    'models': common['models'],
                    **({'ollama_version': server_version, 'inference_profile': profile.metadata()}
                       if wire_capture else {}),
                }) as recorder:
                    turn = await harness.run(case.prompt(), policy=policy, limits=limits, recorder=recorder)
                reference = recorder.reference() if recorder else None
            finally:
                done.set()
                memory = await sampler
            record = {
                **common, 'utc': datetime.now(timezone.utc).isoformat(), 'manifest_sha256': manifest_sha,
                'segment_id': segment_id,
                'case': case.id, 'case_family': case.family, 'difficulty': case.difficulty, 'split': case.split,
                'group': asdict(group), 'repetition': rep, 'trial_index': index,
                'score': asdict(score(case, turn.output)), 'elapsed_seconds': turn.elapsed_seconds,
                'counts': asdict(turn.counts), 'model_usage': [asdict(m) for m in turn.model_usage],
                'events': [asdict(e) for e in turn.events], 'error': turn.error, 'drained': turn.drained,
                'memory': memory, 'monetary_cost': None, 'energy_joules': None,
                'behavior_trace': reference,
                'context_observation': await observe_context(http, origin, profile, tuple(m.name for m in metadata)),
                # Only public/synthetic task outputs belong in this experimental file.
                'output': turn.output,
            }
            with args.results.open('a', encoding='utf-8', newline='\n') as f:
                f.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + '\n')
            print(f'{index + 1}/{len(trials)} {case.id} {group.id}: F1={record["score"]["f1"]:.3f} error={turn.error}')
            if not turn.drained or turn.error == 'worker_not_stopped':
                return 1
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(asyncio.run(main(options())))
    except KeyboardInterrupt:
        raise SystemExit(130)
