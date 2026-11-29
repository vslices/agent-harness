# Project execution state

Date: 2026-11-29. Normative source: autonomous-execution.md on main (unchanged). Branch feat/contract-driven-harness, [draft PR #1](https://github.com/vslices/agent-harness/pull/1). Latest implementation commit [f01e441](https://github.com/vslices/agent-harness/commit/f01e441405218061edac9ea92dd19717a01140bb); CI/documentation added immediately after that commit.

TSdantic AI: [draft PR #1](https://github.com/vslices/tsdantic-ai/pull/1), feat/tsdantic-external-contracts, pinned implementation [9c31a21](https://github.com/vslices/tsdantic-ai/commit/9c31a2167174e51222d07dab10c195ad7c49040f).
- R00 complete; R01 implemented, native verification pending.
- R02 lowering 7302604: 22 Node + 17 JSON Schema tests passed locally; fixture byte-identical, generated schema validation and blob hashes verified.
- R03 31d1a05: contract_tool validates both boundaries; native tests authored; integration collection failed (ModuleNotFoundError: pydantic_ai).
- Focused fork workflow 9c31a21; Actions run list and commit statuses empty on inspection. No CI success claimed.

Agent Harness implementation:
- 9b3cc02: independent scheduler; first failure corrected (deadline vs concurrency precedence).
- eace4af: native principal and workers, generated TS request/response contracts, shutdown/drain, fail-closed Ollama preflight, conversational CLI and sanitized traces, pinned fork.
- f01e441: A–F configurations, literal retrieval tool, shared-budget self-review, synthetic four-case corpus, deterministic scoring, local experiment runner with randomized trial ordering, model digests, exact source revision checks, token/time/memory/error traces.
- Local Python 3.13.5 / pytest 9.0.2: python -m pytest -q tests/test_runtime.py tests/test_local_config.py tests/test_lab.py -> 50 passed (19 scheduler, 19 preflight, 12 lab); compileall passed; both CLI help commands ran. Native test file authored, not collected due to missing pydantic_ai. Four generated schemas verified against draft 2020-12 metaschema and published bytes match local hashes. No actual Ollama/GPU/benchmark runs.
- Cross-repository CI defined in .github/workflows/verify.yml. It must run before claiming native verification.

Active objective: verification and closure of R01–R06 gates. Next concrete action: inspect both PR heads, Actions runs/checks; if CI executes, fix failures (native contract/provider API compatibility first), rerun and record. If no run appears, use a network-enabled local checkout or ask owner to check Actions permissions/enablement; do not assert disabled solely from empty lists. Then execute CLI and a minimal A/F trial using exact installed local tags and cloud-disabled Ollama; expand to A–F with repetitions. Keep failures. No paid/cloud resources required. See local-run.md and experiments/README.md.

Outstanding decisions: license for Agent Harness (owner); expand corpus/hardware protocol before generalizing; no real cost/energy data yet. Do not merge either draft before native verification. No purchase or sensitive setting changes authorized/attempted.
