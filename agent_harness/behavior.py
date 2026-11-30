"""Opt-in local behavioral evidence; no model SDK dependency."""
from __future__ import annotations

import hashlib
import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

FORMAT = 'agent-harness-behavior-v1'
MODES = ('operational', 'behavioral', 'full')
DEFAULT_MAX_BYTES = 64 * 1024 * 1024


class Recorder:
    """One exclusive, incrementally flushed JSONL file per turn.

    Content is untrusted research data, not instructions. A trace can be
    incomplete independently of whether its agent run succeeded.
    """

    def __init__(self, path: Path, mode: str, identity: dict, max_bytes=DEFAULT_MAX_BYTES):
        if mode not in MODES[1:] or type(max_bytes) is not int or max_bytes < 1:
            raise ValueError('Invalid detailed capture configuration')
        self.path, self.mode = path, mode
        self.trace_id = uuid4().hex
        self.root_id = 'principal-' + self.trace_id
        self.max_bytes = max_bytes
        self._hash = hashlib.sha256()
        self._sequence = self._bytes = 0
        self._start = time.monotonic()
        self._truncated = self._capture_error = self._finished = self._closed = False
        self.complete = False
        self._stream = os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb')
        try:
            self._write('trace_start', None, {
                'format': FORMAT, 'mode': mode, 'trace_id': self.trace_id, 'root_id': self.root_id,
                'identity': identity, 'utc': datetime.now(timezone.utc).isoformat(),
                'max_bytes': max_bytes, 'boundary': 'normalized-model-api',
            }, force=True)
        except BaseException:
            self._stream.close()
            raise

    def _write(self, kind, scope, data, *, force=False):
        if self._closed or self._finished:
            return
        if self._truncated and not force:
            return
        row = {'seq': self._sequence + 1, 'elapsed_seconds': time.monotonic() - self._start,
               'kind': kind, 'scope': scope, 'data': data}
        encoded = (json.dumps(row, ensure_ascii=True, allow_nan=False, separators=(',', ':')) + '\n').encode()
        if not force and self._bytes + len(encoded) > self.max_bytes:
            self._truncated = True
            self._write('capture_truncated', None, {'reason': 'byte_limit'}, force=True)
            return
        self._stream.write(encoded)
        self._stream.flush()
        self._hash.update(encoded)
        self._bytes += len(encoded)
        self._sequence += 1

    @property
    def accepting(self):
        return not (self._closed or self._finished or self._truncated)

    def record(self, kind, scope, build):
        """Snapshot before model/framework mutation; serialization failure is disclosed."""
        if self._closed or self._finished or self._truncated:
            return
        try:
            data = build()
            self._write(kind, scope, data)
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            self._capture_error = True
            self._write('capture_error', scope, {'event': kind, 'error_type': type(exc).__name__}, force=True)

    def capture_error(self, kind, scope, exc):
        if not self._closed and not self._finished:
            self._capture_error = True
            self._write('capture_error', scope, {'event': kind, 'error_type': type(exc).__name__}, force=True)

    def finish(self, *, error, drained, counts=None, events=None):
        if self._closed or self._finished:
            return
        self.complete = bool(drained and not self._truncated and not self._capture_error)
        self._write('trace_end', None, {'complete': self.complete, 'error': error, 'drained': drained,
                                      'counts': counts, 'runtime_events': events or [],
                                      'truncated': self._truncated, 'capture_error': self._capture_error}, force=True)
        self._finished = True

    def close(self):
        if self._closed:
            return
        try:
            if not self._finished:
                self.finish(error='interrupted', drained=False)
        finally:
            self._closed = True
            self._stream.close()

    def reference(self):
        if not self._closed:
            raise RuntimeError('Close trace before recording its reference')
        return {'file': self.path.name, 'sha256': self._hash.hexdigest(),
                'trace_id': self.trace_id, 'mode': self.mode, 'complete': self.complete}


@contextmanager
def capture_to(directory: Path, mode: str, identity: dict):
    if mode not in MODES:
        raise ValueError('Unknown capture mode')
    if mode == 'operational':
        yield None
        return
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    recorder = Recorder(directory / (uuid4().hex + '.behavior.jsonl'), mode, identity)
    try:
        yield recorder
    finally:
        recorder.close()
