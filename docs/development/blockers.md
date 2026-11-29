# Agent Harness blockers

- Fork native integration cannot run in current container (GitHub DNS, missing pydantic_ai and other packages). GitHub connector writes are working. Fork PR #1 has focused CI workflow but no runs observed. Resolve via CI or network-enabled runner, not simulated evidence.
- No local Ollama or GPU evidence. Use deterministic workers for scheduler checks; real provider and resource-residency tests remain separate.
- The research repository has no LICENSE at its initial main commit. Do not assume a license grant for the new harness; select one explicitly before external reuse/distribution. Fork and compiler dependencies have their own MIT / Apache-2.0 licenses.
