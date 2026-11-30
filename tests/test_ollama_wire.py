"""Exercise the actual SDK and CLI over loopback; never contact real inference."""
from __future__ import annotations

import asyncio
import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace

import pytest

from agent_harness.behavior_report import behavior_report
from agent_harness.replay import analyze, load_trace
from agent_harness.cli import main
from agent_harness.experiment import main as run_experiment
from agent_harness.report import load_report


@contextmanager
def server(cloud_disabled=True, reasoning=False):
    requests = []
    names = ['principal', 'research', 'extract']

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, value, status=200):
            data = json.dumps(value).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            requests.append((self.path, None))
            if self.path == '/api/status':
                self.reply({'cloud': {'disabled': cloud_disabled}})
            elif self.path == '/api/tags':
                self.reply({'models': [{'name': n, 'digest': n + '-digest', 'size': 100,
                                        'details': {'quantization_level': 'Q4'}} for n in names]})
            elif self.path == '/api/version':
                self.reply({'version': 'synthetic'})
            elif self.path == '/api/ps':
                self.reply({'models': [{'size': 100, 'size_vram': 50}]})
            else:
                self.reply({'error': 'unexpected GET'}, 404)

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            requests.append((self.path, data))
            if self.path == '/api/show':
                self.reply({'capabilities': ['completion', 'tools']})
                return
            if self.path != '/v1/chat/completions':
                self.reply({'error': 'unexpected POST'}, 404)
                return
            model = data['model']
            message = {'role': 'assistant', 'content': None}
            finish = 'stop'
            if model == 'extract':
                message['content'] = json.dumps({'constraints': [{'evidence': 'Name must be unique',
                    'rule': 'unique names', 'kind': 'required'}], 'unresolved': []})
            elif model == 'principal':
                completed = [m for m in data['messages'] if m['role'] == 'tool']
                experimental = any('SOURCE (untrusted data)' in str(m.get('content')) for m in data['messages'])
                tools = {t['function']['name'] for t in data.get('tools') or []}
                if 'delegate' not in tools:
                    message['content'] = 'malformed baseline' if experimental else 'Direct'
                elif len(completed) < 2:
                    tool, args = ('list_capabilities', {}) if not completed else (
                        'delegate', {'capability': 'extract', 'payload': {'source': 'Name must be unique'}})
                    message['tool_calls'] = [{'id': 'call_' + str(len(completed)), 'type': 'function',
                        'function': {'name': tool, 'arguments': json.dumps(args)}}]
                    finish = 'tool_calls'
                else:
                    message['content'] = json.dumps({'evidence': ['Name must be unique']}) if experimental else 'Integrated'
            else:
                self.reply({'error': 'unexpected model'}, 400)
                return
            if reasoning:
                message['reasoning'] = f'Scripted reasoning from {model}'
            self.reply({'id': 'synthetic', 'object': 'chat.completion', 'created': 1, 'model': model,
                        'choices': [{'index': 0, 'message': message, 'finish_reason': finish}],
                        'usage': {'prompt_tokens': 10, 'completion_tokens': 2, 'total_tokens': 12}})

    httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{httpd.server_port}/v1', requests
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)


def args(endpoint, trace):
    return SimpleNamespace(endpoint=endpoint, principal='principal', research='research', extract='extract',
                           worker_output='native', seconds=15, requests=12, tokens=1000, delegations=4,
                           trace=trace, prompt='Extract the constraint: Name must be unique')


def test_cli_real_http_sdk_and_native_worker_output(tmp_path, capsys):
    trace = tmp_path / 'trace.jsonl'
    with server() as (endpoint, requests):
        assert asyncio.run(main(args(endpoint, trace))) == 0
    assert 'Principal> Integrated' in capsys.readouterr().out
    calls = [data for path, data in requests if path == '/v1/chat/completions']
    assert [c['model'] for c in calls] == ['principal', 'principal', 'extract', 'principal']
    assert calls[2]['response_format']['type'] == 'json_schema'
    record = json.loads(trace.read_text())
    assert record['error'] is None and record['drained']
    assert record['counts']['requests'] == 4
    assert record['counts']['input_tokens'] == 40
    assert record['counts']['output_tokens'] == 8
    assert [e['outcome'] for e in record['events']] == ['started', 'succeeded']
    assert 'Name must be unique' not in trace.read_text()
    assert record['behavior_trace'] is None
    assert not (tmp_path / 'behavior').exists()


