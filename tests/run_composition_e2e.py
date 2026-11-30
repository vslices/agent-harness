"""Run composition-level E2E through actual Aspire and pinned modules.

Only the Ollama-compatible provider is scripted. No real models or external
provider calls, no GUI settings or user session files.
"""
from __future__ import annotations
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from http.server import ThreadingHTTPServer
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("scripted_ollama", ROOT / "ui/ProviderSmoke/verify_real_bridge.py")
fixture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)


class Provider(fixture.Handler):
    cloud_disabled = True

    def do_GET(self):
        if self.path == "/api/status":
            self.reply({"cloud": {"disabled": self.cloud_disabled}})
        else:
            super().do_GET()


def run(cloud_disabled):
    Provider.cloud_disabled = cloud_disabled
    fixture.calls.clear()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        env = dict(os.environ, AH_COMPOSITION_ROOT=str(ROOT), AH_MODE="e2e",
                   AH_PRINCIPAL="principal", AH_RESEARCH="research", AH_EXTRACT="extract",
                   AH_ENDPOINT=f"http://127.0.0.1:{server.server_port}/v1",
                   AH_SECONDS="15", AH_REQUESTS="16", AH_TOKENS="16000", AH_DELEGATIONS="4",
                   AH_CAPTURE="operational")
        result = subprocess.run(["dotnet", "run", "--no-build", "--no-restore", "-c", "Release",
                                 "--project", str(ROOT / "AppHost/AppHost.csproj")],
                                cwd=ROOT, env=env, capture_output=True, encoding="utf-8",
                                errors="replace", timeout=360)
        print(result.stdout)
        print(result.stderr)
        if cloud_disabled:
            assert result.returncode == 0, result.returncode
            assert "COMPOSITION_E2E_PASSED" in result.stdout
            # Native smoke: 4 calls; actual UI: 4 calls then 3 after reopen.
            assert fixture.calls == ["principal", "extract", "principal", "principal"] * 2 + [
                "principal", "extract", "principal"], fixture.calls
        else:
            assert result.returncode == 2, result.returncode
            assert "COMPOSITION_PREFLIGHT_FAILED" in result.stderr
            assert not fixture.calls, fixture.calls
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


if __name__ == "__main__":
    # Aspire emits Unicode even when Windows redirects stdout to a legacy code page.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    run(True)
    run(False)
    print("Composition E2E: native client, headless UI, persistence, restart projection, fail-closed preflight passed.")
