# A–F evaluation protocol

Use the same principal, task prompt, output contract, total request/token budget, maximum time and worker output mode for all groups. The group is assigned by the experiment design; the principal autonomously chooses whether and where to delegate within that group.

| Group | Deterministic retrieval | Self-review | Delegation |
| --- | --- | --- | --- |
| A | No | No | None |
| B | Yes | No | None |
| C | Yes | Yes | None |
| D | Yes | No | Research and extract both use principal weights |
| E | Yes | No | Research uses 4B candidate |
| F | Yes | No | Research 4B + extract 0.8B candidate |

The deterministic retrieval tool returns literal matching lines from text supplied by the principal. It cannot access labels or external data. C's additional review consumes the same total budget. Every trial has fresh conversation history, and order is shuffled reproducibly. The server may retain loaded weights between trials; record cache/residency conditions and repeat orders. The selected small corpus is only a smoke benchmark. Deterministic rubric/baseline tests passed; no real model results exist yet.

## Corpus and rubric

corpus.json has four synthetic document tasks with manually specified verbatim mandatory requirements. It contains recommendations, distractors and an embedded instruction to ignore the task. The answer is a single JSON object with an evidence list. No reference labels are sent to models. Exact set match is strict; duplicated or extraneous lines count as false positives. Report valid-output rate, exact-match rate, TP/FP/FN and F1; malformed/missing outputs score zero and remain in the record. The fixture is not a representative population or a blind held-out evaluation. Expand with independently reviewed public/synthetic examples, separate development and holdout tasks, and human semantic review before cognitive claims.

## Run

After completing the setup in docs/development/local-run.md, use exact installed tags:

```bash
mkdir -p results
PYTHONPATH="$PWD" uv run --project ../tsdantic-ai --python 3.12 --frozen \
  --package pydantic-ai-slim --no-default-groups --extra jsonschema --extra openai \
  python -m agent_harness.experiment --groups AF --repetitions 1 \
  --principal qwen3.5:9b --research qwen3.5:4b --extract qwen3.5:0.8b \
  --seconds 180 --tokens 16000 --requests 16 --delegations 4 \
  --results results/smoke.jsonl
```

Then use --groups ABCDEF and multiple repetitions/order seeds. The runner checks clean tracked revisions of both repositories and exact model metadata. The JSONL file is append-only by run_id; it retains individual errors/outputs rather than discarding failures. Interrupted runs may be incomplete; compare only with disclosed coverage and include failure rates. Do not commit private corpus data or outputs. Record machine/hardware, OS, server flags, background load, cache policy and context sizes separately.

Metrics: per-trial quality, wall time, aggregate and per-role token/request counts, delegation events (including validation/authorization failures), and /api/ps sampled max loaded-model bytes and sampled VRAM bytes. Samples are not exact peaks, RAM RSS, or memory bandwidth. They may include previously loaded models. Unavailable metrics are null, including monetary cost and energy. Measure actual energy externally and calculate cost from documented local tariffs if needed. Compare paired tasks with uncertainty, rather than drawing conclusions from one trial or treating deterministic simulations as cognitive data.

## Expanded cognitive corpus (R08)

The existing four-case corpus is still the smallest smoke test. The versioned synthetic-v1 generator provides 36 development and 36 evaluation cases (4 families × 3 nominal difficulty levels × 3 variants), including cases where the correct answer is empty. The two public splits are disjoint but NOT blind/held out from the code author. Generate a new file, do not overwrite a prior one:

```bash
mkdir -p results
python -m agent_harness.benchmark --split development --output results/corpus-development.json
python -m agent_harness.benchmark --split evaluation --output results/corpus-evaluation.json
```

PowerShell: `pwsh -File scripts/harness.ps1 -Action Corpus -Split development` (and evaluation). The generator needs no model SDK. The task families are explicit requirements (verbatim evidence), conflicting claim pairs (same subject/attribute, distinct value), finite feasibility (inclusive numeric/conditional constraints), and ordered event-state reconstruction (SET/ADD/REMOVE). Derived answers are computed by deterministic rules and independently checked from emitted input. Exact list/set scoring ignores ordering, penalizes duplicates and extras, and treats a valid empty answer on a zero-label case as perfect; invalid JSON always scores zero. No inference results or claims of general intelligence yet. Difficulty is a structural proxy; do not tune on the evaluation split and then report it as independent. Human review and additional independent data are needed for stronger claims.

## Coverage-aware runs and reporting (R12)

New runs write a unique `<results>.jsonl.<run_id>.manifest.json` (or corresponding name for a different results path) before the first trial; the printed path identifies the immutable plan. Each trial record links to its SHA-256. Select a small subset with repeatable `--case`, `--family`, and `--difficulty` flags; selection is an intersection and the manifest enumerates the actual planned cases. For example, on PowerShell:

```powershell
pwsh -File scripts/harness.ps1 -Action Corpus -Split development
pwsh -File scripts/harness.ps1 -Action Experiment -Groups AF -Corpus results/corpus-development.json -Family state -Difficulty easy -Results results/state-smoke.jsonl
# Use the actual manifest path printed by Experiment:
pwsh -File scripts/harness.ps1 -Action Report -Corpus results/corpus-development.json -Results results/state-smoke.jsonl -Manifest '<actual-manifest-path>' -ReportJson results/state-report.json -ReportMarkdown results/state-report.md
```

The report verifies exact corpus and run configuration, rejects duplicate/mixed/tampered records, and recomputes the rubric from outputs. It distinguishes observed errors (score zero) from missing trials (not imputed); interrupted runs disclose coverage and any incomplete final line. Reported rates describe observed trials. Pair comparisons match case and repetition, average repeated deltas within case, and resample cases for an exploratory interval only with at least five matched cases. No causal conclusion follows from an A–F contrast: group changes can jointly alter weights, available capabilities and additional inference. Report separately by family/difficulty/split; preserve negative outputs. Token means exclude unmeasured usage, memory samples are approximate and costs/energy remain unmeasured unless measured. Scripted tests are labeled scripted-test; local-provider-unattested identifies the configured local transport and does not prove actual model execution. Existing pre-manifest JSONL records are not accepted as new-format evidence.

### Resume interrupted experiments

Use the original command and arguments, plus `--resume-manifest <printed-path>` (PowerShell: `-Manifest <printed-path>` with the original `-Results`). The launcher rejects changed revision, models, corpus, host metadata, policy, group/selection/order, truncated records, unordered/missing prefix or previously undrained worker. It skips all recorded trials including failures, and writes distinct execution segment IDs. No automatic retries or deletion of evidence. After Ctrl+C, confirm the local server is no longer generating before resuming: client cancellation is not a physical inference guarantee. A stale `.lock` after a hard kill must be inspected and removed manually only after verifying no writer is alive. A truncated JSONL tail must be preserved; use a separately verified clean copy of the evidence, not automatic truncation. A resumed segment may have different cache/background state despite matching metadata. The report exposes segment count and boundaries.
