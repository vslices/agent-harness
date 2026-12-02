# Paper 001 — Beyond Mathematical Reasoning: Cross-Task Transfer and Trade-offs of Weight-Space Programming in Small Language Models

Status: exploratory proposal; preliminary observations exist. Priority: consolidate current experiment.

## Question and contribution
Does an externally developed WSP intervention aimed at mathematical reasoning transfer to evidence-grounded knowledge extraction, and what trade-offs accompany it? Attribute the external intervention to its original developers, not Alive Lab. Astra is the local conversational label for the tested WSP variants, not proof of authorship or provenance. Verify the original method, checkpoint identity, licenses and related literature before claiming novelty.

## Hypotheses
H1: the intervened Qwen3.5-0.8B reduces nontermination/truncation under the same inference budget. H2: gains in termination may coexist with regressions in evidence fidelity or semantic precision. H3: effects vary by segmentation and precision. These are hypotheses, not mechanistic conclusions.

## Current evidence
V1 has eight domains, two source forms, six partitions and five requested seeds. Three domains were run in direct-v1/direct-v2; five remain to be completed as of planning. Prior exploratory comparison reported 1645/1740 complete/valid original calls versus 1740/1740 WSP; literal evidence validity 3385/3580 vs 3690/4220; generated tokens 513320 vs 259465. Recompute all figures from raw manifests/results before publication, distinguish valid JSON from provider stop and semantic correctness, and report missing or failed calls explicitly. Evidence substring validity is not truth. No verified circuit localization or causal isolation yet.

## Design
Pair original and WSP BF16 and Q8_0 by domain, source, partition, segment, repetition and requested seed. Verify base identity, tokenizer, template, backend, actual quantization and intervention lineage; derive paired quantizations from corresponding unquantized checkpoints with same tools. Record budgets, decoding, hardware, elapsed time and failures. Compare all planned calls and separately matched complete scenarios; do not hide recovery effects via survivor-only analysis. Include structural validity, stop reason, loops, evidence binding, semantic recall/precision, valid knowledge per token and latency. Blind semantic review, ideally two independent adjudicators with agreement and adjudication. Cluster uncertainty by source/scenario family, not repeated calls; report effect sizes and limitations. Use V1 for exploratory regression and a reserved independent subset for confirmatory evidence; predefine outcomes before seeing it.

## Deliverables and gates
Reproducible matched analysis; complete eight-domain V1; semantic annotations; independent confirmation; artifact release with raw results, manifests, scripts and model provenance. Literature review and disclosure of AI assistance required. Negative or null findings remain publishable candidates. Candidate venues: TMLR or an empirical ML/NLP venue, subject to scope and policy checks. No acceptance implied.
