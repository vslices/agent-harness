from __future__ import annotations

import hashlib
import json
from dataclasses import asdict

import pytest

from agent_harness.benchmark import serialize
from agent_harness.lab import Case, groups, score
from agent_harness.report import bootstrap_interval, load_report, markdown, prepare_resume
from agent_harness.trial_plan import build_manifest, result_lock, write_manifest


def fixture(tmp_path, *, reps=2, n=2):
    cases = tuple(Case(f'case-{i}', f'Rule {i} is mandatory.', (f'Rule {i} is mandatory.',))
                  for i in range(n))
    corpus = tmp_path / 'corpus.json'
    corpus.write_bytes(serialize(cases).encode())
    results = tmp_path / 'results.jsonl'
    all_groups = groups('p', 'r', 'e')
    selected = (all_groups[0], all_groups[5])
    trials = [(rep, case, group) for rep in range(reps) for case in cases for group in selected]
    common = {
        'run_id': 'synthetic', 'mode': 'local-ollama', 'evidence_kind': 'scripted-test',
        'revision': 'h', 'tsdantic_revision': 't', 'ollama_version': 'test',
        'corpus_sha256': hashlib.sha256(corpus.read_bytes()).hexdigest(), 'order_seed': 42,
        'models': [], 'principal': 'p', 'worker_output': 'native', 'policy': {'tokens': 1000},
    }
    manifest = build_manifest(common, cases, selected, reps, trials, {})
    manifest_path, digest = write_manifest(results, manifest)
    rows = []
    for index, (rep, case, group) in enumerate(trials):
        good = group.id == 'F'
        output = json.dumps({'evidence': list(case.expected)}) if good else 'invalid'
        counts = {'requests': 4 if good else 1, 'input_tokens': 40 if good else 10,
                  'output_tokens': 8 if good else 2, 'unmeasured_requests': 0}
        rows.append({**common, 'manifest_sha256': digest, 'segment_id': 'segment-1',
                     'case': case.id, 'case_family': case.family,
                     'difficulty': case.difficulty, 'split': case.split, 'group': asdict(group),
                     'repetition': rep, 'trial_index': index, 'output': output, 'score': asdict(score(case, output)),
                     'error': None, 'drained': True, 'counts': counts, 'elapsed_seconds': 2.0 if good else 1.0,
                     'model_usage': [{'role': 'principal', 'model_id': 'p', 'counts': dict(counts)}],
                     'events': [], 'memory': {'samples': 0, 'loaded_bytes_sample_max': None,
                                               'vram_bytes_sample_max': None},
                     'monetary_cost': None, 'energy_joules': None})
    return manifest_path, results, corpus, rows


def write_rows(path, rows, tail=''):
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows) + tail, encoding='utf-8')


def test_complete_paired_report_and_evidence_label(tmp_path):
    manifest, results, corpus, rows = fixture(tmp_path)
    write_rows(results, rows)
    r = load_report(manifest, results, corpus)
    assert r['evidence_kind'] == 'scripted-test'
    assert r['coverage'] == {'planned': 8, 'observed': 8, 'missing': 0,
                             'truncated_jsonl_tail': False, 'missing_trial_indices': []}
    assert r['groups']['A']['mean_f1'] == 0.0
    assert r['groups']['F']['mean_f1'] == 1.0
    assert r['groups']['F']['mean_total_tokens_measured'] == 48
    assert r['groups']['F']['max_sampled_vram_bytes'] is None
    pair = r['comparisons']['A:F']
    assert pair['matched_pairs'] == 4 and pair['matched_cases'] == 2
    assert pair['mean_case_delta_f1'] == 1.0 and pair['mean_paired_token_delta'] == 36
    assert pair['exploratory_cluster_bootstrap_95'] is None
    assert 'scripted-test' in markdown(r) and '8/8' in markdown(r)


def test_interrupted_run_keeps_failures_and_does_not_impute_missing(tmp_path):
    manifest, results, corpus, rows = fixture(tmp_path)
    rows[0]['error'], rows[0]['output'] = 'TimeoutError', None
    # The score is already invalid/zero for this trial.
    write_rows(results, rows[:3], tail='{"run_id":')
    r = load_report(manifest, results, corpus)
    assert r['coverage']['missing'] == 5 and r['coverage']['truncated_jsonl_tail']
    assert r['groups']['A']['errors'] == 1 and r['groups']['A']['observed'] == 2
    assert r['groups']['F']['observed'] == 1 and r['groups']['F']['mean_f1'] == 1.0
    assert r['comparisons']['A:F']['matched_pairs'] == 1
    assert r['comparisons']['A:F']['missing_pairs'] == 3
    assert 'incomplete final JSONL' in markdown(r)


def test_manifest_only_run(tmp_path):
    manifest, results, corpus, _ = fixture(tmp_path)
    r = load_report(manifest, results, corpus)
    assert r['coverage']['observed'] == 0
    assert r['groups']['A']['mean_f1'] is None and r['comparisons']['A:F']['mean_case_delta_f1'] is None


