# Agent Harness blockers

- Fork native integration cannot run in current container (GitHub DNS, missing pydantic_ai and other packages). GitHub connector writes are working. Fork focused CI now passes at pinned 9c31a21 (run 46323964805); harness cross-repository CI also passes (run 46324949145). Local dependency/DNS restriction remains, but focused integration is verified in CI.
- No local Ollama or GPU evidence. Use deterministic workers for scheduler checks; real provider and resource-residency tests remain separate.
- The research repository has no LICENSE at its initial main commit. Do not assume a license grant for the new harness; select one explicitly before external reuse/distribution. Fork and compiler dependencies have their own MIT / Apache-2.0 licenses.

- 2026-11-29: Native Harness tests authored but not collected locally because the pinned fork's dependencies cannot be installed. Dedicated Harness CI checked out the exact fork revision and passed 46 Python integration tests and 50 independent control-plane tests. Additional HTTP CLI and experiment tests added after that run require CI. No settings changed.
- Current Ollama cloud-status check uses an experimental API. Servers lacking it fail closed. Real tool calling, native structured output, model switching, cancellation at inference-server boundary, and memory behavior need an actual local run.
- Experiment hardware, cache state, quantization and model behavior can differ. The runner records model tags/digests, Ollama version, source revisions, budgets, corpus hash, trial order and available memory samples. A deterministic trial-order seed is not a guarantee of deterministic model output. Energy and monetary cost are explicitly unmeasured.
