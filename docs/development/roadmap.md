# MVP realization roadmap

The normative acceptance gates remain in autonomous-execution.md.

| Realization | Status |
| --- | --- |
| R00 | Complete (fork source recognition) |
| R01 | Verified at pinned fork revision 9c31a21 |
| R02 | Verified lowering, native Agent and offline provider projection |
| R03 | Verified native two-agent contract exchange |
| R04 | Verified scheduler and model-selected heterogeneous delegation in CI |
| R05 | Software gate verified through native simulation and loopback HTTP CLI; real model inference pending |
| R06 | Reproducible mechanism verified through deterministic A/F HTTP trials; actual cognitive experiment pending |

Do not count deterministic model simulations as evidence of cognitive performance. Do not mark realizations complete until their normative gates are satisfied.

## Owner-approved experimental extension

R07, R08 and R12 were approved after the initial MVP. They preserve the original research purpose and do not authorize hardware purchases, paid services, or commercialization. R09–R11 remain research candidates, not automatic expansion of runtime scope.

| Realization | State | Evidence / gate |
| --- | --- | --- |
| R07 — Experimental readiness | Verified launcher and doctor | Windows CI and deterministic preflight; actual host check separate |
| R08 — Cognitive benchmark | Verified deterministic generator and rubric | 72 synthetic cases, separated public splits, independent reference tests; no cognitive claims |
| R12 — Experimental reporting | Verified report, native resume integration and Windows actions | Immutable plans, coverage, paired reports, retained failures, cooperative writer lock and resume |

## Owner-approved behavioral observation extension

| Realization | State | Gate |
| --- | --- | --- |
| R13 — Agent Behavioral Observability | Verified software | Explicit local capture modes; native per-invocation request/response/history and failure evidence; role/tool linkage; no default content persistence; CI |
| R14 — Behavioral Analysis & Replay | Verified software | Offline integrity-aware timeline and descriptive behavior analysis; disclose missing/truncated evidence; no claims of hidden cognition; CI |

## Owner-approved pre-execution extensions

| Realization | State | Gate / evidence |
| --- | --- | --- |
| R15 — Experimental interoperability | Verified software | Requested controls, wire evidence, optional principal contracts; isolated semantic-lab v2 verified on Linux/Windows; v1 untouched |
| R16 — Counterfactual execution | Verified bounded software | Single-request local intervention at a linked accepted tool return; original/withheld/alternative; no tool execution; verified lineage |
| R19 — Experimental provenance (minimum) | Verified software | Content-addressed hypothesis/evidence dossier, counterfactual plan and result lineage, explicit limitations |

Core CI 46336278318 (5fa39d8); adapter CI 46336604319 (f26da32). These are deterministic/scripted software results, not real inference. R17/R18 and adaptive allocation remain dependent on observed evidence; do not delay or modify ongoing standalone v1 runs.

## Approved usage architecture (H020; future presentation work)

The [usage architecture](usage-architecture.md) defines a shared headless core, with independent Agent Harness Chat and Agent Harness Laboratory interfaces and continued first-class CLI/PowerShell/programmatic access. Both graphical interfaces and any required integration/API adapter are future work, not additional R00–R19 acceptance gates. No realization ID, stack, transport or implementation schedule is assigned yet. Continue the headless research path unchanged.
