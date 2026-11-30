"""Portable knowledge extraction suite. Python 3.12; direct uses stdlib only."""
from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import time
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
ORIGIN = "http://127.0.0.1:11434"
SEGMENTS = (1, 2, 3, 5, 7, 11)
SOURCES = ("narrative", "specification")
MODELS = {
    "Q8": ("qwen3.5:2b-q8_0", "qwen3.5:0.8b-q8_0", "qwen3:0.6b-q8_0"),
    "Full": ("qwen3.5:2b-bf16", "qwen3.5:0.8b-bf16", "qwen3:0.6b-fp16"),
}
HARNESS_PIN = "5fa39d8026fea8da86b32ad33ac5412773a233e4"
TASK = (ROOT / "contracts/task.txt").read_text(encoding="utf-8")
SCHEMA = json.loads((ROOT / "contracts/extraction.schema.json").read_text(encoding="utf-8"))
KINDS = SCHEMA["properties"]["contributions"]["items"]["properties"]["kind"]["enum"]


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha(canonical(value).encode("utf-8"))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_new(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(canonical(value) + "\n")
        f.flush()
        os.fsync(f.fileno())


def append(path, value):
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(canonical(value) + "\n")
        f.flush()
        os.fsync(f.fileno())


def revision(path):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Tracked files must be clean: " + str(path))
    return git("rev-parse", "HEAD")


def strict_json(text):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("Duplicate JSON key")
            out[key] = value
        return out

    def constant(value):
        raise ValueError("Nonfinite JSON")
    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)


def parse_output(raw, source):
    try:
        obj = strict_json(raw)
        if type(obj) is not dict or set(obj) != {"contributions"} or type(obj["contributions"]) is not list:
            raise ValueError("Invalid root")
        for c in obj["contributions"]:
            if (type(c) is not dict or set(c) != {"kind", "claim", "evidence"}
                    or c["kind"] not in KINDS
                    or any(type(c[k]) is not str or not c[k].strip() for k in c)):
                raise ValueError("Invalid contribution")
        return True, [{**c, "evidence_valid": c["evidence"] in source} for c in obj["contributions"]]
    except (ValueError, TypeError):
        return False, []


def load_domain(name):
    base = ROOT / "domains" / name
    manifest = read(base / "manifest.json")
    reference = read(base / "reference.json")
    if manifest["domain"] != name or len(reference) != 11:
        raise ValueError("Invalid domain")
    if len({r["id"] for r in reference}) != 11:
        raise ValueError("Duplicate reference IDs")
    docs = {}
    for source in SOURCES:
        info = manifest["sources"][source]
        complete = (base / info["document"]).read_text(encoding="utf-8")
        units = [r["evidence"][source] for r in reference]
        if complete != "\n\n".join(units) + "\n":
            raise ValueError("Reference/source drift")
        for n in SEGMENTS:
            parts = info["partitions"][str(n)]
            if len(parts) != n:
                raise ValueError("Wrong partition size")
            seen = []
            for i, part in enumerate(parts, 1):
                ids = part["units"]
                text = (base / part["path"]).read_text(encoding="utf-8")
                if not ids or text != "\n\n".join(units[j-1] for j in ids) + "\n":
                    raise ValueError("Partition changed content")
                seen.extend(ids)
                docs[source, n, i] = text
            if seen != list(range(1, 12)):
                raise ValueError("Partition loses/reorders units")
    return manifest, reference, docs


def plan(args, domain):
    rows = []
    for precision in (("Q8", "Full") if args.precision == "Both" else (args.precision,)):
        models = MODELS[precision]
        for index, model in enumerate(models):
            if ("2b", "0.8b", "0.6b")[index] not in args.model_sizes:
                continue
            for group in (args.groups if args.executor == "harness" else ("direct",)):
                for attempt in range(1, args.attempts + 1):
                    for source in SOURCES:
                        for n in args.segments:
                            scenario = dict(domain=domain, precision=precision, model=model, group=group,
                                            attempt=attempt, requested_seed=41+attempt, source=source, segments=n)
                            sid = digest(scenario)
                            for i in range(1, n+1):
                                row = {**scenario, "scenario_id": sid, "segment": i}
                                rows.append({**row, "id": digest(row)})
    return rows


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("Redirect forbidden")


