"""Coverage-aware reporting from a specific immutable run plan. No model calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from statistics import mean, median

from .lab import parse_corpus, score, strict_json
from .trial_plan import COMMON_FIELDS, FORMAT, require_appendable
from .replay import check_reference

COUNT_FIELDS = ('requests', 'input_tokens', 'output_tokens', 'unmeasured_requests')
OUTCOMES = {'started', 'succeeded', 'failed', 'rejected', 'cancelled'}
EVIDENCE = {'scripted-test', 'local-provider-unattested'}
PAIRS = (('A', 'B'), ('A', 'C'), ('A', 'D'), ('A', 'E'), ('A', 'F'),
         ('B', 'C'), ('B', 'D'), ('B', 'E'), ('E', 'F'), ('D', 'F'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def integer(value):
    return type(value) is int and value >= 0


def average(values):
    values = list(values)
    return mean(values) if values else None


def maximum(values):
    values = list(values)
    return max(values) if values else None


def _unique(items, key, name):
    result = {}
    for item in items:
        k = item[key]
        require(k not in result, f'Duplicate {name}')
        result[k] = item
    return result


def validate_manifest(manifest, corpus):
    require(isinstance(manifest, dict) and manifest.get('format') == FORMAT, 'Unsupported manifest format')
    require(all(key in manifest for key in COMMON_FIELDS), 'Incomplete manifest')
    require(isinstance(manifest['run_id'], str) and bool(manifest['run_id']), 'Invalid run ID')
    require(manifest['evidence_kind'] in EVIDENCE, 'Unknown evidence kind')
    require(manifest['mode'] == 'local-ollama', 'Unsupported execution mode')
    reps = manifest['repetitions']
    require(integer(reps) and reps > 0, 'Invalid repetition count')
    groups = _unique(manifest['groups'], 'id', 'group')
    cases = _unique(manifest['cases'], 'id', 'case')
    require(bool(groups) and set(groups) <= set('ABCDEF') and bool(cases), 'Invalid planned groups/cases')
    require(set(cases) <= set(corpus), 'Manifest contains cases absent from corpus')
    for k, meta in cases.items():
        c = corpus[k]
        require(meta == {'id': c.id, 'family': c.family, 'difficulty': c.difficulty, 'split': c.split},
                'Manifest case metadata mismatch')
    plan = _unique(manifest['trials'], 'index', 'trial index')
    require(all(type(i) is int for i in plan) and set(plan) == set(range(len(plan))),
            'Plan indices must be contiguous')
    actual = set()
    for trial in plan.values():
        require(type(trial['repetition']) is int, 'Invalid planned repetition')
        actual.add((trial['case'], trial['group'], trial['repetition']))
    expected = {(case, group, rep) for case in cases for group in groups for rep in range(reps)}
    require(actual == expected and len(plan) == len(expected), 'Manifest is not a complete paired factorial plan')
    return groups, cases, plan


def read_records(path: Path, run_id: str):
    if not path.exists():
        return [], False  # Manifest can exist before the first trial is recorded.
    data = path.read_bytes()
    lines = data.splitlines(keepends=True)
    rows = []
    truncated = False
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            row = strict_json(line.decode('utf-8'))
        except (ValueError, UnicodeError):
            if i == len(lines) - 1 and not line.endswith((b'\n', b'\r')):
                truncated = True
                continue
            raise ValueError(f'Malformed JSONL record at line {i + 1}') from None
        require(isinstance(row, dict) and isinstance(row.get('run_id'), str), f'Invalid record at line {i + 1}')
        if row['run_id'] == run_id:
            rows.append(row)
    return rows, truncated


def validate_record(row, manifest, digest, groups, cases, plan, corpus):
    require(row.get('manifest_sha256') == digest, 'Record/manifest hash mismatch')
    require(all(key in row and row[key] == manifest[key] for key in COMMON_FIELDS), 'Record configuration mismatch')
    index = row['trial_index']
    require(type(index) is int and index in plan, 'Unplanned trial index')
    trial = plan[index]
    require(row['case'] == trial['case'] and row['group'] == groups[trial['group']]
            and type(row['repetition']) is int and row['repetition'] == trial['repetition'], 'Trial identity mismatch')
    meta = cases[trial['case']]
    require(row['case_family'] == meta['family'] and row['difficulty'] == meta['difficulty']
            and row['split'] == meta['split'], 'Trial case metadata mismatch')
    output = row['output']
    require(output is None or isinstance(output, str), 'Invalid output type')
    error = row['error']
    require(error is None or (isinstance(error, str) and bool(error)), 'Invalid error type')
    require(error is None or output is None, 'Failed trial must not claim successful output')
    require(type(row['drained']) is bool, 'Invalid drain status')
    require(row['drained'] or error is not None, 'Undrained trial cannot be successful')
    calculated = asdict(score(corpus[trial['case']], output))
    # Recompute instead of trusting stored F1 or exact-match labels.
    require(row['score'] == calculated, 'Stored score disagrees with reference rubric')
    counts = row['counts']
    require(all(integer(counts[k]) for k in COUNT_FIELDS), 'Invalid usage counts')
    require(counts['unmeasured_requests'] == 0 or error is not None, 'Unmeasured usage cannot attest success')
    require(isinstance(row.get('segment_id'), str) and bool(row['segment_id']), 'Missing segment ID')
    check_reference(row.get('behavior_trace'), manifest['policy'].get('capture', 'operational'))
    require(number(row['elapsed_seconds']), 'Invalid elapsed time')
    usage = row['model_usage']
    require(isinstance(usage, list) and all(isinstance(x, dict) for x in usage), 'Invalid per-model usage')
    require(all(x.get('role') in ('principal', 'research', 'extract')
                and isinstance(x.get('model_id'), str)
                and all(integer(x['counts'][k]) for k in COUNT_FIELDS) for x in usage), 'Invalid role counts')
    require(sum(x['role'] == 'principal' for x in usage) == 1, 'Expected exactly one principal usage entry')
    require(all(sum(x['counts'][k] for x in usage) == counts[k] for k in COUNT_FIELDS), 'Usage attribution mismatch')
    events = row['events']
    require(isinstance(events, list) and all(isinstance(e, dict) and e.get('outcome') in OUTCOMES for e in events),
            'Invalid delegation events')
    memory = row['memory']
    require(integer(memory['samples']), 'Invalid memory sample count')
    for key in ('loaded_bytes_sample_max', 'vram_bytes_sample_max'):
        require((memory[key] is None and memory['samples'] == 0)
                or (integer(memory[key]) and memory['samples'] > 0), 'Invalid sampled memory')
    for key in ('monetary_cost', 'energy_joules'):
        require(row[key] is None or number(row[key]), 'Invalid measured resource cost')


def summarize(rows, planned):
    observed = len(rows)
    measured = [r for r in rows if r['counts']['unmeasured_requests'] == 0]
    total_tokens = lambda r: r['counts']['input_tokens'] + r['counts']['output_tokens']
    role_totals = defaultdict(lambda: {'requests': 0, 'input_tokens': 0, 'output_tokens': 0})
    for row in measured:
        for entry in row['model_usage']:
            target = role_totals[(entry['role'], entry['model_id'])]
            for key in target:
                target[key] += entry['counts'][key]
    events = [e for row in rows for e in row['events']]
    attempts = sum(e['outcome'] in ('started', 'rejected') for e in events)
    successes = sum(e['outcome'] == 'succeeded' for e in events)
    return {
        'planned': planned, 'observed': observed, 'missing': planned - observed,
        'completion_rate': observed / planned if planned else None,
        'valid_rate': average(r['score']['valid'] for r in rows),
        'exact_rate': average(r['score']['exact'] for r in rows),
        'mean_f1': average(r['score']['f1'] for r in rows),
        'errors': sum(r['error'] is not None for r in rows),
        'error_rate': average(r['error'] is not None for r in rows),
        'median_elapsed_seconds': median(r['elapsed_seconds'] for r in rows) if rows else None,
        'mean_requests': average(r['counts']['requests'] for r in rows),
        'token_measured_trials': len(measured),
        'mean_total_tokens_measured': average(total_tokens(r) for r in measured),
        'role_usage_measured': [{'role': role, 'model_id': model, **counts}
                                for (role, model), counts in sorted(role_totals.items())],
        'delegation_attempts': attempts, 'delegation_successes': successes,
        'delegation_success_rate': successes / attempts if attempts else None,
        'delegation_rejected': sum(e['outcome'] == 'rejected' for e in events),
        'delegation_failed': sum(e['outcome'] in ('failed', 'cancelled') for e in events),
        'invalid_boundary_events': sum(e.get('reason') in ('invalid_request', 'invalid_response') for e in events),
        'memory_measured_trials': sum(r['memory']['samples'] > 0 for r in rows),
        'max_sampled_loaded_bytes': maximum(r['memory']['loaded_bytes_sample_max'] for r in rows
                                           if r['memory']['loaded_bytes_sample_max'] is not None),
        'max_sampled_vram_bytes': maximum(r['memory']['vram_bytes_sample_max'] for r in rows
                                         if r['memory']['vram_bytes_sample_max'] is not None),
        'monetary_cost_measured_trials': sum(r['monetary_cost'] is not None for r in rows),
        'energy_measured_trials': sum(r['energy_joules'] is not None for r in rows),
    }


def bootstrap_interval(case_deltas, *, samples=2000, seed=1729):
    # Cluster by task, not by repeated trial. Exploratory percentile interval, not a significance test.
    if len(case_deltas) < 5:
        return None
    rng = random.Random(seed)
    estimates = sorted(mean(rng.choices(case_deltas, k=len(case_deltas))) for _ in range(samples))
    return [estimates[int(0.025 * (samples - 1))], estimates[int(0.975 * (samples - 1))]]


def compare(left, right, plan, rows):
    def keys(group):
        return {(t['case'], t['repetition']): i for i, t in plan.items() if t['group'] == group}
    a, b = keys(left), keys(right)
    planned = set(a) & set(b)
    matched = sorted(k for k in planned if a[k] in rows and b[k] in rows)
    deltas = defaultdict(list)
    exact = defaultdict(list)
    time_delta, token_delta = [], []
    wins = losses = ties = 0
    for key in matched:
        x, y = rows[a[key]], rows[b[key]]
        d = y['score']['f1'] - x['score']['f1']
        deltas[key[0]].append(d)
        exact[key[0]].append(int(y['score']['exact']) - int(x['score']['exact']))
        wins += d > 0
        losses += d < 0
        ties += d == 0
        time_delta.append(y['elapsed_seconds'] - x['elapsed_seconds'])
        if x['counts']['unmeasured_requests'] == y['counts']['unmeasured_requests'] == 0:
            token_delta.append(sum(y['counts'][k] - x['counts'][k] for k in ('input_tokens', 'output_tokens')))
    per_case = [mean(v) for _, v in sorted(deltas.items())]
    return {
        'left': left, 'right': right, 'planned_pairs': len(planned), 'matched_pairs': len(matched),
        'missing_pairs': len(planned) - len(matched), 'matched_cases': len(per_case),
        'mean_case_delta_f1': average(per_case),
        'mean_case_delta_exact': average(mean(v) for v in exact.values()),
        'exploratory_cluster_bootstrap_95': bootstrap_interval(per_case),
        'right_wins': wins, 'ties': ties, 'right_losses': losses,
        'mean_paired_elapsed_delta_seconds': average(time_delta),
        'token_measured_pairs': len(token_delta),
        'mean_paired_token_delta': average(token_delta),
    }


def load_evidence(manifest_path: Path, results_path: Path, corpus_bytes: bytes):
    manifest_bytes = manifest_path.read_bytes()
    digest = hashlib.sha256(manifest_bytes).hexdigest()
    manifest = strict_json(manifest_bytes.decode('utf-8'))
    require(isinstance(manifest, dict), 'Invalid manifest')
    require(hashlib.sha256(corpus_bytes).hexdigest() == manifest.get('corpus_sha256'), 'Corpus hash mismatch')
    corpus = {case.id: case for case in parse_corpus(corpus_bytes.decode('utf-8'))}
    try:
        groups, cases, plan = validate_manifest(manifest, corpus)
        records, truncated = read_records(results_path, manifest['run_id'])
        for row in records:
            validate_record(row, manifest, digest, groups, cases, plan, corpus)
        rows = _unique(records, 'trial_index', 'recorded trial index')
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError('Malformed manifest or trial record') from exc
    return manifest, digest, groups, cases, plan, rows, truncated


def prepare_resume(manifest_path: Path, results_path: Path, corpus_bytes: bytes, candidate: dict):
    """Require identical plan/config and an intact, ordered prefix; never retry recorded failures."""
    manifest, digest, _, _, plan, rows, truncated = load_evidence(manifest_path, results_path, corpus_bytes)
    expected_name = results_path.name + '.' + manifest['run_id'] + '.manifest.json'
    require(manifest_path.resolve() == results_path.with_name(expected_name).resolve(),
            'Resume manifest must be the sidecar for the results file')
    require({k: v for k, v in manifest.items() if k != 'utc'} ==
            {k: v for k, v in candidate.items() if k != 'utc'}, 'Resume configuration or trial plan changed')
    require(not truncated, 'Cannot append to a truncated JSONL tail')
    require_appendable(results_path)
    require(list(rows) == list(range(len(rows))), 'Resume requires an ordered contiguous trial prefix')
    require(all(row['drained'] for row in rows.values()), 'Cannot resume a run with an undrained worker')
    return digest, len(rows)


def load_report(manifest_path: Path, results_path: Path, corpus_path: Path) -> dict:
    manifest, digest, groups, cases, plan, rows, truncated = load_evidence(
        manifest_path, results_path, corpus_path.read_bytes())
    summary = {}
    strata = {}
    for group in sorted(groups):
        selected = [i for i, trial in plan.items() if trial['group'] == group]
        summary[group] = summarize([rows[i] for i in selected if i in rows], len(selected))
        strata[group] = {}
        for field in ('family', 'difficulty', 'split'):
            strata[group][field] = {}
            for value in sorted({meta[field] for meta in cases.values()}):
                indices = [i for i in selected if cases[plan[i]['case']][field] == value]
                strata[group][field][value] = summarize([rows[i] for i in indices if i in rows], len(indices))
    comparisons = {left + ':' + right: compare(left, right, plan, rows)
                   for left, right in PAIRS if left in groups and right in groups}
    segments = defaultdict(list)
    for index, row in sorted(rows.items()):
        segments[row['segment_id']].append(index)
    return {
        'format': 'agent-harness-report-v1', 'run_id': manifest['run_id'], 'manifest_sha256': digest,
        'evidence_kind': manifest['evidence_kind'], 'corpus_sha256': manifest['corpus_sha256'],
        'configuration': {key: manifest[key] for key in COMMON_FIELDS if key not in ('run_id', 'corpus_sha256')},
        'coverage': {'planned': len(plan), 'observed': len(rows), 'missing': len(plan) - len(rows),
                     'truncated_jsonl_tail': truncated, 'missing_trial_indices': sorted(set(plan) - set(rows))},
        'groups': summary, 'strata': strata, 'comparisons': comparisons,
        'segments': [{'id': key, 'observed': len(indices), 'first_index': min(indices), 'last_index': max(indices)}
                     for key, indices in segments.items()],
        'limitations': [
            'Observed failures are scored zero; missing trials are not imputed. Paired comparisons use observed pairs only.',
            'Scripted tests are software evidence; local provider metadata alone does not attest real model inference.',
            'Group changes may alter both available capabilities and model weights. Differences are not causal attribution.',
            'Token metrics exclude trials with unmeasured usage. Memory is sampled loaded bytes, not physical peak/RSS.',
            'Cluster bootstrap resamples matched cases (minimum five); public synthetic tasks and partial runs limit inference.',
            'Resumed segments can have different model cache and host conditions even when recorded metadata matches.',
        ],
    }


def _fmt(value, places=3):
    return 'n/a' if value is None else f'{value:.{places}f}'


def markdown(report):
    coverage = report['coverage']
    lines = ['# Experimental run report', '',
             f"Evidence: {report['evidence_kind']} (not an attestation of cognitive performance).",
             f"Coverage: {coverage['observed']}/{coverage['planned']} trials; {coverage['missing']} missing.",
             f"Observed execution segments: {len(report['segments'])}.",
             '']
    if coverage['truncated_jsonl_tail']:
        lines += ['Warning: incomplete final JSONL record; excluded and disclosed in coverage.', '']
    lines += ['| Group | Observed/planned | F1 | Exact rate | Error rate | Median seconds | Mean measured tokens |',
              '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for group, row in report['groups'].items():
        lines.append(f"| {group} | {row['observed']}/{row['planned']} | {_fmt(row['mean_f1'])} | "
                     f"{_fmt(row['exact_rate'])} | {_fmt(row['error_rate'])} | "
                     f"{_fmt(row['median_elapsed_seconds'])} | {_fmt(row['mean_total_tokens_measured'], 1)} |")
    lines += ['', '## Paired comparisons (right minus left)', '',
              '| Pair | Matched/planned | Mean case F1 delta | Exploratory 95% interval | W/T/L |',
              '| --- | ---: | ---: | --- | ---: |']
    for pair, row in report['comparisons'].items():
        interval = row['exploratory_cluster_bootstrap_95']
        ci = 'n/a' if interval is None else ' to '.join(_fmt(v) for v in interval)
        lines.append(f"| {pair} | {row['matched_pairs']}/{row['planned_pairs']} | "
                     f"{_fmt(row['mean_case_delta_f1'])} | {ci} | "
                     f"{row['right_wins']}/{row['ties']}/{row['right_losses']} |")
    lines += ['', '## Limitations', ''] + ['- ' + item for item in report['limitations']]
    return '\n'.join(lines) + '\n'


def write_new(path, text):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(text)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--results', type=Path, required=True)
    p.add_argument('--corpus', type=Path, required=True)
    p.add_argument('--json-out', type=Path)
    p.add_argument('--markdown-out', type=Path)
    args = p.parse_args()
    report = load_report(args.manifest, args.results, args.corpus)
    if args.json_out:
        write_new(args.json_out, json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    if args.markdown_out:
        write_new(args.markdown_out, markdown(report))
    else:
        print(markdown(report), end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
