"""Greedy short-generation fidelity benchmark with Ollama; stdlib only."""
import argparse
import hashlib
import json
import os
import platform
import time
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from collections import defaultdict
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parent
ORIGIN="http://127.0.0.1:11434"
PAIRS={
    "2b":("qwen3.5:2b-q8_0","qwen3.5:2b-bf16"),
    "0.8b":("qwen3.5:0.8b-q8_0","qwen3.5:0.8b-bf16"),
    "0.6b":("qwen3:0.6b-q8_0","qwen3:0.6b-fp16"),
}
CAPS=(1,2,4,8,16,32,64)
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise RuntimeError("Redirect forbidden")
OPENER=build_opener(ProxyHandler({}),NoRedirect())

def canonical(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()

def api(path,body=None,timeout=120):
    req=Request(ORIGIN+path,data=None if body is None else canonical(body).encode(),
                headers={"Content-Type":"application/json"})
    with OPENER.open(req,timeout=timeout) as r:
        return json.loads(r.read())

def metadata(tags):
    if api("/api/status").get("cloud",{}).get("disabled") is not True:
        raise ValueError("Start Ollama with OLLAMA_NO_CLOUD=1")
    installed={m["name"]:m for m in api("/api/tags")["models"]}
    out={}
    for tag in tags:
        m=installed.get(tag)
        if not m or not m.get("digest") or m.get("remote_model") or m.get("remote_host") or m.get("size",0)<=0:
            raise ValueError("Missing/nonlocal model: "+tag)
        show=api("/api/show",{"model":tag})
        if show.get("remote_model") or show.get("remote_host"):
            raise ValueError("Remote model")
        out[tag]={"tag":m,"show":show}
    return out

def plan(cases,sizes,caps,repetitions):
    # Block by model variant to avoid repeated weight swaps; identical case order.
    return [{"size":size,"precision":precision,"model":tag,"case":c["id"],"cap":cap,"repeat":repeat}
            for size in sizes for precision,tag in zip(("Q8","Full"),PAIRS[size])
            for repeat in range(repetitions) for c in cases for cap in caps]

def first_diff(a,b):
    for i,(x,y) in enumerate(zip(a,b)):
        if x!=y:return i+1
    return min(len(a),len(b))+1 if len(a)!=len(b) else None

def compare(a,b):
    if a.get("error") or b.get("error"):return None
    x,y=a["text"],b["text"]
    # Legacy /api/generate context includes prompt plus generated token IDs.
    # Only compare generated suffix if both counts/context are present and the
    # context contains an independently matching prompt prefix within the pair.
    ax,by=a.get("tokens"),b.get("tokens")
    verified=(ax is not None and by is not None and a.get("prompt_ids")==b.get("prompt_ids"))
    return {"text_equal":x==y,"first_character_divergence":first_diff(x,y),
            "token_ids_comparable":verified,
            "token_equal":ax==by if verified else None,
            "first_token_divergence":first_diff(ax,by) if verified else None}

def summarize(rows):
    groups=defaultdict(dict)
    for r in rows:
        t=r["trial"]; groups[t["size"],t["case"],t["cap"]][t["precision"],t["repeat"]]=r
    pairs=[]; controls=[]
    for (size,case,cap),g in groups.items():
        for rep in sorted({r for _,r in g}):
            if ("Q8",rep) in g and ("Full",rep) in g:
                pairs.append({"size":size,"case":case,"cap":cap,"repeat":rep,
                              "comparison":compare(g["Q8",rep],g["Full",rep])})
        for precision in ("Q8","Full"):
            if (precision,0) in g:
                for rep in sorted(r for p,r in g if p==precision and r!=0):
                    controls.append({"size":size,"case":case,"cap":cap,"precision":precision,
                                     "repeat":rep,"comparison":compare(g[precision,0],g[precision,rep])})
    return {"observed":len(rows),"errors":sum(bool(r.get("error")) for r in rows),
            "paired":pairs,"self_controls":controls}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sizes",nargs="+",choices=tuple(PAIRS),default=list(PAIRS))
    p.add_argument("--caps",nargs="+",type=int,choices=CAPS,default=list(CAPS))
    p.add_argument("--repetitions",type=int,default=3)
    p.add_argument("--cases",nargs="+")
    p.add_argument("--context",type=int,default=4096)
    p.add_argument("--output",type=Path)
    p.add_argument("--plan",action="store_true")
    a=p.parse_args()
    if a.repetitions<2 or a.context<256 or len(set(a.sizes))!=len(a.sizes) or len(set(a.caps))!=len(a.caps):
        p.error("Need >=2 repeats, valid context and unique dimensions")
    cases=json.loads((ROOT/"cases.json").read_text(encoding="utf-8"))
    if a.cases:
        if set(a.cases)-{c["id"] for c in cases}:p.error("Unknown case")
        cases=[c for c in cases if c["id"] in a.cases]
    trials=plan(cases,a.sizes,a.caps,a.repetitions)
    print(f"{len(trials)} calls",flush=True)
    if a.plan:return
    tags=list(dict.fromkeys(t["model"] for t in trials))
    models=metadata(tags)
    out=a.output or Path("results/quantization-fidelity")/datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True,exist_ok=False)
    options={"temperature":0,"seed":42,"num_ctx":a.context,"top_k":1,"top_p":1.0,
             "repeat_penalty":1.0,"min_p":0.0}
    manifest={"format":"quantization-fidelity-ollama-v1","cases":cases,"trials":trials,
              "models":models,"options":options,"ollama_version":api("/api/version"),
              "host":platform.platform(),"cpu_count":os.cpu_count(),
              "runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "notes":"raw completion; context token IDs best effort, not logits"}
    (out/"manifest.json").write_text(canonical(manifest)+"\n",encoding="utf-8")
    byid={c["id"]:c for c in cases}
    rows=[]
    try:
        with (out/"results.jsonl").open("x",encoding="utf-8") as f:
            for t in trials:
                prompt=byid[t["case"]]["prompt"]
                started=time.monotonic()
                row={"trial":t,"error":None,"manifest_sha256":digest(manifest)}
                try:
                    r=api("/api/generate",{"model":t["model"],"prompt":prompt,"raw":False,
                          "stream":False,"think":False,"keep_alive":"30m",
                          "options":{**options,"num_predict":t["cap"]}},timeout=300)
                    if r.get("model")!=t["model"]:raise ValueError("Model mismatch")
                    if r.get("done_reason") not in ("stop","length"):raise ValueError("Unexpected completion status")
                    row.update(text=r.get("response",""),provider=r,tokens=None,prompt_ids=None)
                    # Do not infer token identities from streamed text chunks or eval_count.
                    # Ollama context semantics can include template and re-tokenized output;
                    # keep raw context for later inspection, not a claimed verified token trace.
                except Exception as exc:
                    row["error"]=type(exc).__name__
                row["seconds"]=time.monotonic()-started
                f.write(canonical(row)+"\n");f.flush();os.fsync(f.fileno())
                rows.append(row)
                print(f"{len(rows)}/{len(trials)} {t['model']} {t['case']} cap={t['cap']} error={row['error']}",flush=True)
                if row["error"]:break
    finally:
        (out/"summary.json").write_text(json.dumps(summarize(rows),indent=2,ensure_ascii=False),encoding="utf-8")
        print(out,flush=True)

if __name__=="__main__":main()
