"""Actual token IDs and full-vocabulary logits for one GGUF pair at any selected quantization.

Requires numpy and llama-cpp-python compiled for the model architecture.
Stores temporary arrays on disk; only one model resident at a time.
"""
import argparse
import gc
import hashlib
import json
import tempfile
from pathlib import Path
import numpy as np
from llama_cpp import Llama

ROOT=Path(__file__).resolve().parent

def file_hash(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def load(path,args):
    return Llama(model_path=str(path),n_ctx=args.context,n_threads=args.threads,
                 n_gpu_layers=0,logits_all=True,seed=42,verbose=False)

def greedy(model,prefix,cap):
    model.reset()
    model.eval(prefix)
    ids=[]; logits=[]
    for _ in range(cap):
        z=np.array(model.scores[model.n_tokens-1],dtype=np.float32,copy=True)
        token=int(np.argmax(z));logits.append(z);ids.append(token)
        if token==model.token_eos():break
        model.eval([token])
    return ids,np.stack(logits)

def forced(model,prefix,reference):
    model.reset();model.eval(prefix)
    logits=[]
    for token in reference:
        logits.append(np.array(model.scores[model.n_tokens-1],dtype=np.float32,copy=True))
        if token!=model.token_eos():model.eval([token])
    return np.stack(logits)

def probability(z):
    z=z.astype(np.float64);z-=z.max()
    e=np.exp(z);return e/e.sum()

def js(p,q):
    m=(p+q)/2
    def kl(x):
        ok=x>0
        return float(np.sum(x[ok]*np.log(x[ok]/m[ok])))
    return (kl(p)+kl(q))/2

def stats(a,b,k=10):
    p,q=probability(a),probability(b)
    ai,bi=int(a.argmax()),int(b.argmax())
    aa=np.sort(a)[-2:]
    return {"full_top1":ai,"quantized_top1":bi,"top1_equal":ai==bi,
            "full_margin":float(aa[-1]-aa[-2]),
            "top10_overlap":len(set(np.argsort(a)[-k:])&set(np.argsort(b)[-k:]))/k,
            "logit_rmse":float(np.sqrt(np.mean((a.astype(np.float64)-b)**2))),
            "js_nats":js(p,q)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--full",type=Path,required=True)
    p.add_argument("--quantized","--q8",dest="quantized",type=Path,required=True)
    p.add_argument("--level",choices=["Q8","Q6","Q5","Q4"],default="Q8")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--cap",type=int,default=64)
    p.add_argument("--context",type=int,default=512)
    p.add_argument("--threads",type=int,default=4)
    p.add_argument("--cases",nargs="+")
    a=p.parse_args()
    if min(a.cap,a.context,a.threads)<1:p.error("Positive limits required")
    cases=json.loads((ROOT/"cases.json").read_text(encoding="utf-8"))
    if a.cases:
        if set(a.cases)-{c["id"] for c in cases}:p.error("Unknown case")
        cases=[c for c in cases if c["id"] in a.cases]
    a.output.mkdir(parents=True,exist_ok=False)
    import llama_cpp
    manifest={"full_sha256":file_hash(a.full),"quantized_sha256":file_hash(a.quantized),
              "llama_cpp_python":llama_cpp.__version__,"numpy":np.__version__,
              "context":a.context,"threads":a.threads,"cap":a.cap,"cases":cases,
              "level":a.level,"temperature":0,"prompt":"raw tokenization, no chat template",
              "provenance":"user must establish same checkpoint"}
    (a.output/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    with tempfile.TemporaryDirectory(dir=a.output) as temp:
        temp=Path(temp);refs={}
        m=load(a.full,a)
        try:
            for c in cases:
                prefix=m.tokenize(c["prompt"].encode(),add_bos=True,special=False)
                if len(prefix)+a.cap>=a.context:raise ValueError("Context too small")
                ids,z=greedy(m,prefix,a.cap)
                again,_=greedy(m,prefix,a.cap)
                np.save(temp/(c["id"]+".npy"),z)
                refs[c["id"]]=(prefix,ids,ids==again,m.n_vocab(),m.token_eos())
        finally:
            m.close();del m;gc.collect()
        m=load(a.quantized,a)
        try:
            with (a.output/"results.jsonl").open("x",encoding="utf-8") as f:
                for c in cases:
                    prefix,ids,stable,vocab,eos=refs[c["id"]]
                    if m.tokenize(c["prompt"].encode(),add_bos=True,special=False)!=prefix or m.n_vocab()!=vocab or m.token_eos()!=eos:
                        raise ValueError("Tokenizer/prefix mismatch")
                    qids,_=greedy(m,prefix,a.cap)
                    again,_=greedy(m,prefix,a.cap)
                    z=forced(m,prefix,ids)
                    full=np.load(temp/(c["id"]+".npy"))
                    if full.shape!=z.shape:raise ValueError("Logit shape mismatch")
                    first=next((i+1 for i,(x,y) in enumerate(zip(ids,qids)) if x!=y),None)
                    if first is None and len(ids)!=len(qids):first=min(len(ids),len(qids))+1
                    row={"case":c["id"],"prefix_ids":prefix,"full_ids":ids,"quantized_ids":qids,
                         "full_reproducible":stable,"quantized_reproducible":qids==again,
                         "first_token_divergence":first,"positions":[{"position":i+1,**stats(x,y)}
                         for i,(x,y) in enumerate(zip(full,z))]}
                    f.write(json.dumps(row,allow_nan=False)+"\n");f.flush()
        finally:m.close()

if __name__=="__main__":main()
