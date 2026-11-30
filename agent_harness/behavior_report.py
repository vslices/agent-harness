"""Join verified experiment evidence to local behavioral sidecars. No model calls."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from .replay import METRICS, analyze, check_reference, emit_json, load_trace, require
from .report import load_evidence


def behavior_report(manifest_path, results_path, corpus_path):
    manifest, digest, groups, _, plan, rows, truncated = load_evidence(
        manifest_path, results_path, corpus_path.read_bytes())
    mode = manifest['policy'].get('capture', 'operational')
    directory = results_path.with_name(results_path.name + '.behavior')
    per_group, totals, decisions = {}, defaultdict(Counter), defaultdict(Counter)
    measured_thinking = set()
    trials = []
    for group in sorted(groups):
        indices = [i for i, t in plan.items() if t['group'] == group]
        per_group[group] = {'planned': len(indices), 'observed': sum(i in rows for i in indices),
                            'not_requested': 0, 'verified_complete': 0, 'verified_incomplete': 0,
                            'missing_file': 0, 'invalid_trace': 0}
    for index, row in sorted(rows.items()):
        group = plan[index]['group']
        reference = row.get('behavior_trace')
        entry = {'trial_index': index, 'case': row['case'], 'group': group,
                 'f1': row['score']['f1'], 'error': row['error']}
        if mode == 'operational':
            status = 'not_requested'
        else:
            try:
                check_reference(reference, mode)
                path = directory / reference['file']
                require(not path.is_symlink(), 'Symlink is not accepted as trace file')
                trace = load_trace(path, reference['sha256'])
                expected = {'run_id': manifest['run_id'], 'manifest_sha256': digest,
                            'segment_id': row['segment_id'], 'trial_index': index, 'case': row['case'],
                            'group': group, 'evidence_kind': manifest['evidence_kind'], 'models': manifest['models']}
                if manifest['policy'].get('wire_capture'):
                    expected.update(ollama_version=manifest['ollama_version'],
                                    inference_profile=manifest['policy']['inference_profile'])
                require(trace.header['identity'] == expected, 'Trace identity mismatch')
                require(trace.header['mode'] == mode and trace.header['trace_id'] == reference['trace_id']
                        and trace.complete == reference['complete'], 'Trace reference mismatch')
                if trace.footer:
                    require(trace.footer['counts'] == row['counts'] and trace.footer['runtime_events'] == row['events']
                            and trace.footer['error'] == row['error'] and trace.footer['drained'] == row['drained'],
                            'Trace footer differs from trial outcome')
                analysis = analyze(trace, timeline=False)
                status = 'verified_complete' if trace.complete else 'verified_incomplete'
                entry.update(trace=reference, warnings=analysis['warnings'])
                if trace.complete:
                    entry['by_role'] = analysis['by_role']
                    entry['delegate_choices'] = analysis['observed_delegate_choices']
                    for role in analysis['by_role']:
                        key = (group, role['role'], role['model_id'])
                        for metric in METRICS:
                            if role[metric] is not None:
                                totals[key][metric] += role[metric]
                        if role['thinking_nonempty_parts'] is not None:
                            measured_thinking.add(key)
                    decisions[group].update(analysis['observed_delegate_choices'])
            except FileNotFoundError:
                status = 'missing_file'
            except (ValueError, OSError, KeyError, TypeError) as exc:
                status = 'invalid_trace'
                entry['invalid_reason_type'] = type(exc).__name__
        entry['trace_status'] = status
        per_group[group][status] += 1
        trials.append(entry)
    return {
        'format': 'agent-harness-behavior-report-v1', 'run_id': manifest['run_id'], 'manifest_sha256': digest,
        'evidence_kind': manifest['evidence_kind'], 'capture_mode': mode,
        'coverage': {'planned': len(plan), 'observed': len(rows), 'missing': len(plan) - len(rows),
                     'truncated_results_tail': truncated},
        'groups': per_group,
        'complete_trace_role_totals': [
            {'group': group, 'role': role, 'model_id': model, **{k: counts[k] for k in METRICS},
             'thinking_nonempty_parts': counts['thinking_nonempty_parts'] if (group, role, model) in measured_thinking else None}
            for (group, role, model), counts in sorted(totals.items())],
        'complete_trace_delegate_choices': {group: dict(counts) for group, counts in sorted(decisions.items())},
        'trials': trials,
        'limitations': [
            'Only verified complete traces contribute to aggregate behavior counts; other coverage is disclosed.',
            'Selection into complete traces can bias comparisons; do not compare raw totals across unequal coverage.',
            'Counts are observable actions, not explanations, hidden cognition, or causal evidence.',
            'Quality Report includes all recorded failures independently of detailed trace availability.',
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--results', type=Path, required=True)
    p.add_argument('--corpus', type=Path, required=True)
    p.add_argument('--json-out', type=Path)
    args = p.parse_args()
    emit_json(behavior_report(args.manifest, args.results, args.corpus), args.json_out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
