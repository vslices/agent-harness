import hashlib
import json

import pytest

from agent_harness.behavior import Recorder, capture_to


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_operational_never_creates_content_directory(tmp_path):
    path = tmp_path / 'traces'
    with capture_to(path, 'operational', {}) as recorder:
        assert recorder is None
    assert not path.exists()


def test_exclusive_flushed_and_hashed(tmp_path):
    path = tmp_path / 'test.behavior.jsonl'
    with capture_to(tmp_path / 'nested', 'full', {'trial_index': 1}) as rec:
        rec.record('model_request', None, lambda: {'text': 'synthetic data'})
        assert len(rows(rec.path)) == 2
        rec.finish(error=None, drained=True)
    assert rec.reference()['sha256'] == hashlib.sha256(rec.path.read_bytes()).hexdigest()
    assert rec.reference()['complete']
    one = Recorder(path, 'behavioral', {})
    try:
        with pytest.raises(FileExistsError):
            Recorder(path, 'full', {})
    finally:
        one.close()
    assert not rows(path)[-1]['data']['complete']


def test_byte_limit_explicit_incomplete(tmp_path):
    rec = Recorder(tmp_path / 'small.behavior.jsonl', 'full', {}, max_bytes=1024)
    rec.record('model_response', None, lambda: {'text': 'a' * 10000})
    rec.finish(error=None, drained=True)
    rec.close()
    assert [r['kind'] for r in rows(rec.path)] == ['trace_start', 'capture_truncated', 'trace_end']
    assert not rec.reference()['complete']


def test_serialization_failure_disclosed_without_repr(tmp_path):
    with capture_to(tmp_path, 'behavioral', {}) as rec:
        rec.record('model_response', None, lambda: {'bad': object()})
        rec.finish(error=None, drained=True)
    assert not rec.reference()['complete']
    assert rows(rec.path)[1]['kind'] == 'capture_error'


def test_interrupted_capture_has_footer(tmp_path):
    with pytest.raises(RuntimeError):
        with capture_to(tmp_path, 'full', {}) as rec:
            raise RuntimeError('synthetic exception content')
    assert rows(rec.path)[-1]['data']['error'] == 'interrupted'
    assert 'synthetic exception content' not in rec.path.read_text()
