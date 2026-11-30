"""Bounded, local stdio JSONL transport for graphical chat clients.

The client owns visible conversation persistence. Only the current successful
session's native SDK history is held in memory; switching sessions explicitly
projects the visible transcript, never reconstructing hidden tool events.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

VERSION = 1
MAX_LINE = 4 * 1024 * 1024
MAX_MESSAGES = 513


@dataclass(frozen=True)
class Request:
    id: str
    session_id: str
    messages: tuple[tuple[str, str], ...]

    @property
    def prompt(self):
        return self.messages[-1][1]


def parse_request(line: bytes) -> Request:
    if not line.endswith(b'\n') or len(line) > MAX_LINE:
        raise ValueError('invalid_line')
    obj = json.loads(line)
    if (not isinstance(obj, dict) or set(obj) != {'v', 'op', 'id', 'session_id', 'messages'}
            or type(obj['v']) is not int or obj['v'] != VERSION or obj['op'] != 'turn'):
        raise ValueError('invalid_envelope')
    for key in ('id', 'session_id'):
        if not isinstance(obj[key], str) or not 1 <= len(obj[key]) <= 128:
            raise ValueError('invalid_identity')
    rows = obj['messages']
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_MESSAGES or len(rows) % 2 != 1:
        raise ValueError('invalid_transcript')
    messages = []
    for i, row in enumerate(rows):
        role = 'user' if i % 2 == 0 else 'assistant'
        if (not isinstance(row, dict) or set(row) != {'role', 'content'}
                or row['role'] != role or not isinstance(row['content'], str)):
            raise ValueError('invalid_message')
        messages.append((role, row['content']))
    if not messages[-1][1].strip():
        raise ValueError('empty_prompt')
    return Request(obj['id'], obj['session_id'], tuple(messages))


class ConversationState:
    def __init__(self):
        self.session_id = None
        self.visible = ()
        self.native = []

    def prepare(self, request, project):
        previous = request.messages[:-1]
        if request.session_id == self.session_id:
            if previous != self.visible:
                raise ValueError('transcript_conflict')
            return self.native, 'native_continuation'
        if previous:
            return project(previous), 'visible_projection'
        return [], 'fresh'

    def commit(self, request, answer, history):
        if not isinstance(answer, str):
            raise ValueError('invalid_answer')
        self.session_id = request.session_id
        self.visible = request.messages + (('assistant', answer),)
        self.native = history


def project_visible(messages):
    # Import only for actual SDK execution. Do not invent native tool history.
    from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, UserPromptPart
    return [ModelRequest(parts=[UserPromptPart(content)]) if role == 'user'
            else ModelResponse(parts=[TextPart(content)]) for role, content in messages]


def emit(stream, kind, **fields):
    stream.write(json.dumps({'v': VERSION, 'type': kind, **fields}, ensure_ascii=True,
                            allow_nan=False, separators=(',', ':')) + '\n')
    stream.flush()
