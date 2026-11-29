# Agent Harness decisions

- H001: preserve principal identity and model-chosen delegation; scheduler authorizes and executes, does not choose on the principal's behalf.
- H002: reuse fork ExternalContract and contract_tool / native Pydantic AI tools and model usage limits where applicable. Scheduler is independent of provider and model framework so its control-plane invariants can be tested locally without model packages. Distinguish model identifier (weights), capability/agent identifier, execution identifier and run-scoped state.
- H003: begin with bounded asynchronous delegation and default one active subordinate. This limits contention, not a guarantee of simultaneous model residency or foreground availability at the engine. No engine unload operation. Do not introduce a persistent server or external inference dependency before R05.
- H004: work on branch/PR; no secrets, paid services, or user/customer data. Research fixtures must be synthetic.
