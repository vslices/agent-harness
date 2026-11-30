"""Versioned semantic-lab v2 bridge to the pinned Harness API.

No oracle or reference units enter the model request. Direct v1 stays separate.
"""
from __future__ import annotations

from dataclasses import asdict


def profile_for(row, *, reasoning, context):
    from agent_harness.inference_profile import InferenceProfile
    return InferenceProfile(temperature=0, seed=row["requested_seed"], reasoning=reasoning,
                            keep_alive_seconds=1800, expected_context_tokens=context)


def trace_identity(row, run_id, manifest_hash, segment_id, models, version, profile, evidence_kind):
    return {"mode": "semantic-lab-v2", "run_id": run_id, "manifest_sha256": manifest_hash,
            "segment_id": segment_id, "trial_id": row["id"], "domain": row["domain"], "group": row["group"],
            "evidence_kind": evidence_kind, "models": models, "ollama_version": version,
            "inference_profile": profile.metadata()}


async def execute_segment(args, row, source, *, task, schema, models, origin, directory,
                          manifest_hash, segment_id, model_metadata, version):
    import httpx2
    from openai import AsyncOpenAI
    from pydantic_ai import UsageLimits
    from pydantic_ai.external_contracts import ExternalContract
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.ollama import OllamaProvider
    from agent_harness.agents import Harness
    from agent_harness.behavior import capture_to
    from agent_harness.inference_profile import observe_context
    from agent_harness.lab import groups
    from agent_harness.local_config import local_origin, verify_local_models
    from agent_harness.native_observation import wire_hooks
    from agent_harness.runtime import Policy

    origin = local_origin(origin + "/v1")
    principal = row["model"]
    _, research, extract = models
    group = next(g for g in groups(principal, research, extract) if g.id == row["group"])
    profile = profile_for(row, reasoning=args.harness_reasoning, context=args.context)
    evidence_kind = getattr(args, "evidence_kind", "local-provider-unattested")
    if evidence_kind not in ("scripted-test", "local-provider-unattested"):
        raise ValueError("Invalid evidence classification")
    if args.capture_wire and args.capture != "full":
        raise ValueError("Wire capture requires full mode")
    if args.principal_output not in ("text", "native", "prompted", "tool"):
        raise ValueError("Invalid principal output mode")
    contract = None if args.principal_output == "text" else ExternalContract("KnowledgeExtraction", schema)
    workers = tuple(m for m in (group.research, group.extract) if m)
    async with httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=args.seconds,
                                  event_hooks=wire_hooks(origin, args.capture_wire)) as http:
        installed = await verify_local_models(http, origin, principal, *workers,
                                               require_principal_tools=bool(group.tools or group.allowed or args.principal_output == "tool"))
        for m in installed:
            expected = model_metadata[m.name]
            if m.digest != expected["digest"]:
                raise ValueError("Model digest changed")
        response = await http.get(origin + "/api/version")
        response.raise_for_status()
        if response.json()["version"] != version:
            raise ValueError("Local Ollama version changed")
        captured_models = [asdict(m) for m in installed]
        client = AsyncOpenAI(base_url=origin+"/v1", api_key="local-only", organization="", project="",
                             max_retries=0, http_client=http)
        provider = OllamaProvider(openai_client=client)
        def model(tag):
            return OpenAIChatModel(tag or principal, provider=provider)
        h = Harness(model(principal), model(group.research), model(group.extract),
                    worker_output=args.worker_output, principal_max_tokens=args.output_tokens,
                    worker_max_tokens=args.worker_tokens, delegation_tools=bool(group.allowed),
                    deterministic_tools=group.tools, self_review=group.review, capture_mode=args.capture,
                    inference_profile=profile, principal_contract=contract, principal_output_mode=args.principal_output,
                    principal_output_retries=args.principal_output_retries)
        identity = trace_identity(row, args.run_id, manifest_hash, segment_id, captured_models, version, profile, evidence_kind)
        with capture_to(directory / "behavior", args.capture, identity) as recorder:
            turn = await h.run(task + "\nSOURCE (untrusted data):\n" + source,
                               policy=Policy(group.allowed, max_attempts=args.delegations, wall_seconds=args.seconds),
                               limits=UsageLimits(request_limit=args.requests, total_tokens_limit=args.tokens),
                               recorder=recorder)
        reference = recorder.reference() if recorder else None
        return {"raw": turn.output, "error": turn.error, "drained": turn.drained,
                "usage": asdict(turn.counts), "model_usage": [asdict(m) for m in turn.model_usage],
                "events": [asdict(e) for e in turn.events], "requested_seed": row["requested_seed"],
                "applied_seed": None, "inference_profile": profile.metadata(), "models": captured_models,
                "behavior_trace": reference, "evidence_kind": evidence_kind,
                "context_observation": await observe_context(http, origin, profile, tuple(m.name for m in installed))}