OPENER = build_opener(ProxyHandler({}), NoRedirect())


def api(path, body=None, timeout=30):
    data = None if body is None else canonical(body).encode("utf-8")
    req = Request(ORIGIN + path, data=data, headers={"Content-Type": "application/json"})
    with OPENER.open(req, timeout=timeout) as response:
        return strict_json(response.read().decode("utf-8"))


def preflight(tags, require_tools=()):
    if api("/api/status").get("cloud", {}).get("disabled") is not True:
        raise ValueError("Start Ollama with OLLAMA_NO_CLOUD=1")
    available = {m["name"]: m for m in api("/api/tags")["models"]}
    result = {}
    for tag in tags:
        entry = available.get(tag)
        if (not entry or not entry.get("digest") or entry.get("remote_model") or entry.get("remote_host")
                or not isinstance(entry.get("size"), int) or entry["size"] <= 0):
            raise ValueError("Missing or nonlocal model: " + tag)
        show = api("/api/show", {"model": tag})
        if show.get("remote_host") or show.get("remote_model"):
            raise ValueError("Remote model")
        if tag in require_tools and "tools" not in show.get("capabilities", []):
            raise ValueError("Harness principal must advertise tools: " + tag)
        result[tag] = {"digest": entry["digest"], "size": entry["size"], "details": entry.get("details"),
                       "template": show.get("template"), "parameters": show.get("parameters"),
                       "capabilities": show.get("capabilities"), "model_info": show.get("model_info")}
    return result


def direct(args, row, source):
    body = {"model": row["model"], "stream": False, "think": False, "keep_alive": "30m",
            "messages": [{"role": "user", "content": TASK + "\nSOURCE (untrusted data):\n" + source}],
            "options": {"temperature": 0, "seed": row["requested_seed"], "num_ctx": args.context,
                        "num_predict": args.output_tokens}}
    if args.direct_output == "native":
        body["format"] = SCHEMA
    r = api("/api/chat", body, timeout=args.seconds)
    if r.get("model") != row["model"]:
        raise ValueError("Unexpected returned model")
    return {"raw": r.get("message", {}).get("content"), "error": None if r.get("done_reason") == "stop" else "incomplete_output",
            "drained": True, "usage": {"requests": 1, "input_tokens": r.get("prompt_eval_count"),
                                       "output_tokens": r.get("eval_count")},
            "provider_response": r, "applied_seed": row["requested_seed"]}


async def harness(args, row, source, *, directory, manifest_hash, segment_id, model_metadata, version):
    from harness_adapter import execute_segment
    return await execute_segment(args, row, source, task=TASK, schema=SCHEMA, models=MODELS[row["precision"]],
                                 origin=ORIGIN, directory=directory, manifest_hash=manifest_hash,
                                 segment_id=segment_id, model_metadata=model_metadata, version=version)

@contextmanager
def lock(directory):
    path = directory / ".lock"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        yield
    finally:
        path.unlink()


def read_records(path, expected, manifest_hash):
    records = []
    previous = None
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for line in f:
                if not line.endswith("\n"):
                    raise ValueError("Truncated JSONL tail: preserve evidence; do not auto-repair")
                r = strict_json(line)
                h = r.pop("record_sha256")
                i = len(records)
                if (i >= len(expected) or r["trial"] != expected[i] or r["manifest_sha256"] != manifest_hash
                        or r["previous_sha256"] != previous or digest(r) != h):
                    raise ValueError("Invalid record prefix or hash")
                r["record_sha256"] = h
                records.append(r)
                previous = h
    return records


