"""Offline structural checks for V1.1 evaluation candidates (stdlib only)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KINDS = {"concept", "property", "relationship", "constraint", "behavior",
         "precondition", "outcome", "transition", "exception", "actor",
         "driver", "ordering", "uncertainty"}

def validate():
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    ids, texts = set(), set()
    assert set(manifest["domains"]) == set(json.loads((ROOT.parent / "domains/index.json").read_text(encoding="utf-8")))
    for domain, stats in manifest["domains"].items():
        rows = [json.loads(line) for line in (ROOT / "records" / (domain + ".jsonl")).read_text(encoding="utf-8").splitlines()]
        assert len(rows) == stats["records"] == 48
        for i, row in enumerate(rows, 1):
            assert row["id"] == f"v1.1-{domain}-{i:03d}"
            assert row["domain"] == domain and row["language"] == "es"
            assert row["split"] == "evaluation-candidate"
            assert row["id"] not in ids and row["source"] not in texts and row["source"].strip()
            ids.add(row["id"]); texts.add(row["source"])
            assert set(row["expected"]) == {"contributions"}
            assert len(row["expected"]["contributions"]) == 1
            for c in row["expected"]["contributions"]:
                assert set(c) == {"kind", "claim", "evidence"}
                assert c["kind"] in KINDS and c["claim"].strip() and c["evidence"].strip()
                assert c["evidence"] in row["source"]
            if row["origin"] == "natural-derived":
                sid = row["provenance"]["source_id"]
                assert sid in sources and row["family_id"] == "external-" + sid
                assert row["provenance"]["locator"].strip()
            else:
                assert row["origin"] == "synthetic" and row["provenance"]["fictional"] is True
        assert sum(r["origin"] == "natural-derived" for r in rows) == stats["derived"]
        assert sum(r["origin"] == "synthetic" for r in rows) == stats["synthetic"]
    assert len(ids) == len(texts) == manifest["records"] == 384
    print("384 records; 8 domains; structural checks passed")

if __name__ == "__main__":
    validate()
