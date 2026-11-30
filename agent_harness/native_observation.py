"""Native Pydantic AI observation without changing prompts or enabling streaming."""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import asdict
from .lab import strict_json
from uuid import uuid4

from pydantic_ai import capture_run_messages
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic_ai.models.wrapper import WrapperModel

from .behavior import Recorder
from .runtime import DelegationRejected

_active: ContextVar[tuple[Recorder, dict] | None] = ContextVar('behavior_scope', default=None)
_wire_request_id: ContextVar[str | None] = ContextVar('behavior_wire_request_id', default=None)
_link: ContextVar[tuple[str | None, str | None]] = ContextVar('behavior_delegation', default=(None, None))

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
            'settings': {key: settings[key] for key in ('temperature', 'max_tokens', 'top_p', 'seed', 'thinking', 'openai_reasoning_effort', 'extra_body')
                         if settings is not None and key in settings}}


def observe(recorder, kind, scope, build):
    # Native serialization may fail on unknown part types; never use repr as a
    # content fallback. IO failures are not hidden.
    if not recorder.accepting:
        return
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
        token = _wire_request_id.set(request_id)
        try:
            result = await super().request(messages, model_settings, model_request_parameters)
        except BaseException as exc:
            recorder.record('model_error', scope, lambda: {'request_id': request_id, 'error_type': type(exc).__name__})
            raise
        finally:
            _wire_request_id.reset(token)
        observe(recorder, 'model_response', scope, lambda: {
            'request_id': request_id, 'message': snapshot([result], recorder.mode)[0],
        })
        return result


async def delegate_observed(runtime, capability, payload, tool_call_id):
    active = _active.get()
    if active is None:
        return await runtime.delegate(capability, payload)
    recorder, scope = active
    delegation_id = uuid4().hex
    token = _link.set((tool_call_id, delegation_id))
    common = {'delegation_id': delegation_id, 'tool_call_id': tool_call_id, 'capability': capability}
    try:
        recorder.record('delegation_start', scope, lambda: {**common, 'payload': payload})
        try:
            result = await runtime.delegate(capability, payload)
        except BaseException as exc:
            recorder.record('delegation_end', scope, lambda: {
                **common, 'outcome': 'rejected' if isinstance(exc, DelegationRejected) else 'error',
                'reason': exc.code if isinstance(exc, DelegationRejected) else type(exc).__name__,
            })
            raise
        recorder.record('delegation_end', scope, lambda: {**common, 'outcome': 'accepted', 'result': result})
        return result
    finally:
        _link.reset(token)


async def run_observed(agent, prompt, *, recorder, role, model_id, execution_id=None, **kwargs):
    if recorder is None:
        return await agent.run(prompt, **kwargs)
    invocation_id = str(uuid4())
    scope = {'role': role, 'model_id': model_id, 'invocation_id': invocation_id,
             'execution_id': execution_id or recorder.root_id,
             'parent_id': recorder.root_id if execution_id else None,
             'tool_call_id': _link.get()[0] if execution_id else None,
             'delegation_id': _link.get()[1] if execution_id else None}
    token = _active.set((recorder, scope))
    try:
        with capture_run_messages() as captured:
            recorder.record('invocation_start', scope, lambda: {})
            error = None
            result = None
            try:
                result = await agent.run(prompt, run_id=invocation_id, **kwargs)
                return result
            except BaseException as exc:
                error = type(exc).__name__
                raise
            finally:
                def final_history():
                    messages = result.all_messages() if result is not None else captured
                    return {'native_error': error, 'history': snapshot(messages, recorder.mode),
                            'new_message_start': len(messages) - len(result.new_messages())
                            if result is not None else None}
                observe(recorder, 'invocation_end', scope, final_history)
    finally:
        _active.reset(token)


def wire_hooks(origin, enabled):
    """Optional exact JSON body capture for the trusted local SDK path, never headers."""
    if not enabled:
        return {}
    async def capture(request):
        active, request_id = _active.get(), _wire_request_id.get()
        if active is None or request_id is None:
            return
        recorder, scope = active
        if recorder.mode != 'full' or not recorder.accepting:
            return
        if request.method != 'POST' or str(request.url) != origin + '/v1/chat/completions':
            recorder.capture_error('wire_request', scope, ValueError('Unexpected local wire route'))
            return
        def body():
            payload = strict_json(request.content.decode('utf-8'))
            if not isinstance(payload, dict):
                raise ValueError('Invalid wire payload')
            return {'request_id': request_id, 'body': payload}
        observe(recorder, 'wire_request', scope, body)
    return {'request': [capture]}