def test_unknown_usage_excluded_and_other_runs_not_combined(tmp_path):
    manifest, results, corpus, rows = fixture(tmp_path)
    rows[1]['counts']['unmeasured_requests'] = 1
    rows[1]['model_usage'][0]['counts']['unmeasured_requests'] = 1
    rows[1]['error'], rows[1]['output'] = 'unmeasured_usage', None
    rows[1]['score'] = asdict(score(Case('case-0', 'Rule 0 is mandatory.', ('Rule 0 is mandatory.',)), None))
    write_rows(results, [{'run_id': 'other'}] + rows)
    r = load_report(manifest, results, corpus)
    assert r['coverage']['observed'] == 8
    assert r['groups']['F']['token_measured_trials'] == 3
    assert r['comparisons']['A:F']['token_measured_pairs'] == 3


@pytest.mark.parametrize('change,message', [
    ('duplicate', 'Duplicate'),
    ('hash', 'hash mismatch'),
    ('score', 'Stored score'),
    ('config', 'configuration mismatch'),
    ('index', 'Unplanned'),
    ('usage', 'attribution mismatch'),
    ('metadata', 'metadata mismatch'),
    ('malformed', 'Malformed JSONL'),
])
def test_reject_corrupt_or_mixed_evidence(tmp_path, change, message):
    manifest, results, corpus, rows = fixture(tmp_path)
    if change == 'duplicate':
        rows.append(dict(rows[0]))
    elif change == 'hash':
        rows[0]['manifest_sha256'] = 'wrong'
    elif change == 'score':
        rows[0]['score']['f1'] = 1.0
    elif change == 'config':
        rows[0]['principal'] = 'different'
    elif change == 'index':
        rows[0]['trial_index'] = 99
    elif change == 'usage':
        rows[0]['model_usage'][0]['counts']['input_tokens'] = 999
    elif change == 'metadata':
        rows[0]['difficulty'] = 'hard'
    write_rows(results, rows, tail='bad\n' if change == 'malformed' else '')
    with pytest.raises(ValueError, match=message):
        load_report(manifest, results, corpus)


def test_reject_changed_corpus(tmp_path):
    manifest, results, corpus, rows = fixture(tmp_path)
    write_rows(results, rows)
    corpus.write_bytes(corpus.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='Corpus hash'):
        load_report(manifest, results, corpus)


def test_exploratory_interval_resamples_cases_deterministically(tmp_path):
    manifest, results, corpus, rows = fixture(tmp_path, reps=3, n=5)
    write_rows(results, rows)
    report = load_report(manifest, results, corpus)
    assert report['comparisons']['A:F']['exploratory_cluster_bootstrap_95'] == [1.0, 1.0]
    assert bootstrap_interval([0, 1, 0, -1, 0.5]) == bootstrap_interval([0, 1, 0, -1, 0.5])


def test_resume_checks_exact_config_and_prefix(tmp_path):
    manifest, results, corpus, rows = fixture(tmp_path)
    write_rows(results, rows[:3])
    candidate = json.loads(manifest.read_text())
    candidate['utc'] = 'another segment time'
    digest, completed = prepare_resume(manifest, results, corpus.read_bytes(), candidate)
    assert completed == 3 and digest == rows[0]['manifest_sha256']
    candidate['policy']['tokens'] += 1
    with pytest.raises(ValueError, match='configuration'):
        prepare_resume(manifest, results, corpus.read_bytes(), candidate)


@pytest.mark.parametrize('change,message', [
    ('hole', 'contiguous'),
    ('order', 'contiguous'),
    ('truncated', 'truncated'),
    ('newline', 'final newline'),
    ('undrained', 'undrained'),
])
def test_resume_denies_unsafe_or_incomplete_prefix(tmp_path, change, message):
    manifest, results, corpus, rows = fixture(tmp_path)
    if change == 'hole':
        selected = [rows[0], rows[2]]
    elif change == 'order':
        selected = [rows[1], rows[0]]
    else:
        selected = rows[:2]
    if change == 'undrained':
        selected[0]['drained'] = False
        selected[0]['error'], selected[0]['output'] = 'worker_not_stopped', None
    write_rows(results, selected, tail='{"run_id":' if change == 'truncated' else '')
    if change == 'newline':
        results.write_bytes(results.read_bytes().rstrip(b'\n\r'))
    with pytest.raises(ValueError, match=message):
        prepare_resume(manifest, results, corpus.read_bytes(), json.loads(manifest.read_text()))


def test_lock_is_exclusive_and_does_not_remove_existing_lock(tmp_path):
    results = tmp_path / 'results.jsonl'
    lock = tmp_path / 'results.jsonl.lock'
    with result_lock(results):
        assert lock.exists()
        with pytest.raises(FileExistsError):
            with result_lock(results):
                pytest.fail('Concurrent writer allowed')
        assert lock.exists()
    assert not lock.exists()
    lock.write_text('existing')
    with pytest.raises(FileExistsError):
        with result_lock(results):
            pytest.fail('Stale lock silently removed')
    assert lock.read_text() == 'existing'


def test_report_segments_disclose_resume(tmp_path):
    manifest, results, corpus, rows = fixture(tmp_path)
    for row in rows[4:]:
        row['segment_id'] = 'segment-2'
    write_rows(results, rows)
    report = load_report(manifest, results, corpus)
    assert report['segments'] == [
        {'id': 'segment-1', 'observed': 4, 'first_index': 0, 'last_index': 3},
        {'id': 'segment-2', 'observed': 4, 'first_index': 4, 'last_index': 7},
    ]
