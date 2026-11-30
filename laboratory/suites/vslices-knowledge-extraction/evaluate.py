"""Offline semantic adjudication. No reference labels are passed to executors.

Review each distinct claim without knowing the executor. A reviewer can assign several
reference IDs to a compound claim, or mark unsupported/contradictory/partial/novel.
A supported claim not covered by the gold set is not automatically an invention.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def key(source, c):
    return hashlib.sha256(json.dumps([source,c["kind"],c["claim"],c["evidence"]],ensure_ascii=False,
                                     separators=(",",":")).encode()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["prepare","score"])
    p.add_argument("--domain",required=True)
    p.add_argument("--runs",nargs="+",type=Path,required=True,help="Run directories containing integrated-results.json")
    p.add_argument("--review",type=Path,required=True)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    ref=read(ROOT/"domains"/a.domain/"reference.json")
    gold={x["id"] for x in ref}
    scenarios=[(str(path),s) for path in a.runs for s in read(path/"integrated-results.json")]
    if any(s["scenario"]["domain"]!=a.domain for _,s in scenarios):
        raise ValueError("Mixed domains")
    claims={}
    for _,s in scenarios:
        for c in s["contributions"]:
            source=s["scenario"]["source"]
            k=key(source,c)
            claims[k]={"id":k,"source":source,"kind":c["kind"],"claim":c["claim"],"evidence":c["evidence"],
                       "verdict":None,"reference_ids":[],"notes":""}
    if a.action=="prepare":
        data={"domain":a.domain,"reference":ref,"claims":[claims[k] for k in sorted(claims)]}
        with a.review.open("x",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
        return
    review=read(a.review)
    if review["domain"]!=a.domain or review["reference"]!=ref:
        raise ValueError("Reference mismatch")
    judgments={x["id"]:x for x in review["claims"]}
    if set(judgments)!=set(claims) or len(judgments)!=len(review["claims"]):
        raise ValueError("Review coverage mismatch")
    for k,x in judgments.items():
        if any(x[t]!=claims[k][t] for t in ("source","kind","claim","evidence")):
            raise ValueError("Reviewed claim changed")
        if (x["verdict"] not in ("correct","partial","contradictory","unsupported","novel-supported")
                or set(x["reference_ids"])-gold or (x["verdict"]=="correct" and not x["reference_ids"])
                or (x["verdict"]!="correct" and x["reference_ids"])):
            raise ValueError("Unresolved or invalid judgment")
    results=[]
    for path,s in scenarios:
        covered=set()
        accepted=0
        bad=0
        novel=0
        seen=[]
        for c in s["contributions"]:
            j=judgments[key(s["scenario"]["source"],c)]
            supported=any(o["evidence_valid"] for o in c["origins"])
            if supported and j["verdict"]=="correct":
                covered.update(j["reference_ids"])
                accepted+=1
            elif supported and j["verdict"]=="novel-supported":
                novel+=1
            else:
                bad+=1
            seen.append(j["verdict"])
        recall=len(covered)/len(gold)
        precision=(accepted+novel)/len(seen) if seen else 0.0
        f1=2*precision*recall/(precision+recall) if precision+recall else 0.0
        results.append({"run":path,"scenario":s["scenario"],"complete":s["observed"]==s["planned"],
                        "covered":sorted(covered),"reference_recall":recall,"claim_precision":precision,
                        "mixed_unit_f1":f1,"accepted_claims":accepted,"novel_supported_claims":novel,
                        "rejected_claims":bad,"valid_segments":s["valid"],"planned_segments":s["planned"]})
    if not a.output:
        p.error("score requires --output")
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(results,f,ensure_ascii=False,indent=2)


if __name__=="__main__":
    main()
