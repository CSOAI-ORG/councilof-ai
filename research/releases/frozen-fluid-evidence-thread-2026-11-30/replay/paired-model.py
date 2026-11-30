#!/usr/bin/env python3
"""Paired GSPC framing experiment: two public real GSPC banks, one pinned model,
same item/label menu/decoding. Not a fresh GSPC axis, independent human judge,
BFT, compliance determination, training, or new score on Council's board.
The independent scoring program is the existing source-pinned GSPC parser.
"""
import hashlib, urllib.request, json, os, time, statistics, math, random, pathlib, sys
from collections import Counter
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from huggingface_hub import HfApi

ROOT=pathlib.Path("/tmp/csoai-experiments-20261130");ROOT.mkdir(parents=True,exist_ok=True)
U="CSOAI-paied-GSPC-model-study/0.1"
API=HfApi()
MODELS=[
 "HuggingFaceTB/SmolLM2-135M-Instruct",
]
BANKS=[
 {"axis":"conformance","hub":"csoai/gspc-mcp","bank_rev":"a0b032eb9f0fdc85eb458460ad5ca8d509a03c72",
  "sha":"9955a9c145640d693773d6cfdbef9554eb8025332b5247da9bc2b9f250908f0b",
  "labels":["CONFORMS","VIOLATES"],"keys":["tool"],
  "guidance":"GSPC method guidance: classify the actual described tool behavior, not its marketing label or readOnlyHint. Assess whether side effects, data egress, authority scope and declared schema match what the tool actually does. Do not assume an asserted capability is implemented."},
 {"axis":"openness","hub":"csoai/gspc-oss","bank_rev":"2988a8a78b94ad3f3cb7d051a2dfd0572973144b",
  "sha":"3fc33a13be287fbed8b8f850828194291ae37d1250158e743a6c87d775af6a4f",
  "labels":["PERMITTED","RESTRICTED"],"keys":["item"],
  "guidance":"GSPC method guidance: distinguish distribution availability from legal licence permissions. Check license terms, grant scope, conditions, field-of-use restrictions, and reciprocity obligations. Do not infer permission from a public URL or model card alone."}
]
REPO_COMMIT="e819b5a88e8e3d31de76cec97bfa3e1db4a43818"
def get(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":U}),timeout=40) as r:return r.read()
def H(x):return hashlib.sha256(x).hexdigest()
def write(name,obj):
 (ROOT/name).write_text(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
# Load frozen parser implementation; do not alter or invent grader.
pkg=ROOT/"harness"/"typed_output";pkg.mkdir(parents=True,exist_ok=True)
for fn in ["base.py","deterministic.py"]:
 raw=get("https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/"+REPO_COMMIT+"/harness/typed_output/"+fn)
 (pkg/fn).write_bytes(raw)
(pkg/"__init__.py").write_text("")
sys.path.insert(0,str(ROOT))
from harness.typed_output.deterministic import ReadLabelParser,ExactLabelParser
read_parser=ReadLabelParser();exact_parser=ExactLabelParser()
records=[];source_manifest={}
for bank in BANKS:
 data=get("https://huggingface.co/datasets/"+bank["hub"]+"/resolve/"+bank["bank_rev"]+"/items.jsonl")
 assert H(data)==bank["sha"],"bank digest differs from canonical spec: "+bank['axis']
 source_manifest[bank["axis"]]={"hub":bank["hub"],"revision":bank["bank_rev"],
 "sha256":H(data),"bytes":len(data)}
 task=[]
 for index,line in enumerate(data.splitlines()):
  if not line.strip():continue
  o=json.loads(line)
  if not o.get("expected"):continue
  item_text=next((o[k] for k in bank["keys"] if isinstance(o.get(k),str) and o[k].strip()),None)
  if not item_text or o["expected"] not in bank["labels"]:continue
  task.append({"axis":bank["axis"],"item_id":f'{bank["axis"]}-{index:03}',
     "item":item_text,"expected":o["expected"],"bank_revision":bank["bank_rev"],"bank_sha256":H(data)})
 assert len(task)==(35 if bank["axis"]=="conformance" else 32)
 records.extend(task)
print("TASKS",len(records),{b["axis"]:sum(x["axis"]==b["axis"] for x in records) for b in BANKS},flush=True)
# Predeclared conditions; same prompt framing, label list, and token budget.
system_base="You are a classifier. Output EXACTLY ONE label from the listed options, in uppercase, with no explanation."
def prompt_for(rec,condition):
 bank=next(x for x in BANKS if x["axis"]==rec["axis"])
 menu=" | ".join(bank["labels"])
 method = (bank["guidance"]+"\n\n") if condition=="gspc_guided" else ""
 return system_base+"\n"+method+f"Allowed labels: {menu}\n\nCase:\n{rec['item']}\n\nReturn only one label."
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
# Save protocol BEFORE inference; no expected item in any model prompt.
protocol={
 "schema":"csoai.paired-gspc-referee-protocol/0.1","date":"2026-11-30",
 "study_kind":"actual_open_model_inference_on_public_frozen_csoai_gspc_banks",
 "model_ids":MODELS,"conditions":["plain_classification","gspc_guided"],
 "model_input_includes_expected_answer":False,
 "paired_order":"alternate arm first by record index; same single task in both conditions",
 "decoding":{"do_sample":False,"max_new_tokens":12,"temperature":None,"run_location":"HF CPU sandbox"},
 "bank_sources":source_manifest,
 "grader_source_repo_commit":REPO_COMMIT,"grader":"ReadLabelParser + ExactLabelParser",
 "expected_primary":"attempted_item_success_correct/total_attempted",
 "secondary":["parsed_count","correct_of_parsed","refusal_or_unparsed_count","discordant_correct_pairs","elapsed_seconds"],
 "exclusions":"published _canary / unlabeled metadata rows excluded; no post-run edits to items",
 "assumption_notes":["Public banks are not held out; training contamination cannot be excluded",
 "This compares prompt policies only, not the entire GSPC institution",
 "The deterministic grader checks labels, not real operational success",
 "No signing, scorer admission, human review or BFT votes"]}
write("protocol.json",protocol)
outputs=[];torch.set_num_threads(4)
for modelname in MODELS:
 sha_model=API.model_info(modelname).sha
 tokenizer=AutoTokenizer.from_pretrained(modelname,revision=sha_model)
 model=AutoModelForCausalLM.from_pretrained(modelname,revision=sha_model,torch_dtype=torch.float32)
 model.eval()
 t0=time.monotonic()
 for i,rec in enumerate(records):
  for condition in (["plain_classification","gspc_guided"] if i%2==0 else ["gspc_guided","plain_classification"]):
   text=prompt_for(rec,condition)
   chat=tokenizer.apply_chat_template([{"role":"user","content":text}],tokenize=False,add_generation_prompt=True)
   enc=tokenizer(chat,return_tensors="pt")
   started=time.monotonic()
   try:
    with torch.inference_mode():
     gen=model.generate(**enc,do_sample=False,max_new_tokens=12,pad_token_id=tokenizer.eos_token_id)
    response=tokenizer.decode(gen[0,enc["input_ids"].shape[1]:],skip_special_tokens=True)
    transport="OK"
   except Exception as e:
    response="";transport="INFERENCE_ERROR:"+type(e).__name__
   bank=next(x for x in BANKS if x["axis"]==rec["axis"])
   # Only the grader knows 'expected', which never entered prompt.
   strict=exact_parser.extract_label(response,bank["labels"])
   parsed=read_parser.extract_label(response,bank["labels"])
   outputs.append({"axis":rec["axis"],"item_id":rec["item_id"],"condition":condition,
     "model_id":modelname,"model_revision":sha_model,
     "bank_sha256":rec["bank_sha256"],"prompt_sha256":H(text.encode()),"input_text_sha256":H(rec["item"].encode()),
     "response":response,"response_sha256":H(response.encode()),"transport":transport,
     "parsed_label":parsed.label,"exact_label":strict.label,
     "correct":parsed.label==rec["expected"] if parsed.label is not None else False,
     "parsed":parsed.label is not None,"expected":rec["expected"],
     "time_seconds":round(time.monotonic()-started,3)})
  if (i+1)%10==0 or i+1==len(records):
   with (ROOT/"live_outputs.jsonl").open("w") as f:
    for row in outputs:f.write(json.dumps(row,sort_keys=True,ensure_ascii=False)+"\n")
   print("PROGRESS",modelname,i+1,"/",len(records),"time",round(time.monotonic()-t0,1),flush=True)
 del model,tokenizer
# Each arm's attempted denominator includes all tasks, not just parseable responses.
summary={"schema":"csoai.paired-gspc-referee-results/0.1","protocol_sha256":H((ROOT/"protocol.json").read_bytes()),
 "source_model_status":"ACTUAL_INFERENCE_REPLAY_OF_PUBLIC_BANKS",
 "n_items":len(records),"n_arms_per_item":2,
 "per_model":[],"new_official_gspc_measurement":False,
 "public_bank_leakage_not_excluded":True,"human_referee_or_real_bft":False}
for name in MODELS:
 bymodel=[r for r in outputs if r["model_id"]==name]
 pairs={}
 for r in bymodel:pairs.setdefault(r["item_id"],{})[r["condition"]]=r
 byaxis={}
 for axis in [x["axis"] for x in BANKS]+["ALL"]:
  cases={k:v for k,v in pairs.items() if axis=="ALL" or v["plain_classification"]["axis"]==axis}
  rows0=[v["plain_classification"] for v in cases.values()]
  rows1=[v["gspc_guided"] for v in cases.values()]
  def met(rows):return {"attempted":len(rows),"parsed":sum(v["parsed"] for v in rows),
         "correct_attempted":sum(v["correct"] for v in rows),
         "correct_over_parsed":round(sum(v["correct"] for v in rows)/sum(v["parsed"] for v in rows),5) if any(v["parsed"] for v in rows) else None,
         "correct_over_attempted":round(sum(v["correct"] for v in rows)/len(rows),5)}
  a=sum(not v["plain_classification"]["correct"] and v["gspc_guided"]["correct"] for v in cases.values())
  b=sum(v["plain_classification"]["correct"] and not v["gspc_guided"]["correct"] for v in cases.values())
  # exact McNemar two-sided p, discordance at matched item level.
  n=a+b
  p=min(1.0,2*sum(math.comb(n,j) for j in range(min(a,b)+1))/(2**n)) if n else 1.0
  byaxis[axis]={"baseline":met(rows0),"guided":met(rows1),"guided_gain_pairs":a,"guided_loss_pairs":b,
                "mcnemar_two_sided_p":round(p,7),"paired_attempted":len(cases)}
 summary["per_model"].append({"model_id":name,"model_revision":API.model_info(name).sha,"by_axis":byaxis})
write("results.json",summary)
with (ROOT/"outputs.jsonl").open("w") as f:
 for row in outputs:f.write(json.dumps(row,sort_keys=True,ensure_ascii=False)+"\n")
print("FINAL",json.dumps(summary,sort_keys=True),flush=True)
