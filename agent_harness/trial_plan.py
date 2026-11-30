"""Versioned immutable run plan, written before the first trial."""
from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

FORMAT = 'agent-harness-trial-plan-v1'
COMMON_FIELDS = ('run_id', 'mode', 'evidence_kind', 'revision', 'tsdantic_revision', 'ollama_version',
                 'corpus_sha256', 'order_seed', 'models', 'principal', 'worker_output', 'policy')


def build_manifest(common, cases, groups, repetitions, trials, host):
    return {
        'format': FORMAT, **{key: common[key] for key in COMMON_FIELDS},
        'utc': datetime.now(timezone.utc).isoformat(), 'host': host, 'repetitions': repetitions,
        'groups': [asdict(group) for group in groups],
        'cases': [{'id': c.id, 'family': c.family, 'difficulty': c.difficulty, 'split': c.split} for c in cases],
        'trials': [{'index': i, 'case': c.id, 'group': g.id, 'repetition': rep}
                   for i, (rep, c, g) in enumerate(trials)],
    }


def encode_manifest(manifest: dict) -> bytes:
    return (json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def write_manifest(results: Path, manifest: dict) -> tuple[Path, str]:
    path = results.with_name(results.name + '.' + manifest['run_id'] + '.manifest.json')
    data = encode_manifest(manifest)
    with path.open('xb') as stream:
        stream.write(data)
    return path, hashlib.sha256(data).hexdigest()


@contextmanager
def result_lock(results: Path):
    """Cooperative exclusive writer lock; never remove a pre-existing lock."""
    lock = results.with_name(results.name + '.lock')
    token = uuid4().hex
    with lock.open('x', encoding='ascii') as stream:
        stream.write(token)
    try:
        yield
    finally:
        try:
            if lock.read_text(encoding='ascii') == token:
                lock.unlink()
        except FileNotFoundError:
            pass


def require_appendable(results: Path) -> None:
    if results.exists() and results.stat().st_size:
        with results.open('rb') as stream:
            stream.seek(-1, 2)
            if stream.read(1) != b'\n':
                raise ValueError('Results file has no final newline; preserve it and use a clean copy before resuming')
