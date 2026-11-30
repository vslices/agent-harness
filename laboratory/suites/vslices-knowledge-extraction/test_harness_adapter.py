"""Actual pinned SDK/Harness over a scripted loopback provider; no LLM inference."""
from __future__ import annotations

import argparse
import json
import tempfile
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import run
from analyze_behavior import analyze_run


@contextmanager
def server(*, tools=True):
    calls = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass
        def reply(self, value, status=200):
            data = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if self.path == "/api/status":
                self.reply({"cloud": {"disabled": True}})
            elif self.path == "/api/tags":
                self.reply({"models": [{"name": name, "digest": name+"-digest", "size": 100,
                            "details": {"quantization_level": "Q8_0"}} for name in ("principal", "research", "extract")]})
            elif self.path == "/api/version":
                self.reply({"version": "scripted"})
            elif self.path == "/api/ps":
                self.reply({"models": [{"name": "principal", "context_length": 8192}]})
            else:
                self.reply({"error": "unknown GET"}, 404)
        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/show":
                self.reply({"capabilities": ["completion", "tools"] if tools else ["completion"]})
                return
            if self.path != "/v1/chat/completions":
                self.reply({"error": "unknown POST"}, 404)
                return
            calls.append(data)
            model = data["model"]
            offered_tools = {t["function"]["name"] for t in data.get("tools") or []}
            completed = [m for m in data["messages"] if m["role"] == "tool"]
            finish = "stop"
            if model == "extract":
                message = {"role": "assistant", "content": json.dumps({
                    "constraints": [{"evidence": "Name must be unique", "rule": "unique", "kind": "required"}],
                    "unresolved": []})}
            elif model == "principal" and "delegate" in offered_tools and not completed:
                finish = "tool_calls"
                message = {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function",
                    "function": {"name": "delegate", "arguments": json.dumps({"capability": "extract",
                        "payload": {"source": "Name must be unique"}})}}]}
            elif model == "principal":
                message = {"role": "assistant", "content": json.dumps({"contributions": [
                    {"kind": "constraint", "claim": "Name is unique", "evidence": "Name must be unique"}]})}
            else:
                self.reply({"error": "unknown model"}, 400)
                return
            self.reply({"id": "synthetic", "object": "chat.completion", "created": 1, "model": model,
                        "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_port}", calls
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)


class HarnessAdapterTests(unittest.TestCase):
    def test_actual_sdk_profile_contract_trace_and_verified_join(self):
        with tempfile.TemporaryDirectory() as tmp, server() as (origin, calls):
            root = Path(tmp)
            args = argparse.Namespace(precision="Q8", executor="harness", groups="AF", attempts=1,
                segments=[1], model_sizes=["2b"], results=root, run_id="scripted-test", resume=False,
                host_notes="scripted loopback; no model", seconds=15, requests=16, tokens=24000, delegations=4,
                context=8192, output_tokens=3072, worker_tokens=2048, worker_output="native",
                direct_output="native", principal_output="native", principal_output_retries=0,
                harness_reasoning="off", capture="full", capture_wire=True, evidence_kind="scripted-test")
            models = {"Q8": ("principal", "research", "extract")}
            with patch.object(run, "MODELS", models), patch.object(run, "ORIGIN", origin):
                metadata = run.preflight(models["Q8"], require_tools=("principal",))
                run.run_domain(args, "community-campaign", metadata, "scripted", "synthetic", run.HARNESS_PIN)
            directory = root / "community-campaign" / "scripted-test"
            manifest = run.read(directory / "manifest.json")
            rows = run.read_records(directory / "results.jsonl", manifest["trials"], run.digest(manifest))
            self.assertEqual(manifest["format"], "vslices-extraction-harness-v2")
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(row["valid_contract"] and not row["error"] for row in rows))
            self.assertTrue(all(row["requested_seed"] == 42 and row["applied_seed"] is None for row in rows))
            self.assertTrue(all(row["context_observation"]["matches_expected"]["principal"] for row in rows))
            self.assertTrue(all(body["seed"] == 42 and body["reasoning_effort"] == "none"
                                and body["keep_alive"] == "1800s" for body in calls))
            self.assertTrue(all(body["response_format"]["type"] == "json_schema"
                                for body in calls if body["model"] == "principal"))
            report = analyze_run(directory)
            self.assertEqual(report["evidence_kind"], "scripted-test")
            self.assertEqual(sum(x["verified_complete"] for x in report["coverage"]), 4)
            self.assertEqual(report["complete_trace_delegate_choices"][1]["choices"], {"extract": 2})
            first = directory / "behavior" / rows[0]["behavior_trace"]["file"]
            first.write_bytes(first.read_bytes() + b" ")
            changed = analyze_run(directory)
            self.assertEqual(sum(x["invalid_trace"] for x in changed["coverage"]), 1)


    def test_a_native_does_not_require_tools_but_tool_output_does(self):
        import asyncio
        from harness_adapter import execute_segment
        with tempfile.TemporaryDirectory() as tmp, server(tools=False) as (origin, calls):
            args = argparse.Namespace(harness_reasoning="off", context=8192, capture="operational",
                capture_wire=False, principal_output="native", principal_output_retries=0, worker_output="native",
                seconds=15, output_tokens=3072, worker_tokens=2048, requests=16, tokens=24000, delegations=4,
                run_id="scripted-test", evidence_kind="scripted-test")
            row = {"id": "test", "domain": "community-campaign", "model": "principal", "group": "A", "requested_seed": 42}
            models = ("principal", "research", "extract")
            with patch.object(run, "ORIGIN", origin):
                metadata = run.preflight(("principal",))
            kwargs = dict(task=run.TASK, schema=run.SCHEMA, models=models, origin=origin, directory=Path(tmp),
                          manifest_hash="test", segment_id="segment", model_metadata=metadata, version="scripted")
            result = asyncio.run(execute_segment(args, row, "Name must be unique", **kwargs))
            self.assertIsNone(result["error"])
            self.assertTrue(run.parse_output(result["raw"], "Name must be unique")[0])
            self.assertIsNone(result["behavior_trace"])
            self.assertEqual(len(calls), 1)
            args.principal_output = "tool"
            with self.assertRaisesRegex(ValueError, "tool calling"):
                asyncio.run(execute_segment(args, row, "Name must be unique", **kwargs))
            self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
