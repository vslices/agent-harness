"""Native Pydantic AI observation without changing prompts or enabling streaming."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict
from uuid import uuid4

from pydantic_ai import capture_run_messages
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic_ai.models.wrapper import WrapperModel

from .behavior import Recorder

_active: ContextVar[tuple[Recorder, dict] | None] = ContextVar('behavior_scope', default=None)
_tool_call: ContextVar[str | None] = ContextVar('behavior_tool_call', default=None)

# Behavioral excludes provider reasoning and opaque metadata. Full is the native
# normalized message representation, NOT raw HTTP or hidden internal computation.
_MESSAGE_FIELDS = {'kind', 'timestamp', 'instructions', 'run_id', 'conversation_id', 'state',
                   'model_name', 'model_id', 'provider_name', 'finish_reason', 'usage'}
_PART_FIELDS = {'part_kind', 'content', 'tool_name', 'tool_call_id', 'args', 'outcome',
                'timestamp', 'tool_kind'}


def snapshot(messages, mode):
    data = ModelMessagesTypeAdapter.dump_python(list(messages), mode='json', warnings='error')
    if mode == 'full':
        return data
    result = []
    for message in data:
        row = {key: value for key, value in message.items() if key in _MESSAGE_FIELDS}
        row['parts'] = [
            {'part_kind': 'thinking', 'omitted': True} if part.get('part_kind') == 'thinking'
            else {key: value for key, value in part.items() if key in _PART_FIELDS}
            for part in message['parts']
        ]
        result.append(row)
    return result


def request_data(messages, settings, parameters, mode):
    def tool(t):
        return {'name': t.name, 'description': t.description, 'schema': t.parameters_json_schema}
    return {'messages': snapshot(messages, mode),
            'function_tools': [tool(t) for t in parameters.function_tools],
            'output_tools': [tool(t) for t in parameters.output_tools],
            'output_mode': parameters.output_mode,
            'output_object': asdict(parameters.output_object) if parameters.output_object else None,
            'settings': {key: settings[key] for key in ('temperature', 'max_tokens', 'top_p', 'seed', 'thinking')
                         if settings is not None and key in settings}}


def observe(recorder, kind, scope, build):
    # Native serialization may fail on unknown part types; never use repr as a
    # content fallback. IO failures are not hidden.
    try:
        data = build()
    except Exception as exc:
        recorder.capture_error(kind, scope, exc)
        return
    recorder.record(kind, scope, lambda: data)


class ObservedModel(WrapperModel):
    async def request(self, messages, model_settings, model_request_parameters):
        active = _active.get()
        if active is None:
            return await super().request(messages, model_settings, model_request_parameters)
        recorder, scope = active
        request_id = uuid4().hex
        observe(recorder, 'model_request', scope, lambda: {
            'request_id': request_id,
            **request_data(messages, model_settings, model_request_parameters, recorder.mode),
        })
        try:
            result = await super().request(messages, model_settings, model_request_parameters)
        except BaseException as exc:
            recorder.record('model_error', scope, lambda: {'request_id': request_id, 'error_type': type(exc).__name__})
            raise
        observe(recorder, 'model_response', scope, lambda: {
            'request_id': request_id, 'message': snapshot([result], recorder.mode)[0],
        })
        return result


@contextmanager
def delegation_link(tool_call_id):
    token = _tool_call.set(tool_call_id)
    try:
        yield
    finally:
        _tool_call.reset(token)


async def run_observed(agent, prompt, *, recorder, role, model_id, execution_id=None, **kwargs):
    if recorder is None:
        return await agent.run(prompt, **kwargs)
    invocation_id = str(uuid4())
    scope = {'role': role, 'model_id': model_id, 'invocation_id': invocation_id,
             'execution_id': execution_id or recorder.root_id,
             'parent_id': recorder.root_id if execution_id else None,
             'tool_call_id': _tool_call.get() if execution_id else None}
    token = _active.set((recorder, scope))
    try:
        with capture_run_messages() as captured:
            recorder.record('invocation_start', scope, lambda: {})
            error = None
            try:
                return await agent.run(prompt, run_id=invocation_id, **kwargs)
            except BaseException as exc:
                error = type(exc).__name__
                raise
            finally:
                observe(recorder, 'invocation_end', scope, lambda: {
                    'native_error': error, 'history': snapshot(captured, recorder.mode),
                })
    finally:
        _active.reset(token)
