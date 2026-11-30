# Controlled ablations — candidate protocol for R09 and R10

Status: design proposal, not executed. Extends the A–F pilot and synthetic-v1 benchmark without claiming causal or cognitive results.

## Research questions and falsifiable comparisons

H1: Does delegation improve solution quality at comparable allowed budgets? Primary outcome: paired case-level F1 difference, with exact match, malformed/failed-output rate, wall time and realized tokens per role as secondary outcomes. A positive raw F1 delta alone is not enough: report the cost/latency tradeoff, missing coverage and cases where delegation hurts. If the advantage vanishes at matched resource limits or quality is worse, retain that result.

H2: Is benefit attributable to specialization/model heterogeneity rather than more inference? Existing A–F groups provide a pilot, not isolated causal effects:

| Contrast | Intervention and limitation |
| --- | --- |
| B − A | Deterministic literal retrieval tools; tool exposure changes the prompt |
| C − B | Additional review pass; additional realized inference even under shared limits |
| D − B | Homogeneous delegation plus discovery/selection and separate context |
| F − D | Same declared subordinate capabilities, different worker weights/sizes; changes two factors at once |
| F − E | Adds extract capability and a model; cannot isolate capability vs model |

For a controlled 2×2 follow-up, keep principal, tools, capability IDs, prompts, schemas and policy fixed. Let research use principal weights or 4B; extract use principal weights or 0.8B. D and F are opposite corners; candidate G = 4B research + principal extract, H = principal research + 0.8B extract. Compare G−D and F−H for research-size effect at each extract level, H−D and F−G for extract-size effect at each research level. Check interaction rather than pooling blindly. These groups are a proposal, not implemented by the current A–F runner.

H3: Can externally enforced contracts improve effective small-model performance? Hold model, quantization, source, semantic task, maximum budget and sampling settings constant. Use no delegation initially to isolate output boundary.

| Condition | Output protocol |
| --- | --- |
| L0 | Plain one-answer-per-line format; deterministic line parser |
| L1 | JSON object requested in prompt; no provider schema |
| L2 | Same JSON schema, native schema output and runtime validation, no retry |
| L3 | L2 plus one structural correction attempt |
| L4 | L3 plus deterministic semantic boundary feedback (source-line membership, candidate ID domain, canonical pair form, uniqueness) |

Do not pass reference answers, hidden labels, oracle correctness or hints to correction loops. The semantic validator must enforce only input-derived admissibility, never whether the answer is right. Every condition is scored against the same answer set after its own documented parser. Report format-valid rate separately from semantic precision/recall/F1. Empty output semantics need explicit agreement. Distinguish provider-native constrained decoding from prompt-based schema handling; do not silently switch output mode. L2−L1 includes schema presentation/provider enforcement, L3−L2 isolates retry opportunity, L4−L3 adds semantic feedback; L0/L1 has a deliberate format difference. Report realized requests and tokens, not just maxima. Run on exact installed tags; a small model ladder can be a separate factor, not a substitute for within-model controls.

## Resource comparability

Equal *allowed* token, request and wall limits are not equal realized compute. Token counts across model tokenizers/architectures are not FLOPs; a 9B token and a 0.8B token cannot be treated as equal compute. Record measured wall time, per-model token counts, model digests/quantization, Ollama version, host CPU/RAM/GPU and context settings. Report quality-versus-latency and quality-versus-budget curves; compare cold and warm cache blocks separately. Do not infer physical peak memory from /api/ps sampled loaded bytes. Actual energy requires external measurement; unmeasured cost stays null. Do not select only successful runs.

## Pilot and confirmatory discipline

1. Verify Doctor and native local inference with exact installed tags. If available hardware cannot run the target profile, choose a smaller explicit configuration and report it as a different profile.
2. Run a small A/F subset to test the data pipeline, not to claim superiority. Four cases × two groups = eight trials per repetition. Inspect errors and model tool behavior.
3. Use development split to tune prompts, output mode and resource limits. Freeze all choices, primary outcome and stopping rule before evaluation. Evaluation split is public/generated, not blind; an independently authored holdout and review are required for stronger generalization.
4. Run matched cases and repetitions in randomized order. The full current split has 36 × 6 = 216 planned trials per repetition; use explicit selection flags for slower hardware. Resume only with the same manifest; report segment boundaries and cache differences.
5. Use paired per-case effects rather than treating repeated trials as independent samples. The exploratory percentile interval in R12 clusters by case (at least five matched cases); it is not a preregistered confirmatory test. For confirmatory claims require complete planned coverage and an appropriate independent sample/power analysis; do not impute missing outcomes or stop because results look favorable.
6. Publish/retain all negative outcomes in the research record, separating malformed answers, runtime failures, denied delegations, missing trials and unmeasured resources. Scripted tests cannot support H1–H3.

## Scope boundary

R07/R08/R12 provide the executable infrastructure. G/H and L0–L4 are planned designs, not current runner options. R09/R10 implementation should wait for baseline real-model pilot evidence or a separate approved experimental realization; do not change principal policy merely to force favorable delegation. R11 adaptive scheduling remains outside this initial evaluation until resource measurements exist. No hardware purchase, external paid inference or commercial distribution is part of this protocol.
