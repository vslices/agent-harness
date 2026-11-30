"""Create a manifest-only scripted fixture for the real PowerShell Report action."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from agent_harness.lab import groups, load_corpus
from agent_harness.trial_plan import build_manifest, write_manifest


def main():
    corpus, results = map(Path, sys.argv[1:])
    cases = load_corpus(corpus)[:1]
    all_groups = groups('principal', 'research', 'extract')
    selected = (all_groups[0], all_groups[5])
    common = {
        'run_id': 'launcher-fixture', 'mode': 'local-ollama', 'evidence_kind': 'scripted-test',
        'revision': 'synthetic', 'tsdantic_revision': 'synthetic', 'ollama_version': 'synthetic',
        'corpus_sha256': hashlib.sha256(corpus.read_bytes()).hexdigest(),
        'order_seed': 42, 'models': [], 'principal': 'principal',
        'worker_output': 'native', 'policy': {'tokens': 1000},
    }
    manifest = build_manifest(common, cases, selected, 1, [(0, cases[0], g) for g in selected], {})
    path, _ = write_manifest(results, manifest)
    print(path)


if __name__ == '__main__':
    main()
