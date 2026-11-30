# VSlices knowledge extraction suite

See [protocol](protocol.md). Python 3.12. Direct uses the standard library only. Run from the repository root, or invoke the script by absolute path. Start local Ollama yourself, with cloud disabled, one model loaded and one parallel request, and matching server context:

PowerShell:
~~~powershell
$env:OLLAMA_NO_CLOUD = "1"
$env:OLLAMA_MAX_LOADED_MODELS = "1"
$env:OLLAMA_NUM_PARALLEL = "1"
$env:OLLAMA_CONTEXT_LENGTH = "8192"
ollama serve
~~~

Stop any previous Ollama server first. Exact installed model tags must be present; no automatic downloads. Set a smaller context only as a separate experimental condition.

~~~powershell
$suite = "laboratory/suites/vslices-knowledge-extraction"
python "$suite/run.py" --list-domains
python "$suite/run.py" --verify
python "$suite/run.py" --domain community-campaign --plan
python "$suite/run.py" --domain community-campaign --precision Q8 --attempts 1 --segments 1 11 --run-id smoke-01
python "$suite/run.py" --domain community-campaign --run-id campaign-v1 --host-notes "CPU; one resident model; context 8192"
python "$suite/run.py" --domain community-campaign payment-request --run-id pair-v1
python "$suite/run.py" --domain all --run-id all-v1
~~~

Resume with identical original arguments plus --resume. Include the same --host-notes if supplied. Results under results/knowledge-extraction/<domain>/<run-id>/; archive each directory independently. Retains failed calls; no silent retries. Defaults: Both, five attempts, all six segment counts. The smoke is 72 calls (3 x 1 x 2 x (1+11)).

## Harness
Use a separate checkout of Agent Harness, at the pinned revision, to avoid mixing the draft PR branches. Prepare dependencies using its own documented launcher. From the laboratory checkout, call the suite with the pinned harness checkout on PYTHONPATH and the exact prepared fork environment. Example, adapt the absolute paths:

~~~powershell
$lab = (Get-Location).Path
$harness = "C:\work\agent-harness-runtime"
git -C $harness checkout 5fa39d8026fea8da86b32ad33ac5412773a233e4
Push-Location $harness
pwsh -File scripts/harness.ps1 -Action Prepare
Pop-Location
$env:PYTHONPATH = $harness
$env:PYTHONNOUSERSITE = "1"
uv run --project "$harness/vendor/tsdantic-ai" --python 3.12 --frozen --package pydantic-ai-slim --no-default-groups --extra jsonschema --extra openai python "$lab/$suite/run.py" --executor harness --groups AF --domain community-campaign --precision Q8 --model-sizes 2b --attempts 1 --segments 1 --run-id harness-smoke
~~~

Use --model-sizes 2b to isolate a principal for a pilot; default all three. Non-A groups require advertised tool support for selected principals. Use the actual prepared environment/path and check the harness launcher documentation if uv setup differs. The v2 adapter is a separate experimental revision; run a tiny real pilot after the standalone v1 campaign finishes. CI uses only scripted loopback HTTP and cannot establish actual local model behavior. The harness pin requires exact clean tracked checkout, and exact TSdantic AI revision. Harness A-F are existing groups, not a claim of successful real-model tool calling.

## Review
~~~powershell
python "$suite/evaluate.py" prepare --domain community-campaign --runs results/knowledge-extraction/community-campaign/campaign-v1 results/knowledge-extraction/community-campaign/harness-smoke --review campaign-review.json
# Fill verdict/reference_ids/notes, blind to execution mechanism.
python "$suite/evaluate.py" score --domain community-campaign --runs results/knowledge-extraction/community-campaign/campaign-v1 results/knowledge-extraction/community-campaign/harness-smoke --review campaign-review.json --output campaign-scores.json
~~~

Compare matched dimensions only; smoke and full runs are not directly equivalent. The report from run.py is structural/evidence coverage, not semantic truth. Manual adjudication is intentional.

## PowerShell direct convenience launcher

From the repository root:

~~~powershell
.\laboratory.ps1 -ListDomains
.\laboratory.ps1 -Verify
.\laboratory.ps1 -Domain community-campaign -Plan
.\laboratory.ps1 -Domain community-campaign -Precision Q8 -Attempts 1 -Segments 1,11 -RunId smoke-01
.\laboratory.ps1 -Domain community-campaign -RunId campaign-v1
.\laboratory.ps1 -Domain all -RunId all-v1
# Resume with identical arguments plus -Resume.
Compress-Archive -Path 'results/knowledge-extraction/community-campaign/campaign-v1' -DestinationPath 'campaign-v1.zip'
~~~
The convenience launcher is direct-only; use the Python/uv command above for the pinned harness. Compress only after the domain is complete or stopped and its lock released. Keep original JSONL and manifest together.

## Isolated Harness v2 integration (R15)

This branch is separate from research/semantic-capability-lab. **Do not pull or switch it into a running v1 standalone checkout.** Finish/resume/archive v1 using the exact original revision. V2 uses vslices-extraction-harness-v2 manifests for new Harness runs; no migration or rewriting of earlier records. Use a separate checkout and new run ID/results directory.

The pinned Harness now requests seed 41+attempt, temperature 0, reasoning off by default and keep_alive 1800s through Ollama's OpenAI-compatible path. --context is the server-configured expectation; each result includes an observed resident context snapshot (unknown if unavailable), not proof of effective per-request context. The legacy direct applied_seed field denotes a value sent, not a provider attestation. Harness requested_seed is explicit and applied_seed remains null. Principal output is text by default; --principal-output native|prompted|tool consumes the same external suite JSON schema with --principal-output-retries 0 by default. Output modes and retry settings are different conditions. Direct native vs Harness native still changes SDK/API, system instructions, orchestration and schema projection; no causal equivalence is assumed.

Example after v1 completes, from this v2 laboratory checkout with the prepared pinned Harness on PYTHONPATH:

~~~powershell
uv run --project "$harness/vendor/tsdantic-ai" --python 3.12 --frozen --package pydantic-ai-slim --no-default-groups --extra jsonschema --extra openai python "$lab/$suite/run.py" --executor harness --groups AF --domain community-campaign --precision Q8 --model-sizes 2b --attempts 1 --segments 1 --principal-output native --capture full --capture-wire --run-id harness-v2-smoke --host-notes "server context 8192; CPU; one loaded model"
uv run --no-project --python 3.12 python "$lab/$suite/analyze_behavior.py" --run results/knowledge-extraction/community-campaign/harness-v2-smoke --output results/behavior-v2-smoke.json
~~~

Operational capture remains default; detailed traces are local sidecars under the run's behavior/ directory. Explicit full + capture-wire records local request JSON without headers. Use text principal output if you intend to use the current R16 counterfactual executor (it deliberately accepts only text-principal boundaries). The report verifies manifest/record hashes and sidecar identity/footer/hash, separates incomplete/missing/invalid captures and aggregates only verified complete traces. Replay individual traces with pinned Harness. Do not publish private trace content. All current v1 experiments and the original corpus/plan cardinality remain unchanged. No real inference claim.
