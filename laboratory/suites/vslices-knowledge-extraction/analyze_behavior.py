"""Offline verified behavioral sidecar report for semantic-lab v2 manifests."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import run
from harness_adapter import profile_for, trace_identity


def analyze_run(directory: Path):
    from agent_harness.replay import METRICS, analyze, check_reference, load_trace, require
    manifest = run.strict_json((directory / "manifest.json").read_text(encoding="utf-8"))
    require(manifest.get("format") == "vslices-extraction-harness-v2" and manifest.get("executor") == "harness",
            "Behavior report requires a v2 Harness manifest")
    options = manifest["harness_options"]
    mode = options["capture"]
    evidence_kind = options["evidence_kind"]
    require(evidence_kind in ("scripted-test", "local-provider-unattested"), "Invalid evidence classification")
    mh = run.digest(manifest)
    planned = manifest["trials"]
    rows = run.read_records(directory / "results.jsonl", planned, mh)
    coverage = defaultdict(Counter)
    counts = defaultdict(Counter)
    choices = defaultdict(Counter)
    trials = []
    for trial in planned:
        key = (trial["precision"], trial["model"], trial["group"])
        coverage[key]["planned"] += 1
    for row in rows:
        trial = row["trial"]
        key = (trial["precision"], trial["model"], trial["group"])
        coverage[key]["observed"] += 1
        reference = row.get("behavior_trace")
        entry = {"trial_id": trial["id"], "scenario_id": trial["scenario_id"],
                 "group": trial["group"], "principal": trial["model"], "error": row["error"],
                 "valid_contract": row["valid_contract"]}
        if mode == "operational":
            status = "not_requested" if reference is None else "invalid_trace"
        elif reference is None:
            status = "missing_reference"
        else:
            try:
                check_reference(reference, mode)
                path = directory / "behavior" / reference["file"]
                require(not path.is_symlink(), "Symlink trace is not accepted")
                trace = load_trace(path, reference["sha256"])
                profile = profile_for(trial, reasoning=options["reasoning"], context=manifest["policy"]["context"])
                require(row["inference_profile"] == profile.metadata(), "Profile mismatch")
                for m in row["models"]:
                    require(m["digest"] == manifest["models"][m["name"]]["digest"], "Model digest mismatch")
                identity = trace_identity(trial, manifest["run_id"], mh, row["segment_id"],
                                          row["models"], manifest["ollama_version"], profile, evidence_kind)
                require(row["evidence_kind"] == evidence_kind, "Evidence classification mismatch")
                require(trace.header["identity"] == identity and trace.header["trace_id"] == reference["trace_id"]
                        and trace.header["mode"] == mode and trace.complete == reference["complete"],
                        "Trace identity mismatch")
                if trace.footer:
                    require(trace.footer["counts"] == row["usage"] and trace.footer["runtime_events"] == row["events"]
                            and trace.footer["error"] == row["error"] and trace.footer["drained"] == row["drained"],
                            "Trace footer/result mismatch")
                analysis = analyze(trace, timeline=False)
                status = "verified_complete" if trace.complete else "verified_incomplete"
                entry["trace"] = reference
                if trace.complete:
                    for role in analysis["by_role"]:
                        target = counts[(*key, role["role"], role["model_id"])]
                        for metric in METRICS:
                            if role[metric] is not None:
                                target[metric] += role[metric]
                    choices[key].update(analysis["observed_delegate_choices"])
            except FileNotFoundError:
                status = "missing_file"
            except (ValueError, KeyError, TypeError, OSError):
                status = "invalid_trace"
        coverage[key][status] += 1
        entry["trace_status"] = status
        trials.append(entry)
    fields = ("planned", "observed", "not_requested", "missing_reference", "missing_file",
              "invalid_trace", "verified_incomplete", "verified_complete")
    return {"format": "semantic-lab-v2-behavior-report", "manifest_sha256": mh,
            "run_id": manifest["run_id"], "evidence_kind": evidence_kind, "capture": mode,
            "coverage": [{"precision": p, "principal": m, "group": g,
                          **{f: c[f] for f in fields}, "missing_trials": c["planned"] - c["observed"]}
                         for (p, m, g), c in sorted(coverage.items())],
            "complete_trace_role_totals": [{"precision": p, "principal": m, "group": g, "role": role,
                "model_id": mid, **{k: (None if k == "thinking_nonempty_parts" and mode != "full" else c[k])
                                     for k in METRICS}}
                for (p, m, g, role, mid), c in sorted(counts.items())],
            "complete_trace_delegate_choices": [{"precision": p, "principal": m, "group": g, "choices": dict(c)}
                                               for (p, m, g), c in sorted(choices.items())],
            "trials": trials, "limitations": ["Only complete verified sidecars contribute to behavioral totals.",
                "Missing trace coverage may bias comparisons. This is not a semantic score or latent cognition."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run.write_new(args.output, analyze_run(args.run))


if __name__ == "__main__":
    main()
