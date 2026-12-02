# Objective — Resource-aware compositional cognitive specialization

Status: officially established orientation by Hernán in collaboration with Limen, 2026-12-02. Experimental assignments remain revisable. Applies to An Autopsy — Cognitive Intervention 001 and subsequent related investigations.

## Objective

Build and evaluate organizations of small, specialized language models that coordinate knowledge-processing tasks, maximizing semantic effectiveness and utilization of computational resources. Select responsibilities empirically based on baseline competence, effective completion, operational cost, and potential for specialization. Optimize the complete organization rather than the isolated model. The shared corpus is independent of any single model, intervention, quantization, or task contract; benchmarks are projections of it.

## Preliminary role hypotheses (not fixed assignments)

- Qwen3.5-2B: general orchestrator, segment high-semantic-density inputs into smaller tasks while preserving semantic dependencies; distribute tasks to smaller models and coordinate their outcomes.
- Qwen3.5-0.8B: open responsibility; domain-level specialization or intermediate processing are candidate directions.
- Qwen3-0.6B: establish a sufficiently competent general-purpose fallback and use it as a possible base for domain/subdomain specialists.
- Candidate organization: 0.8B domain specialists with 0.6B subdomain specialists; not a commitment. Reassign responsibilities if empirical results support alternatives. Specialize by capability, domain, subdomain, or a justified combination.

## Evidence and resource objective

Evaluate baseline and intervened models separately; preserve quantization, context size, task, runtime, prompts, and hardware provenance. Measure semantic precision/recall, literal evidence fidelity, scope and modality preservation, termination and usable task completion, latency, tokens, loading/eviction costs, peak/resident memory, memory-time integral (MiB s), and coordination cost. Compare end-to-end correct contributions per second and per MiB s, with precision/coverage gates. Do not reward unsupported output volume. Measure routing, segmentation and recomposition against dependency-aware references, not just fragment size. These are proposed operational measures, not results or acceptance thresholds.

## Corpus implications

Classify contributions by domain and subdomain, provenance, semantic kind, family, representation, dependency and evidence. One document can cover multiple subdomains, and a contribution may have one primary topic plus additional tags. Distinguish annotated contribution instances, distinct adjudicated semantic units, and unadjudicated candidate blocks. Never equate them. Establish corpus sufficiency independently of current model limitations; experimental sufficiency (S5) depends on the capability and assigned responsibility. Keep exposed V1/V1.1 evaluation separate from training and future confirmatory evaluation. Maintain 48 synthetic +48 natural +24 natural-derived records/domain as a construction target, not a semantic sufficiency guarantee. No fixed count per subdomain yet.

## Current status

Role hypotheses are not validated. V1 remains frozen; V1.1.1 has 480 annotated candidate records; the 805 natural candidate blocks are not adjudicated contributions. Rights and independent validation remain unresolved.
