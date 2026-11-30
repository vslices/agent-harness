"""Versioned immutable run plan, written before the first trial."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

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
