# Paper 002 — Semantic Granularity, Quantization and Evidence Fidelity: A Benchmark for Knowledge Extraction in Small Language Models

Status: benchmark proposal; V1 frozen, V1.1 and extended precision matrix planned.

## Contribution
An openly reproducible evaluation instrument for semantic knowledge extraction, examining how segmentation, numerical precision, source provenance and language interact. Distinguish operational success, evidence fidelity and semantic correctness. Benchmark contribution stands independently of whether WSP succeeds.

## Research questions
RQ1: How does semantic granularity affect knowledge extraction?
RQ2: How does quantization affect distinct semantic capabilities?
RQ3: Can decomposition compensate for quantization degradation, at what total compute and context cost?
RQ4: How robust are WSP intervention effects under quantization?
RQ5: Do patterns transfer across languages and natural vs synthetic sources?

## Corpus
V1: eight synthetic domains, 88 reference units, 16 complete source forms, 464 segment inputs across C1/D2/D3/D5/D7/D11, including correlated partitions. Freeze the original files. V1.1: add 48 semantically differentiated evaluation records per domain (384), prioritizing natural Spanish sources from Chile and Latin America; verify licenses, provenance, privacy, original evidence and annotation quality. Distinguish synthetic, natural and natural-derived material; preserve document families across splits. Do not infer normative rules from observed transactions. Independently curate heldout records and keep them unavailable during intervention selection. Spanish natural vs English synthetic is confounded: use matched bilingual and provenance controls, not language-only conclusions. Record corpus versions, task definitions, annotation guidelines, multiple reviewers and agreement.

## Precision ladder (first-class experimental axis)
Existing fidelity suite: Full (BF16/FP16, not FP32), Q8_0, Q6_K, Q5_K_M, Q4_K_M. Extend to Q5_K_S, Q4_K_S, Q3_K_L/M/S, Q2_K (11 levels including Full). Survey additional compatible IQ and other quantizer families; do not assume support or equate nominal bits with effective bits per weight. Goal: cover all materially distinct compatible quantizations, reporting unsupported or failed variants; exact final list is established by backend/architecture compatibility and provenance. Record quantizer build, parameters, calibration/imatrix data if required, actual size/bpw and tensor mix. Generate each from the corresponding unquantized checkpoint, never requantize an already quantized variant. Match tokenizer, template, decoding, context, backend and hardware. Treat different quantization methods as categorical, not an ordered scalar alone.

## Matrix and cost
Four checkpoints (Qwen3-0.6B, Qwen3.5-0.8B, Qwen3.5-2B, Qwen3.5-0.8B external WSP), eight domains, 58 segment inputs/domain, five repetitions, 11 precision levels: 102080 planned calls for V1 if all combinations are supported. A 20-level compatible ladder would yield 185600 calls under the same assumptions. Neither total includes V1.1; determine its matrix after its unit/partition design is frozen. Qwen3.5-0.8B is the primary specialization checkpoint. Existing V1 runs are not automatically equivalent to newly derived quantizations. Pilot compatibility and cost, then freeze the matrix; disclose incomplete cells. Repetitions at deterministic decoding are reproducibility checks, not independent data.

## Metrics and analysis
Semantic recall/precision per reference unit and claim; evidence exactness and claim-evidence entailment; negation, quantifier, scope and conditional preservation; termination, loops, invalid outputs, coverage; correct knowledge per token, total input/output tokens, latency, throughput, RAM/VRAM and checkpoint size. Measure end-to-end scenario costs, including integration, to assess decomposition trade-offs. Reuse actual-token/logit fidelity runner with teacher-forced shared prefixes and greedy trajectories; do not confuse character differences with token differences. Report differences relative to matched Full checkpoints; WSP gain G(q)=S(WSP_q)-S(Original_q), and compare G(q) with G(Full). Use paired, family-clustered uncertainty and prespecified primary outcomes; distinguish exploratory comparisons and multiplicity. Hypothesis that fine segmentation compensates for quantization is not an observed result.

## Deliverables and gates
Versioned corpus and data cards; source/license register; annotation guide and adjudicated references; compatibility manifest and quantization reproduction scripts; runner and analysis; full raw results and compute/quality trade-off report; baseline and heldout results. Review literature and dataset leakage before publication. Candidate venue: dataset/evaluation or NLP/ML benchmark track; verify current calls and scope. No claim of benchmark independence from related V1 partitions or external model pretraining.
