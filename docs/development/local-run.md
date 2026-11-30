# Local experimental execution

This is an experimental Python MVP, not a production daemon. Native FunctionModel integration has passed in CI (run 46324949145); the development container still lacks dependencies. No actual model inference has been verified. Use an isolated environment with Python 3.12, Git, uv, Node 22 (for regenerating contracts), and a recent Ollama server. Do not point this program to a cloud service.

## Obtain the exact fork

Run from the Agent Harness repository root, on the implementation branch or its reviewed successor.

```bash
git clone https://github.com/vslices/tsdantic-ai.git ../tsdantic-ai
git -C ../tsdantic-ai checkout "$(cat tsdantic-revision.txt)"
git -C ../tsdantic-ai rev-parse HEAD
```

The fork must be a clean checkout of the pin; avoid using an unrelated installed package. The commands below rely on editable workspace installation through uv.

## Verify without models

```bash
python -m pip install pytest==9.0.2 httpx==0.28.1
python -m pytest -q tests/test_runtime.py tests/test_local_config.py tests/test_lab.py

PYTHONPATH="$PWD" uv run --project ../tsdantic-ai --python 3.12 --frozen \
  --package pydantic-ai-slim --no-default-groups --extra jsonschema --extra openai \
  --with pytest==9.0.2 python -m pytest --noconftest -c /dev/null -q tests/test_agents.py
```

See .github/workflows/verify.yml for cross-repository tests and contract regeneration. On Windows PowerShell use $env:PYTHONPATH = (Get-Location).Path and adjust paths/line continuations. The focused workflows passed at the tested implementation revision; check follow-up changes independently.

## Run the CLI

Configure your own Ollama server with cloud disabled (for example, set OLLAMA_NO_CLOUD=1 when starting the server). The current server must affirm cloud.disabled via /api/status. The application does not alter server settings, automatically pull models, or start an external service. Only exact installed, nonremote tags are accepted; check them with ollama list. Default tags below are candidates, not a guarantee of availability or compatibility.

```bash
mkdir -p results
PYTHONPATH="$PWD" uv run --project ../tsdantic-ai --python 3.12 --frozen \
  --package pydantic-ai-slim --no-default-groups --extra jsonschema --extra openai \
  python -m agent_harness.cli --principal qwen3.5:9b --research qwen3.5:4b \
  --extract qwen3.5:0.8b --seconds 180 --requests 16 --tokens 16000 \
  --delegations 4 --trace results/chat.jsonl
```

Use --prompt for a single turn, or /exit for interactive exit. If native structured output fails on a local model, try --worker-output prompted or tool explicitly, recording the chosen mode; do not silently change it mid-experiment. The principal must support tool calling. Only synthetic/public task data may be used in repository artifacts.

## Security and limitations

No cloud fallback. Endpoint must be an explicit HTTP loopback IP/port, no environment proxies or redirects. Trust local server/host; API preflight is not cryptographic attestation. The application does not execute arbitrary model-provided code, access external search, or expose shell tools. Contract validation is necessary but does not prove semantic truth. Subordinate evidence remains untrusted. Run-scoped budgets include denied attempts and native usage limits; SDK token counts arrive after responses, so these are not hard generation caps. No guarantee that all models fit in VRAM; sequential inference limits application concurrency, not physical residency. Cancellation of a client task does not prove the server stopped inference. A stuck worker blocks further application runs. CLI traces intentionally omit prompts/answers/history and raw exceptions.

## Windows / PowerShell 7

From the Agent Harness repository on the implementation branch (or reviewed successor), with Git and uv already installed:

```powershell
pwsh -File scripts/harness.ps1 -Action Prepare
pwsh -File scripts/harness.ps1 -Action Verify
pwsh -File scripts/harness.ps1 -Action Doctor -Principal 'qwen3.5:9b' -Research 'qwen3.5:4b' -Extract 'qwen3.5:0.8b'
pwsh -File scripts/harness.ps1 -Action Chat -Prompt 'Extract constraints from: Name must be unique.' -Trace results/chat.jsonl
pwsh -File scripts/harness.ps1 -Action Experiment -Groups AF -Repetitions 1
```

Prepare clones the exact fork into ignored vendor/tsdantic-ai if absent and installs the locked dependencies. For existing checkouts it rejects a mismatched pin or dirty files, never resets them. Verify exercises software tests without an actual model; Doctor performs metadata-only loopback checks, does not change server settings, pull models or generate tokens. Start your own Ollama with cloud disabled before Doctor. Supply exact installed tags, including quantization suffixes if present; defaults are examples. The Doctor's ready status is not an inference result. The launcher restores its process environment and working directory; it may create the requested output directory and a pinned virtual environment. No automatic installation of Git, uv, Ollama or weights.

### Generate, select and report experiments on Windows

```powershell
pwsh -File scripts/harness.ps1 -Action Corpus -Split development
pwsh -File scripts/harness.ps1 -Action Experiment -Groups AF -Corpus results/corpus-development.json -Family state -Difficulty easy -Results results/state-smoke.jsonl
pwsh -File scripts/harness.ps1 -Action Report -Corpus results/corpus-development.json -Results results/state-smoke.jsonl -Manifest '<path printed by Experiment>' -ReportJson results/state-report.json -ReportMarkdown results/state-report.md
```

Corpus and Report do not require the fork or an inference server, only uv/Python. Both refuse to overwrite output files. To resume the same experiment, repeat the original Experiment arguments with the exact -Manifest path and -Results. The runner verifies the original revisions, corpus hash, model metadata, policy, trial order, host facts and intact ordered records; it skips already recorded failures as well as successes. See the recovery cautions in experiments/README.md. For initial hardware exploration use a small case subset and exact installed tags, not necessarily the target 9B/4B/0.8B combination.
