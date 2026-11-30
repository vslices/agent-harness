from __future__ import annotations

import json
from collections import Counter
from itertools import combinations

import pytest

from agent_harness.benchmark import (contradiction_answers, feasibility_answers, generate, serialize,
                                     state_answers)
from agent_harness.lab import Case, FAMILIES, load_corpus, score, select_cases


@pytest.mark.parametrize('split', ['development', 'evaluation'])
def test_balanced_reproducible_corpus(split, tmp_path):
    cases = generate(split)
    assert len(cases) == 36
    assert serialize(cases) == serialize(generate(split))
    assert len({c.id for c in cases}) == len({c.source for c in cases}) == 36
    assert Counter((c.family, c.difficulty) for c in cases) == Counter(
        {(family, level): 3 for family in FAMILIES for level in ('easy', 'medium', 'hard')})
    path = tmp_path / 'cases.json'
    path.write_text(serialize(cases), encoding='utf-8')
    assert load_corpus(path) == cases
    for c in cases:
        assert c.split == split
        assert c.prompt().endswith(c.source)
        assert '"expected":' not in c.prompt()
        assert score(c, json.dumps({c.answer_key: c.expected})).exact
    assert all(any(not c.expected for c in cases if c.family == f) for f in FAMILIES)
    assert all(any(c.expected for c in cases if c.family == f) for f in FAMILIES)


def test_splits_do_not_share_ids_or_source():
    dev, eval_ = generate('development'), generate('evaluation')
    assert not {c.id for c in dev} & {c.id for c in eval_}
    assert not {c.source for c in dev} & {c.source for c in eval_}


def test_all_generated_derived_cases_match_independent_reference():
    # Reference checks parse emitted source, not internal generation state.
    for c in generate('development') + generate('evaluation'):
        if c.family == 'extraction':
            assert all(line in c.source.splitlines() for line in c.expected)
            assert not any('Example only' in line or 'Assistant:' in line for line in c.expected)
            continue
        data = json.loads(c.source)
        if c.family == 'contradiction':
            claims = {q['id']: q for q in data['claims']}
            expected = set()
            for x, y in combinations(sorted(claims), 2):
                a, b = claims[x], claims[y]
                if a['subject'] == b['subject'] and a['attribute'] == b['attribute'] and a['value'] != b['value']:
                    expected.add(x + '/' + y)
        elif c.family == 'feasibility':
            rules = data['requirements']
            expected = set()
            for o in data['options']:
                violations = (o['capacity'] < rules['min_capacity'], o['cost'] > rules['max_cost'],
                              o['zone'] not in rules['allowed_zones'],
                              o['zone'] == rules['accessible_in_zone'] and not o['accessible'])
                if not any(violations):
                    expected.add(o['id'])
        else:
            # Evaluate each key independently backwards from the last SET/REMOVE.
            expected = set()
            for key in {e['key'] for e in data['events']}:
                events = [e for e in data['events'] if e['key'] == key]
                delta = 0
                present = False
                for event in reversed(events):
                    if event['op'] == 'ADD':
                        delta += event['value']
                        present = True
                    elif event['op'] == 'SET':
                        delta += event['value']
                        present = True
                        break
                    else:
                        break
                if present:
                    expected.add(f'{key}={delta}')
        assert set(c.expected) == expected, c.id


def test_contradiction_all_pairs_and_permutation_invariance():
    claims = [{'id': f'C{i:02}', 'subject': 'S', 'attribute': 'A', 'value': v}
              for i, v in enumerate((1, 2, 1, 3), 1)]
    expected = ('C01/C02', 'C01/C04', 'C02/C03', 'C02/C04', 'C03/C04')
    assert contradiction_answers(claims) == expected
    assert contradiction_answers(list(reversed(claims))) == expected
    assert contradiction_answers(claims + [{'id': 'C05', 'subject': 'Other', 'attribute': 'A', 'value': 2}]) == expected


def test_feasibility_inclusive_bounds_and_condition():
    rules = {'min_capacity': 3, 'max_cost': 4, 'allowed_zones': ['Z1', 'Z2'], 'accessible_in_zone': 'Z2'}
    base = {'capacity': 3, 'cost': 4, 'zone': 'Z2', 'accessible': True}
    rows = [{'id': 'yes', **base}, {'id': 'no', **base, 'accessible': False},
            {'id': 'other', **base, 'zone': 'Z1', 'accessible': False},
            {'id': 'expensive', **base, 'cost': 5}]
    assert feasibility_answers(rules, rows) == ('other', 'yes')
    assert feasibility_answers(rules, list(reversed(rows))) == ('other', 'yes')


def test_state_absent_add_remove_and_zero():
    events = [{'op': 'ADD', 'key': 'K1', 'value': 2}, {'op': 'REMOVE', 'key': 'K1'},
              {'op': 'ADD', 'key': 'K1', 'value': -1}, {'op': 'SET', 'key': 'K2', 'value': 0},
              {'op': 'REMOVE', 'key': 'K3'}]
    assert state_answers(events) == ('K1=-1', 'K2=0')
    assert state_answers(events + [{'op': 'REMOVE', 'key': 'K1'}, {'op': 'REMOVE', 'key': 'K2'}]) == ()


@pytest.mark.parametrize('output,valid,exact,f1', [
    ('{"answers":[]}', True, True, 1.0),
    ('{"answers":["extra"]}', True, False, 0.0),
    ('{"answers":[],"answers":[]}', False, False, 0.0),
    ('{"answers":[NaN]}', False, False, 0.0),
    ('{"evidence":[]}', False, False, 0.0),
    (None, False, False, 0.0),
])
def test_empty_answer_scoring_and_strict_json(output, valid, exact, f1):
    result = score(Case('empty', '[]', (), family='state'), output)
    assert (result.valid, result.exact, result.f1) == (valid, exact, f1)


def test_selection_explicit_ids_and_intersection():
    cases = generate('development')
    selected = select_cases(cases, families=['state'], difficulties=['easy'])
    assert len(selected) == 3
    assert select_cases(cases, ids=[selected[0].id], families=['state']) == selected[:1]
    with pytest.raises(ValueError, match='Unknown'):
        select_cases(cases, ids=['missing'])
    with pytest.raises(ValueError, match='No cases'):
        select_cases(cases, ids=[selected[0].id], families=['extraction'])


@pytest.mark.parametrize('bad', [
    '{"id":"x","source":"a","expected":"a"}',
    '{"id":"x","source":"a","expected":[1]}',
    '{"id":"x","source":"a","expected":[],"family":"invented"}',
    '{"id":"x","source":"a","expected":[],"difficulty":"invented"}',
    '{"id":"x","id":"y","source":"a","expected":[]}',
])
def test_malformed_corpus_rejected(bad, tmp_path):
    path = tmp_path / 'invalid.json'
    path.write_text('[' + bad + ']')
    with pytest.raises(ValueError):
        load_corpus(path)
