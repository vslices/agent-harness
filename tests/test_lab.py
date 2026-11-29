import json
from pathlib import Path

import pytest

from agent_harness.lab import Case, groups, load_corpus, matching_lines, score


def test_comparable_group_configurations():
    a, b, c, d, e, f = groups('9B', '4B', '0.8B')
    assert ''.join(g.id for g in (a, b, c, d, e, f)) == 'ABCDEF'
    assert not a.tools and b.tools and c.tools and c.review
    assert not a.allowed and not b.allowed and not c.allowed
    assert d.research == d.extract == '9B'
    assert e.research == '4B' and e.extract is None
    assert f.research == '4B' and f.extract == '0.8B'


@pytest.mark.parametrize('output,valid,tp,fp,fn', [
    ('{"evidence":["a","b"]}', True, 2, 0, 0),
    ('{"evidence":["a","c"]}', True, 1, 1, 1),
    ('{"evidence":["a","a","b"]}', True, 2, 1, 0),
    ('{"evidence":[]}', True, 0, 0, 2),
    ('{}', False, 0, 0, 2), ('not json', False, 0, 0, 2),
    ('{"evidence":[1]}', False, 0, 0, 2), (None, False, 0, 0, 2),
])
def test_rubric(output, valid, tp, fp, fn):
    result = score(Case('test', 'a\nb\nc', ('a', 'b')), output)
    assert (result.valid, result.true_positive, result.false_positive, result.false_negative) == (valid, tp, fp, fn)
    assert result.exact == (valid and fp == fn == 0)
    assert result.f1 == 2 * tp / (2 * tp + fp + fn)


def test_corpus_grounded_and_prompt_does_not_leak_labels():
    cases = load_corpus(Path('experiments/corpus.json'))
    assert len(cases) == 4
    for case in cases:
        assert all(line in case.source.splitlines() for line in case.expected)
        assert json.dumps(case.expected) not in case.prompt()
        assert score(case, json.dumps({'evidence': case.expected})).exact


def test_invalid_corpus(tmp_path):
    path = tmp_path / 'corpus.json'
    path.write_text('[{"id":"x","source":"a","expected":["b"]}]')
    with pytest.raises(ValueError):
        load_corpus(path)


def test_literal_tool():
    assert matching_lines('one\nTwo\none more', 'one') == ['one', 'one more']
    assert matching_lines('one', '') == []
