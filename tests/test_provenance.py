import copy

import pytest

from agent_harness.provenance import build, verify, write_new


def spec():
    return {'hypothesis_id': 'H1', 'statement': 'Delegation improves quality under matched conditions.',
            'protocol': 'design.md', 'evidence': [
                {'path': 'result.jsonl', 'kind': 'results', 'relation': 'challenges',
                 'locator': 'trial_index=7', 'notes': 'Negative outcome retained.'}]}


def test_artifact_identity_and_negative_evidence(tmp_path):
    (tmp_path / 'design.md').write_text('design')
    (tmp_path / 'result.jsonl').write_text('negative')
    dossier = build(tmp_path, spec())
    assert dossier['evidence'][0]['relation'] == 'challenges'
    report = verify(tmp_path, dossier)
    assert report['all_verified'] and not report['semantic_claims_verified']
    (tmp_path / 'result.jsonl').write_text('changed')
    assert verify(tmp_path, dossier)['artifacts'][1]['status'] == 'changed'
    (tmp_path / 'result.jsonl').unlink()
    assert verify(tmp_path, dossier)['artifacts'][1]['status'] == 'missing'


@pytest.mark.parametrize('path', ['../secret', '/secret', 'C:/secret', 'folder\\secret', 'a/../b', './design.md'])
def test_reject_noncanonical_paths(tmp_path, path):
    s = spec()
    s['protocol'] = path
    with pytest.raises(ValueError):
        build(tmp_path, s)


def test_reject_duplicate_locators_and_unknown_relation(tmp_path):
    (tmp_path / 'design.md').write_text('design')
    (tmp_path / 'result.jsonl').write_text('negative')
    s = spec()
    s['evidence'].append(copy.deepcopy(s['evidence'][0]))
    with pytest.raises(ValueError, match='Duplicate'):
        build(tmp_path, s)
    s = spec()
    s['evidence'][0]['relation'] = 'proved'
    with pytest.raises(ValueError, match='classification'):
        build(tmp_path, s)


def test_dossier_never_overwrites(tmp_path):
    path = tmp_path / 'dossier.json'
    write_new(path, {'first': True})
    with pytest.raises(FileExistsError):
        write_new(path, {'second': True})
    assert 'first' in path.read_text()
