# Pre-execution research extensions

Do not change the revision of a running v1 standalone benchmark. Finish/archive the existing data at its exact checkout. The new Harness profile and semantic-lab integration are separate conditions. No actual inference is performed by CI.

## R15: requested settings

PowerShell Chat/Experiment accepts -Seed, -Temperature, -Reasoning default/off/on, -KeepAliveSeconds, -ExpectedContextTokens, -PrincipalMaxTokens and -WorkerMaxTokens. Seed and reasoning effort are sent on the OpenAI-compatible wire; context length is configured on the local server/model and only observed via /api/ps when reported. Unknown or mismatched resident context is not proof of per-request context. Do not conflate requested/observed/effective settings. Use the same explicitly configured host and compare identical protocols. Harness API additionally accepts a principal external contract and explicit text/native/prompted/tool output mode and output retry count; structured output and retries are separate experimental conditions.

## R16: one-response intervention

Use a private directory and synthetic task. The explicit -CaptureWire flag requires -Capture full; full captures native normalized messages, plus the local request JSON only when CaptureWire is enabled. Headers/credentials are not captured. Never publish sensitive traces. Use text principal output for this first counterfactual realization. Example:

~~~powershell
pwsh -File scripts/harness.ps1 -Action Chat -Principal 'qwen3.5:2b-q8_0' -Research 'qwen3.5:0.8b-q8_0' -Extract 'qwen3:0.6b-q8_0' -Seed 42 -Reasoning off -KeepAliveSeconds 1800 -ExpectedContextTokens 8192 -Capture full -CaptureWire -Trace results/chat.jsonl -Prompt 'Extract explicit requirements from: A campaign must have a unique name.'
pwsh -File scripts/harness.ps1 -Action Replay -BehaviorTrace '<trace-path>'
~~~

Choose an accepted delegation_end sequence; inspect its result with -Sequence. Copy the accepted contribution to a local alternative.json and change the content deliberately while respecting the worker response schema. Do not include gold labels in the model input. Use the SHA-256 from the operational trace (not an unverified trace). Freeze the hypothesis, alternatives, repetition count, seed and stopping rule before running.

~~~powershell
pwsh -File scripts/harness.ps1 -Action CounterfactualPlan -BehaviorTrace '<trace-path>' -TraceHash '<recorded-sha256>' -Sequence 12 -Alternative results/alternative.json -Hypothesis H1 -Repetitions 3 -Manifest results/cf-plan.json
pwsh -File scripts/harness.ps1 -Action CounterfactualRun -BehaviorTrace '<trace-path>' -Manifest results/cf-plan.json -Results results/cf-results.jsonl
pwsh -File scripts/harness.ps1 -Action CounterfactualInspect -Manifest results/cf-plan.json -Results results/cf-results.jsonl
~~~

Sequence 12 is an example, not guaranteed. The plan verifies exact source and binds the next recorded local request. The run repeats original, withheld (explicit marker) and alternative in randomized order, changing only one tool-return content field. It checks source model digest/version and validates alternate structure; it does not run requested tools, restore hidden state, or continue the entire agent loop. A model may propose another tool call instead of a final answer; retain that outcome. On a provider error it stops; verify the server is idle before new runs. No resume or overwrite for counterfactual v1. Keep cache and hardware differences in mind; raw result is local. Do not run concurrently with the active standalone benchmark.

## R19: provenance dossier

Create a local spec.json with this shape (paths relative to the selected artifact root):

~~~json
{
  "hypothesis_id": "H1",
  "statement": "The selected contribution improves the next response on this task.",
  "protocol": "protocol.md",
  "evidence": [
    {
      "path": "cf-results.jsonl",
      "kind": "results",
      "relation": "inconclusive",
      "locator": "trial_index=0",
      "notes": "Pilot; not yet independently adjudicated."
    }
  ]
}
~~~

Run (stdlib, no model or fork needed):

~~~powershell
uv run --no-project --python 3.12 python -m agent_harness.provenance create --root results --spec results/spec.json --output results/dossier.json
uv run --no-project --python 3.12 python -m agent_harness.provenance verify --root results --dossier results/dossier.json
~~~

Use new dossier files for evidence updates. The register verifies artifact identity, not the hypothesis or whether the evidence is comprehensive. Keep adverse and inconclusive evidence. R17/R18 empirical interpretation remains separate.

## Isolated semantic-lab v2

Use [draft PR #3](https://github.com/vslices/agent-harness/pull/3) only in a separate checkout after the running standalone v1 campaign is finished. Exact tested adapter f26da3230586f4f19bb1aaaef33f01d046cccf08 pins core 5fa39d8026fea8da86b32ad33ac5412773a233e4. CI 46336604319 passed on Linux/Windows. Start with a four-call A/F pilot and fresh run ID; consult the v2 suite README. Keep text/native/prompted/tool modes and retry counts as distinct conditions; R16 requires the linked full+wire trace and text-only principal request. Preserve original v1 results untouched. Scripted CI is not real inference.