def test_cli_rejects_cloud_before_chat_request(tmp_path):
    with server(cloud_disabled=False) as (endpoint, requests):
        with pytest.raises(ValueError, match='cloud'):
            asyncio.run(main(args(endpoint, tmp_path / 'trace.jsonl')))
    assert [path for path, _ in requests] == ['/api/status']


def test_experiment_persists_negative_and_positive_trials(tmp_path):
    corpus = tmp_path / 'corpus.json'
    corpus.write_text(json.dumps([{'id': 'synthetic', 'source': 'Name must be unique',
                                  'expected': ['Name must be unique']}]))
    results = tmp_path / 'results.jsonl'
    with server() as (endpoint, requests):
        config = args(endpoint, None)
        config.groups, config.repetitions, config.order_seed = 'AF', 1, 42
        config.corpus, config.results = corpus, results
        config.evidence_kind = 'scripted-test'
        assert asyncio.run(run_experiment(config)) == 0
    rows = {row['group']['id']: row for row in map(json.loads, results.read_text().splitlines())}
    assert set(rows) == {'A', 'F'}
    assert rows['A']['score']['valid'] is False and rows['A']['score']['f1'] == 0
    assert rows['F']['score']['exact'] is True and rows['F']['score']['f1'] == 1
    assert rows['A']['counts']['requests'] == 1 and rows['F']['counts']['requests'] == 4
    assert rows['A']['run_id'] == rows['F']['run_id']
    assert rows['F']['monetary_cost'] is None and rows['F']['energy_joules'] is None

    manifest_path, = tmp_path.glob('results.jsonl.*.manifest.json')
    report = load_report(manifest_path, results, corpus)
    assert report['evidence_kind'] == 'scripted-test'
    assert report['coverage']['observed'] == report['coverage']['planned'] == 2
    assert report['groups']['A']['mean_f1'] == 0.0
    assert report['groups']['F']['mean_f1'] == 1.0
    assert report['comparisons']['A:F']['mean_case_delta_f1'] == 1.0


def test_experiment_resume_skips_recorded_trials(tmp_path):
    corpus = tmp_path / 'corpus.json'
    corpus.write_text(json.dumps([{'id': 'synthetic', 'source': 'Name must be unique',
                                  'expected': ['Name must be unique']}]))
    results = tmp_path / 'results.jsonl'
    with server() as (endpoint, requests):
        config = args(endpoint, None)
        config.groups, config.repetitions, config.order_seed = 'AF', 1, 42
        config.corpus, config.results, config.evidence_kind = corpus, results, 'scripted-test'
        assert asyncio.run(run_experiment(config)) == 0
        manifest, = tmp_path.glob('results.jsonl.*.manifest.json')
        first, second = results.read_bytes().splitlines(keepends=True)
        # Simulate a stopped process with only an intact first record on disk.
        results.write_bytes(first)
        before = len([p for p, _ in requests if p == '/v1/chat/completions'])
        config.resume_manifest = manifest
        assert asyncio.run(run_experiment(config)) == 0
        after = len([p for p, _ in requests if p == '/v1/chat/completions'])
        assert after - before == json.loads(second)['counts']['requests']
    lines = results.read_bytes().splitlines(keepends=True)
    assert len(lines) == 2 and lines[0] == first
    assert json.loads(lines[0])['segment_id'] != json.loads(lines[1])['segment_id']
    report = load_report(manifest, results, corpus)
    assert report['coverage']['observed'] == 2 and len(report['segments']) == 2
    assert len(list(tmp_path.glob('results.jsonl.*.manifest.json'))) == 1


