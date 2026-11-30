"""CS01 baseline and diagnostic capture; no weight changes."""
import json, hashlib, platform, time
from pathlib import Path
from collections import Counter
import torch
import transformers
from corpus import cases, LABELS

REVISION="c1899de289a04d12100db370d81485cdf75e47ca"
def sequence(tokenizer, prompt, label):
    # Encode the whole rendered chat including assistant answer; require exact prefix.
    messages=[{"role":"user","content":prompt}]
    rendered=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True,enable_thinking=False)
    prefix=tokenizer.encode(rendered,add_special_tokens=False)
    ids=tokenizer.encode(rendered+label,add_special_tokens=False)
    if ids[:len(prefix)]!=prefix or len(ids)<=len(prefix):
        raise ValueError("Tokenization boundary changed")
    if tokenizer.eos_token_id is None:raise ValueError("EOS missing")
    return prefix,ids+[tokenizer.eos_token_id]

def score(model, prefix, ids, device):
    x=torch.tensor([ids],device=device)
    with torch.inference_mode():
        logits=model(input_ids=x,use_cache=False).logits[0,len(prefix)-1:-1].float()
        target=x[0,len(prefix):]
        lp=torch.log_softmax(logits,dim=-1).gather(1,target[:,None]).squeeze(1)
    return lp.tolist()

def run(model, tokenizer, output_dir, split="discovery"):
    if split not in ("discovery","development","heldout"):raise ValueError("Invalid split")
    if model.training or next(model.parameters()).dtype!=torch.float32:raise ValueError("Require FP32 eval model")
    if model.config.model_type!="qwen3" or model.config.hidden_size!=1024 or model.config.num_hidden_layers!=28:
        raise ValueError("Unexpected architecture")
    revision=getattr(model.config,"_commit_hash",None)
    if revision and revision!=REVISION:raise ValueError("Unexpected revision")
    if any(m._forward_hooks or m._forward_pre_hooks for m in model.modules()):
        raise ValueError("Remove intervention hooks before baseline")
    torch.set_float32_matmul_precision("highest")
    if torch.cuda.is_available():
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
    device=next(model.parameters()).device
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=False)
    rows=cases(split)
    manifest=dict(split=split,expected_revision=REVISION,observed_revision=revision,
        model_config=model.config.to_dict(),device=str(device),dtype=str(next(model.parameters()).dtype),
        python=platform.python_version(),torch=torch.__version__,transformers=transformers.__version__,
        cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(device) if device.type=="cuda" else None,
        matmul_precision=torch.get_float32_matmul_precision(),
        tokenizer=tokenizer.name_or_path,chat_template=tokenizer.chat_template,
        corpus_sha256=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        generation=dict(do_sample=False,num_beams=1,max_new_tokens=16),
        notes="EOS included in sequence likelihood; last-position hidden states; no interventions")
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2,default=str))
    records=[];features=[]
    with (out/"results.jsonl").open("x") as f:
        for c in rows:
            started=time.monotonic()
            scores={};parts={}
            for label in LABELS:
                prefix,ids=sequence(tokenizer,c["prompt"],label)
                lp=score(model,prefix,ids,device)
                scores[label]=sum(lp);parts[label]=dict(ids=ids[len(prefix):],logprobs=lp)
            x=torch.tensor([prefix],device=device)
            with torch.inference_mode():
                if split=="discovery":
                    result=model(input_ids=x,use_cache=False,output_hidden_states=True)
                    features.append(torch.stack([h[0,-1].float().cpu() for h in result.hidden_states]))
                    del result
                generated=model.generate(input_ids=x,attention_mask=torch.ones_like(x),
                     do_sample=False,num_beams=1,max_new_tokens=16,pad_token_id=tokenizer.eos_token_id)
            new_ids=generated[0,len(prefix):].tolist()
            answer=tokenizer.decode(new_ids,skip_special_tokens=True).strip()
            row={**c,"prefix_ids":prefix,"label_parts":parts,"scores":scores,
                 "likelihood_prediction":max(scores,key=scores.get),
                 "margin":scores[c["label"]]-scores[next(l for l in LABELS if l!=c["label"])],
                 "generated_ids":new_ids,"answer":answer,"greedy_prediction":answer if answer in LABELS else "Invalid",
                 "seconds":time.monotonic()-started}
            records.append(row);f.write(json.dumps(row)+"\n");f.flush()
            print(f"{len(records)}/{len(rows)} {c['id']} {row['greedy_prediction']}",flush=True)
    if features:torch.save({"ids":[r["id"] for r in records],"hidden_states":torch.stack(features)},out/"features.pt")
    summary={"count":len(records)}
    for key in ("likelihood_prediction","greedy_prediction"):
        summary[key]={label:dict(count=sum(r["label"]==label for r in records),
            correct=sum(r["label"]==label and r[key]==label for r in records),
            predictions=dict(Counter(r[key] for r in records if r["label"]==label))) for label in LABELS}
        paired={}
        for r in records:paired.setdefault((r["domain"],r["pair"],r["label"]),[]).append(r[key])
        summary[key]["order_agreement"]=sum(len(set(v))==1 and len(v)==2 for v in paired.values())
        summary[key]["order_pairs"]=len(paired)
    (out/"summary.json").write_text(json.dumps(summary,indent=2))
    return summary