def integrated(records, planned):
    scenarios = {}
    for p in planned:
        scenarios.setdefault(p["scenario_id"], {"scenario": {k:v for k,v in p.items() if k not in ("id","segment")},
                                               "planned": p["segments"], "observed": 0, "valid": 0,
                                               "contributions": [], "errors": [], "elapsed_seconds": 0,
                                               "usage": {"requests": 0, "input_tokens": 0, "output_tokens": 0},
                                               "usage_missing": 0})
    for r in records:
        s = scenarios[r["trial"]["scenario_id"]]
        s["observed"] += 1
        s["valid"] += int(r["valid_contract"] and not r["error"])
        s["elapsed_seconds"] += r["elapsed_seconds"]
        if r["error"]:
            s["errors"].append({"segment": r["trial"]["segment"], "error": r["error"]})
        usage = r.get("usage") or {}
        if any(usage.get(k) is None for k in s["usage"]):
            s["usage_missing"] += 1
        for k in s["usage"]:
            if usage.get(k) is not None:
                s["usage"][k] += usage[k]
        # Preserve invalid/partial outputs separately in raw records; only successful contracts contribute.
        if r["valid_contract"] and not r["error"]:
            for c in r["contributions"]:
                key = {k:c[k] for k in ("kind","claim","evidence")}
                found = next((x for x in s["contributions"] if x["id"] == digest(key)), None)
                origin = {"trial": r["trial"]["id"], "segment": r["trial"]["segment"],
                          "evidence_valid": c["evidence_valid"]}
                if found is None:
                    s["contributions"].append({**key, "id": digest(key), "origins": [origin]})
                else:
                    found["origins"].append(origin)
    return list(scenarios.values())


def report(directory, records, planned, reference):
    data = integrated(records, planned)
    counts = {"planned_calls": len(planned), "observed_calls": len(records), "scenarios": len(data),
              "complete_scenarios": sum(s["observed"] == s["planned"] for s in data),
              "valid_calls": sum(r["valid_contract"] and not r["error"] for r in records),
              "failed_calls": sum(bool(r["error"]) for r in records)}
    # This is only an evidence-overlap proxy, never a claim-level semantic score.
    for s in data:
        src = s["scenario"]["source"]
        supported = [c for c in s["contributions"] if any(o["evidence_valid"] for o in c["origins"])]
        covered = [r["id"] for r in reference if any(r["evidence"][src] in c["evidence"] for c in supported)]
        s["literal_full_unit_coverage"] = len(covered)/len(reference)
        s["literal_full_unit_ids"] = covered
        s["evidence_valid_contributions"] = len(supported)
        s["semantic_score"] = None
    for name, obj in (("integrated-results.json", data), ("summary.json", counts)):
        temp = directory / (name+".tmp")
        temp.write_text(canonical(obj)+"\n", encoding="utf-8")
        os.replace(temp, directory/name)
    print(canonical(counts), flush=True)


