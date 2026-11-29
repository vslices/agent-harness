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
