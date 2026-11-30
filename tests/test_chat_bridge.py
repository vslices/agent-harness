import json
import pytest

from agent_harness.chat_bridge import MAX_LINE, ConversationState, parse_request


def request(session, messages, id='r'):
    return parse_request((json.dumps({'v': 1, 'op': 'turn', 'id': id, 'session_id': session,
                        'messages': [{'role': role, 'content': text} for role, text in messages]})
                          + '\n').encode())


def test_native_continuation_and_explicit_projection():
    state = ConversationState()
    first = request('a', [('user', 'hello')])
    assert state.prepare(first, lambda _: pytest.fail('projection')) == ([], 'fresh')
    native = [object()]
    state.commit(first, 'hi', native)
    previous = [('user', 'hello'), ('assistant', 'hi')]
    second = request('a', previous + [('user', 'again')])
    history, mode = state.prepare(second, lambda _: pytest.fail('projection'))
    assert history is native and mode == 'native_continuation'
    with pytest.raises(ValueError, match='transcript_conflict'):
        state.prepare(request('a', [('user', 'changed')]), list)
    other = request('b', previous + [('user', 'again')])
    assert state.prepare(other, list) == (previous, 'visible_projection')
    # A failed or uncommitted turn must not change the native continuation.
    assert state.prepare(second, list) == (native, 'native_continuation')


@pytest.mark.parametrize('line', [b'', b'{}', b'{}\n', b'x' * (MAX_LINE + 1),
    b'{"v":1,"op":"turn","id":"r","session_id":"s","messages":[{"role":"system","content":"x"}]}\n',
    b'{"v":true,"op":"turn","id":"r","session_id":"s","messages":[{"role":"user","content":"x"}]}\n',
    b'{"v":1,"op":"turn","id":"r","session_id":"s","messages":[{"role":"user","content":" "}]}\n'])
def test_invalid_protocol(line):
    with pytest.raises(ValueError):
        parse_request(line)


def test_result_output_field_does_not_collide_with_stream():
    from io import StringIO
    from agent_harness.chat_bridge import emit
    stream = StringIO()
    emit(stream, 'result', output='answer')
    assert json.loads(stream.getvalue()) == {'v': 1, 'type': 'result', 'output': 'answer'}
