# Semantic Capability Laboratory

Purpose: characterize small local language models as composable semantic processors for Agent Harness and TSdantic AI, not as general intelligence rankings.

## Protocol
- Synthetic/public tasks, no client data, credentials or personal prompts. Preserve negative results.
- Separate development examples from held-out evaluation. Freeze dataset, gold labels, rubric, prompts, schemas and settings before measurement.
- Paired Q8_0 versus BF16/F16 runs; verify model metadata, checkpoint identity and template. Different packaged weights are a confound, not proof of pure quantization effects.
- Three attempts per case; distinguish schema permutations from sampling seeds. Report distinct cases as the independent units, not repeated calls.
- Record exact model identifiers, digest, runtime, hardware, settings, prompt, output, validation, tokens, cache, latency, failures and run ID. Separate cold loading and warm inference.
- Compare direct, isolated, batch and composed strategies with identical information and account for every invocation. Include abstention, false acceptance and false rejection, not just accuracy.
- No automatic routing from known gold labels. Evaluate learned routing on held-out cases.
- Human review for ambiguous gold labels; machine evaluation for explicitly defined finite representations.

## Roadmap
| ID | Operation | Status |
|---|---|---|
| 002 | Monolithic requirement extraction | Observed, raw archive pending |
| 003 | Isolated classification | Observed, raw archive pending |
| 004 | Classification across precision and enum permutations | Observed, normalized record committed separately |
| 005 | Matched batch vs isolated classification | Proposed |
| 006 | Disagreement arbitration, including shared wrong answers and correct abstention | Proposed |
| 007 | Discriminated formal constraint representation | Proposed |
| 008 | Semantic equivalence, strengthening, weakening, contradiction | Proposed |
| 009 | Autonomous tool selection and delegation | Proposed |
| 010 | Composition with conflicting evidence and missing information | Proposed |

For 007/008, prioritize quantifiers, negation, optionality, inclusive/exclusive bounds, scope, state guards, and temporal direction. Score exact semantic representations and counterexamples rather than stylistic similarity. Test robustness against paraphrases and irrelevant context. Compare accuracy, agreement, coverage, latency and tokens.

## Layout
- experiments/: preregistered protocols
- datasets/: versioned synthetic cases with gold answers
- runners/: reproducible local execution
- evaluators/: deterministic scoring
- results/: immutable run records (sanitized)
- profiles/: derived observations, not universal model abilities

Historical results are exploratory and not deployment guarantees. The initial corpus is small; no universal equivalence of Q8 and 16-bit weights has been established.

## VSlices extraction suite

[Eight-domain portable corpus and direct/harness adapters](suites/vslices-knowledge-extraction/README.md). Pilot v1; five repetitions, both precision variants, C1 and D2/D3/D5/D7/D11. Separate reference and shared semantic adjudication. This suite is not the prior isolated classification experiment.

## Harness interoperability v2

Separate branch research/semantic-capability-lab-v2 adds a new pinned Harness adapter, explicit requested inference controls, optional principal schema modes and verified behavioral sidecars. Existing standalone v1 campaign remains on the original branch/revision; no resume across revisions. See the extraction suite README and protocol.