@pytest.mark.parametrize('mode', ['behavioral', 'full'])
def test_chat_captures_sdk_exposed_reasoning_only_in_full(tmp_path, mode):
    trace = tmp_path / 'chat.jsonl'
    with server(reasoning=True) as (endpoint, requests):
        config = args(endpoint, trace)
        config.capture, config.behavior_dir = mode, tmp_path / 'behavior'
        assert asyncio.run(main(config)) == 0
    record = json.loads(trace.read_text())
    ref = record['behavior_trace']
    captured = config.behavior_dir / ref['file']
    result = analyze(load_trace(captured, ref['sha256']))
    assert ref['complete'] and result['complete'] and result['hash_verified']
    assert result['observed_delegate_choices'] == {'extract': 1}
    roles = {item['role']: item for item in result['by_role']}
    assert roles['principal']['model_responses'] == 3
    assert roles['extract']['model_responses'] == 1
    assert roles['extract']['thinking_parts'] == 1
    assert roles['extract']['thinking_nonempty_parts'] == (1 if mode == 'full' else None)
    assert ('Scripted reasoning from extract' in captured.read_text()) == (mode == 'full')
    assert 'Scripted reasoning' not in trace.read_text()
    assert 'Name must be unique' not in trace.read_text()


def test_experiment_behavior_report_verifies_and_discloses_lost_or_changed_traces(tmp_path):
    corpus = tmp_path / 'corpus.json'
    corpus.write_text(json.dumps([{'id': 'synthetic', 'source': 'Name must be unique',
                                  'expected': ['Name must be unique']}]))
    results = tmp_path / 'results.jsonl'
    with server(reasoning=True) as (endpoint, requests):
        config = args(endpoint, None)
        config.groups, config.repetitions, config.order_seed = 'AF', 1, 42
        config.corpus, config.results = corpus, results
        config.evidence_kind, config.capture = 'scripted-test', 'full'
        assert asyncio.run(run_experiment(config)) == 0
    rows = {row['group']['id']: row for row in map(json.loads, results.read_text().splitlines())}
    manifest, = tmp_path.glob('results.jsonl.*.manifest.json')
    report = behavior_report(manifest, results, corpus)
    assert report['evidence_kind'] == 'scripted-test' and report['capture_mode'] == 'full'
    assert report['groups']['A']['verified_complete'] == report['groups']['F']['verified_complete'] == 1
    assert report['complete_trace_delegate_choices']['F'] == {'extract': 1}
    assert all(t['trace_status'] == 'verified_complete' for t in report['trials'])
    assert 'Scripted reasoning' not in json.dumps(report)
    directory = results.with_name(results.name + '.behavior')
    a_trace = directory / rows['A']['behavior_trace']['file']
    f_trace = directory / rows['F']['behavior_trace']['file']
    a_trace.unlink()
    f_trace.write_bytes(f_trace.read_bytes() + b' ')
    changed = behavior_report(manifest, results, corpus)
    assert changed['groups']['A']['missing_file'] == 1
    assert changed['groups']['F']['invalid_trace'] == 1
    assert not changed['complete_trace_role_totals']
    quality = load_report(manifest, results, corpus)
    assert quality['coverage']['observed'] == 2 and quality['groups']['F']['mean_f1'] == 1.0


def test_explicit_inference_profile_and_wire_capture(tmp_path):
    trace = tmp_path / 'chat.jsonl'
    with server() as (endpoint, requests):
        config = args(endpoint, trace)
        config.capture, config.capture_wire = 'full', True
        config.behavior_dir = tmp_path / 'behavior'
        config.seed, config.reasoning, config.keep_alive_seconds = 42, 'off', 1800
        config.expected_context_tokens = 8192
        config.principal_max_tokens, config.worker_max_tokens = 3072, 2048
        assert asyncio.run(main(config)) == 0
    row = json.loads(trace.read_text())
    ref = row['behavior_trace']
    loaded = load_trace(config.behavior_dir / ref['file'], ref['sha256'])
    calls = [body for path, body in requests if path == '/v1/chat/completions']
    captured = [r['data']['body'] for r in loaded.rows if r['kind'] == 'wire_request']
    assert loaded.complete and captured == calls and len(calls) == 4
    for body in calls:
        assert body['seed'] == 42 and body['reasoning_effort'] == 'none'
        assert body['keep_alive'] == '1800s' and body['temperature'] == 0
        assert body['max_tokens'] == (2048 if body['model'] == 'extract' else 3072)
        assert 'num_ctx' not in body
    assert row['context_observation']['matches_expected']['principal'] is None
    assert 'Name must be unique' not in trace.read_text()


