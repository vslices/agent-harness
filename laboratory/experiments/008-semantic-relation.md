# 008 — Semantic relation

16 synthetic pairs, 3 sampling seeds (42,43,44), temperature 0.2, three models, two precision variants; 288 calls. Schema order fixed. This is a separate test of sampling robustness and precision, not a replication of 004's enum permutations. Use one resident model and sequential requests. Run from repository root: `./laboratory/runners/008-semantic-relation.ps1 -Precision Both`.

For constraints A and B, classify the sets of states satisfying them: equal, proper subset (B stronger), proper superset (B weaker), disjoint (contradiction), overlapping with neither inclusion (incomparable). Uncertain is available but no gold case currently requires it. Assume possible states unconstrained beyond the statements, empty collections allowed, distinct roles/states possible. Explanations are preserved for manual review; automatic score evaluates the relation only, not correctness of the explanation. Gold labels must be reviewed before execution; ambiguous items should be flagged, not silently relabeled after results.

Measure per-case paired agreement, accuracy per relation, stability across seeds, contract compliance, time, output tokens, and rationale errors. Compare with 004 cautiously because the operation and sampling differ. No gold label is sent to the model. Save metadata and incremental JSONL; raw trace import must be reviewed for sensitive content. Do not modify the corpus after examining the results; use a new version instead.

Status: runner authored, not yet executed against Ollama.