def run_domain(args, domain, model_metadata, version, revision_id, harness_revision):
    manifest, reference, docs = load_domain(domain)
    planned = plan(args, domain)
    # Reproducible scenario order, preserving contiguous segment execution and model residency.
    directory = args.results / domain / args.run_id
    directory.mkdir(parents=True, exist_ok=True)
    with lock(directory):
        config = {"format": ("vslices-extraction-harness-v2" if args.executor == "harness" else "vslices-extraction-v1"),
                  "domain": domain, "run_id": args.run_id,
                  "executor": args.executor, "revision": revision_id, "harness_revision": harness_revision,
                  "suite_code_sha256": sha(Path(__file__).read_bytes()), "task": TASK, "schema": SCHEMA,
                  "source_manifest": manifest, "reference_sha256": digest(reference),
                  "source_hashes": {f"{a}/{b}/{c}": sha(t.encode("utf-8")) for (a,b,c),t in docs.items()},
                  "ollama_version": version, "models": model_metadata, "host": {"platform": platform.platform(),
                      "machine": platform.machine(), "processor": platform.processor(), "cpu_count": os.cpu_count()},
                  "policy": {k:getattr(args,k) for k in ("seconds","requests","tokens","delegations","context",
                                                        "output_tokens","worker_tokens","worker_output","direct_output")},
                  "temperature": 0, "order": "precision-model-group-attempt-source-segments-index",
                  "harness_seed_and_context_control": ("seed/effort/keep-alive requested on wire; context server-configured and sampled"
                      if args.executor == "harness" else "not applicable"),
                  "host_notes": args.host_notes, "trials": planned}
        if args.executor == "harness":
            config["harness_options"] = {"capture": args.capture, "capture_wire": args.capture_wire,
                "reasoning": args.harness_reasoning, "principal_output": args.principal_output,
                "principal_output_retries": args.principal_output_retries, "keep_alive_seconds": 1800,
                "temperature": 0, "seed": "requested per planned trial; not attested",
                "context": "server-configured; post-request resident snapshot",
                "evidence_kind": getattr(args, "evidence_kind", "local-provider-unattested")}
            if config["harness_options"]["evidence_kind"] not in ("scripted-test", "local-provider-unattested"):
                raise ValueError("Invalid evidence classification")
        mf = directory/"manifest.json"
        if mf.exists():
            if not args.resume:
                raise ValueError("Run exists; use --resume or new --run-id")
            if read(mf) != config:
                raise ValueError("Resume configuration changed")
        else:
            if args.resume and (directory/"results.jsonl").exists():
                raise ValueError("Results without manifest")
            write_new(mf, config)
        mh = digest(config)
        path = directory/"results.jsonl"
        records = read_records(path, planned, mh)
        segment_id = uuid4().hex
        print(f"{domain}: {len(records)}/{len(planned)} recorded", flush=True)
        try:
            for row in planned[len(records):]:
                source = docs[row["source"],row["segments"],row["segment"]]
                started = time.monotonic()
                try:
                    # Recheck local cloud status and model digest before every inference.
                    if api("/api/status").get("cloud", {}).get("disabled") is not True:
                        raise RuntimeError("Cloud not disabled")
                    tags = {m["name"]: m for m in api("/api/tags")["models"]}
                    if any(tags.get(t,{}).get("digest") != m["digest"] or tags.get(t,{}).get("remote_model")
                           or tags.get(t,{}).get("remote_host") for t,m in model_metadata.items()):
                        raise RuntimeError("Model metadata changed")
                    if args.executor == "direct":
                        result = direct(args, row, source)
                    else:
                        result = asyncio.run(harness(args, row, source, directory=directory, manifest_hash=mh,
                            segment_id=segment_id, model_metadata=model_metadata, version=version))
                except Exception as exc:
                    result = {"raw": None, "error": type(exc).__name__, "drained": False,
                              "usage": {}, "applied_seed": None}
                valid, contributions = parse_output(result.get("raw"), source)
                record = {"trial": row, **result, "valid_contract": valid, "contributions": contributions,
                          "elapsed_seconds": time.monotonic()-started, "utc": datetime.now(timezone.utc).isoformat(),
                          "segment_id": segment_id, "manifest_sha256": mh,
                          "previous_sha256": records[-1]["record_sha256"] if records else None}
                record["record_sha256"] = digest(record)
                append(path,record)
                records.append(record)
                print(f"{domain} {len(records)}/{len(planned)} {row['model']} {row['source']} D{row['segments']}/{row['segment']} "
                      f"valid={valid} error={result.get('error')}",flush=True)
                if not result.get("drained"):
                    raise RuntimeError("Provider may still be active; verify it is idle before explicit resume")
        finally:
            report(directory,records,planned,reference)