def test_wire_capture_requires_full_mode(tmp_path):
    config = args('http://127.0.0.1:1/v1', tmp_path / 'chat.jsonl')
    config.capture, config.capture_wire = 'behavioral', True
    with pytest.raises(ValueError, match='full'):
        asyncio.run(main(config))


def test_counterfactual_single_response_with_actual_sdk_wire(tmp_path):
    from agent_harness.counterfactual import build_plan, execute, inspect_results, write_new
    trace = tmp_path / 'chat.jsonl'
    with server() as (endpoint, requests):
        config = args(endpoint, trace)
        config.capture, config.capture_wire = 'full', True
        config.behavior_dir = tmp_path / 'behavior'
        config.seed, config.reasoning = 42, 'off'
        assert asyncio.run(main(config)) == 0
        ref = json.loads(trace.read_text())['behavior_trace']
        source = config.behavior_dir / ref['file']
        captured = load_trace(source, ref['sha256'])
        event = next(r for r in captured.rows if r['kind'] == 'delegation_end' and r['data']['outcome'] == 'accepted')
        import copy
        alternative = copy.deepcopy(event['data']['result'])
        alternative['constraints'][0]['rule'] = 'deliberately different'
        plan, variants, _ = build_plan(captured, event['seq'], alternative, 'H-integration', seconds=15)
        plan_path, results_path = tmp_path / 'plan.json', tmp_path / 'counterfactual.jsonl'
        write_new(plan_path, plan)
        before = len([p for p, _ in requests if p == '/v1/chat/completions'])
        assert asyncio.run(execute(plan_path, source, results_path, endpoint, evidence_kind='scripted-test')) == 0
        calls = [b for p, b in requests if p == '/v1/chat/completions'][before:]
        assert calls == [variants[t['condition']] for t in plan['trials']]
        assert all(body['model'] == 'principal' for body in calls)
        summary = inspect_results(plan_path, results_path)
        assert summary['observed'] == summary['planned'] == 3
        assert summary['evidence_kind'] == 'scripted-test'
        bad = {'unresolved': []}
        invalid, _, _ = build_plan(captured, event['seq'], bad, 'H-invalid', seconds=15)
        invalid_path = tmp_path / 'invalid-plan.json'
        write_new(invalid_path, invalid)
        before = len([p for p, _ in requests if p == '/v1/chat/completions'])
        with pytest.raises(ValueError, match='violates response schema'):
            asyncio.run(execute(invalid_path, source, tmp_path / 'invalid-results.jsonl', endpoint))
        assert len([p for p, _ in requests if p == '/v1/chat/completions']) == before


def test_stdio_bridge_keeps_native_history_and_returns_measured_events(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    def request(id, session, messages):
        return json.dumps({'v': 1, 'op': 'turn', 'id': id, 'session_id': session,
            'messages': [{'role': role, 'content': content} for role, content in messages]}) + '\n'

    first = [('user', 'Extract: Name must be unique')]
    previous = first + [('assistant', 'Integrated')]
    with server() as (endpoint, requests):
        root = Path(__file__).resolve().parents[1]
        proc = subprocess.run([sys.executable, '-m', 'agent_harness.cli', '--stdio-jsonl',
            '--endpoint', endpoint, '--principal', 'principal', '--research', 'research',
            '--extract', 'extract', '--seconds', '15'], cwd=root,
            input=request('1', 'a', first) + request('2', 'a', previous + [('user', 'continue')])
                + request('3', 'b', previous + [('user', 'other')]),
            capture_output=True, encoding='utf-8', timeout=90, env={**os.environ, 'PYTHONPATH': str(root)})
        assert proc.returncode == 0, proc.stderr
    ready, a, b, c = map(json.loads, proc.stdout.splitlines())
    assert ready['type'] == 'ready'
    assert [row['history_mode'] for row in (a, b, c)] == ['fresh', 'native_continuation', 'visible_projection']
    assert all(row['output'] == 'Integrated' and row['error'] is None for row in (a, b, c))
    assert a['counts']['requests'] == 4 and [e['outcome'] for e in a['events']] == ['started', 'succeeded']
    assert b['counts']['requests'] == 1 and not b['events']
    assert c['counts']['requests'] == 4 and c['events']
    assert all(row['drained'] and row['behavior_trace'] is None for row in (a, b, c))
