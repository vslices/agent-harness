# Paper 003 — Composable Cognitive Specialization through Weight-Space Interventions in Small Language Models

Status: research hypothesis; no successful original intervention or composition claimed.

## Question and contribution
Can bounded cognitive operations be improved through targeted weight-space interventions on a shared small checkpoint, while retaining unrelated capabilities, and can independently developed interventions be composed without destructive interference?

## Orientation
Use Qwen3.5-0.8B unquantized as preferred common base W0; preserve Qwen3-0.6B historical CS01 work and Qwen3.5-2B comparative reference. Cognitive specializations are operation-specific rather than personalities or agents. Candidate operations include semantic discrimination (CS01), logical/scope preservation, evidence verification, loop resistance (CS05), knowledge extraction (CS06); verify canonical labels/contracts before formalizing intermediate IDs.

## Hypotheses
H1: discovery data can identify a reproducible intervention improving a bounded target operation. H2: targeted interventions can preserve measured non-target capabilities within predefined tolerances. H3: some deltas can be composed with bounded interference, while others conflict. H4: gains may survive selected quantizations. None established.

## Design
Use separate WSP discovery material, starting with 48 synthetic families/96 entries and growing with Spanish natural and natural-derived sources; V1 and V1.1 evaluation examples are not discovery material. Freeze independent development and heldout families before selecting interventions. Characterize baseline failure modes; replicate external WSP as a methodological reference, inspect activations and candidate weight directions, test matched controls (no-op, random matched perturbations, layer/scale ablations) and record exact tensors, coefficients, seeds, code and compute. Distinguish activation correlations from causal intervention evidence. Do not claim gradient training is required for WSP. Define each delta as W_i-W0 at identical tensor layout and dtype; compare W0, individual deltas, additive combinations W0+sum(alpha_i delta_i), and appropriate composition/order controls where methods are nonlinear. Check target performance, cross-capability regressions, general-task controls, numerical stability and quantization robustness. Compare against prompt/segmentation baselines and relevant alternative adaptation methods under declared budgets. Predefine acceptance/noninferiority tolerances and use family-level uncertainty. Never tune on heldout or exposed V1 results.

## Deliverables and gates
Reproducible intervention recipes, independently curated discovery/development/heldout corpora, delta provenance and hashes, capability transfer/interference matrix, ablations, negative results, and licensed model artifacts or regeneration instructions. Gate composition experiments on replicated individual interventions; report null results rather than assert independence. Candidate venue: mechanistic interpretability or efficient adaptation research track after literature and policy review.
