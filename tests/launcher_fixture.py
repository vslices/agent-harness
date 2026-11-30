"""Create a manifest-only scripted fixture for the real PowerShell Report action."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from agent_harness.behavior import Recorder
from agent_harness.lab import groups, load_corpus
from agent_harness.trial_plan import build_manifest, write_manifest


def main():
    corpus, results, *trace_paths = map(Path, sys.argv[1:])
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
    if trace_paths:
        synthetic_trace(trace_paths[0])
    print(path)


def synthetic_trace(path):
    recorder = Recorder(path, 'full', {'evidence_kind': 'scripted-test'})
    try:
        scope = {'role': 'principal', 'model_id': 'fixture', 'invocation_id': 'fixture-invocation',
                 'execution_id': recorder.root_id, 'parent_id': None, 'tool_call_id': None, 'delegation_id': None}
        message = {'kind': 'response', 'parts': [{'part_kind': 'text', 'content': 'Synthetic answer'}]}
        recorder.record('invocation_start', scope, lambda: {})
        recorder.record('model_request', scope, lambda: {'request_id': 'r1', 'messages': [],
                                                        'function_tools': [], 'output_tools': []})
        recorder.record('model_response', scope, lambda: {'request_id': 'r1', 'message': message})
        recorder.record('invocation_end', scope, lambda: {'native_error': None, 'history': [message],
                                                         'new_message_start': 0})
        recorder.finish(error=None, drained=True)
    finally:
        recorder.close()


if __name__ == '__main__':
    main()