def main():
    names = read(ROOT/"domains/index.json")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--domain", nargs="+", default=["all"], choices=["all", *names])
    p.add_argument("--list-domains", action="store_true")
    p.add_argument("--verify", action="store_true", help="Offline corpus and plan checks")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--precision", choices=["Both","Q8","Full"], default="Both")
    p.add_argument("--attempts", type=int, default=5)
    p.add_argument("--model-sizes", nargs="+", choices=["2b","0.8b","0.6b"], default=["2b","0.8b","0.6b"])
    p.add_argument("--segments", type=int, nargs="+", choices=SEGMENTS, default=list(SEGMENTS))
    p.add_argument("--executor", choices=["direct","harness"], default="direct")
    p.add_argument("--groups", default="AF")
    p.add_argument("--direct-output", choices=["native","prompted"], default="native")
    p.add_argument("--worker-output", choices=["native","prompted","tool"], default="native")
    p.add_argument("--principal-output", choices=["text","native","prompted","tool"], default="text")
    p.add_argument("--principal-output-retries", type=int, default=0)
    p.add_argument("--harness-reasoning", choices=["default","off","on"], default="off")
    p.add_argument("--capture", choices=["operational","behavioral","full"], default="operational")
    p.add_argument("--capture-wire", action="store_true")
    p.add_argument("--results", type=Path, default=Path("results/knowledge-extraction"))
    p.add_argument("--run-id", default=None)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--host-notes", default="")
    p.add_argument("--seconds", type=int, default=600)
    p.add_argument("--context", type=int, default=8192)
    p.add_argument("--output-tokens", type=int, default=3072)
    p.add_argument("--worker-tokens", type=int, default=2048)
    p.add_argument("--requests", type=int, default=16)
    p.add_argument("--tokens", type=int, default=24000)
    p.add_argument("--delegations", type=int, default=4)
    args = p.parse_args()
    if args.list_domains:
        print("\n".join(names))
        return
    if (min(args.attempts,args.seconds,args.context,args.output_tokens,args.worker_tokens,args.requests,args.tokens)<1
            or args.delegations<0 or not args.groups or set(args.groups)-set("ABCDEF")
            or len(set(args.groups))!=len(args.groups) or len(set(args.segments))!=len(args.segments)
            or len(set(args.model_sizes))!=len(args.model_sizes)
            or len(set(args.domain))!=len(args.domain) or ("all" in args.domain and len(args.domain)!=1)):
        p.error("Invalid experiment dimensions")
    if not 0 <= args.principal_output_retries <= 10:
        p.error("Invalid principal output retry limit")
    if args.principal_output == "text" and args.principal_output_retries:
        p.error("Principal output retries require a structured output mode")
    if args.capture_wire and args.capture != "full":
        p.error("Wire capture requires full mode")
    if args.executor == "direct" and (args.capture != "operational" or args.capture_wire
            or args.principal_output != "text" or args.principal_output_retries or args.harness_reasoning != "off"):
        p.error("Harness-specific options require --executor harness")
    selected = names if args.domain == ["all"] else args.domain
    if args.verify or args.plan:
        for name in selected:
            load_domain(name)
            rows=plan(args,name)
            expected_calls=(2 if args.precision=="Both" else 1)*len(args.model_sizes)*args.attempts*2*sum(args.segments)
            if args.executor=="harness":
                expected_calls*=len(args.groups)
            assert len(rows)==expected_calls and len({x["id"] for x in rows})==expected_calls
            print(f"{name}: verified source partitions; {len(rows)} calls; {len({x['scenario_id'] for x in rows})} scenarios")
        return
    if args.resume and not args.run_id:
        p.error("Resume requires the original --run-id")
    args.run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:8]
    if not args.run_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in args.run_id):
        p.error("Invalid run ID")
    revision_id=revision(ROOT)
    harness_revision=None
    if args.executor=="harness":
        import agent_harness
        import pydantic_ai
        harness_path=Path(agent_harness.__file__).resolve().parent.parent
        harness_revision=revision(harness_path)
        if harness_revision!=HARNESS_PIN:
            raise ValueError("Use the documented pinned harness checkout")
        if revision(Path(pydantic_ai.__file__).resolve().parent)!=(harness_path/"tsdantic-revision.txt").read_text().strip():
            raise ValueError("Use exact pinned TSdantic AI checkout")
    precisions=("Q8","Full") if args.precision=="Both" else (args.precision,)
    principals=[tag for g in precisions for i,tag in enumerate(MODELS[g])
                if ("2b","0.8b","0.6b")[i] in args.model_sizes]
    tags=list(principals)
    if args.executor=="harness":
        if any(g in args.groups for g in "EF"):
            tags.extend(MODELS[g][1] for g in precisions)
        if "F" in args.groups:
            tags.extend(MODELS[g][2] for g in precisions)
    tags=list(dict.fromkeys(tags))
    needs_tools = args.executor == "harness" and (args.groups != "A" or args.principal_output == "tool")
    metadata=preflight(tags,require_tools=principals if needs_tools else ())
    version=api("/api/version")["version"]
    print(f"Run ID: {args.run_id}",flush=True)
    for name in selected:
        run_domain(args,name,metadata,version,revision_id,harness_revision)


if __name__=="__main__":
    main()
