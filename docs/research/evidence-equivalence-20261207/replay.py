import os,hashlib,json,pathlib,subprocess,time,urllib.request,platform,re
h=lambda b:hashlib.sha256(b).hexdigest()
def emit(x):print(json.dumps(x,ensure_ascii=True,separators=(",",":")),flush=True)
bankraw=pathlib.Path("/research/bank.json").read_bytes()
bank=json.loads(bankraw)
model=pathlib.Path(os.environ["MODEL_PATH"])
sha=os.environ["MODEL_SHA"]
d=hashlib.sha256()
with model.open("rb") as f:
 for b in iter(lambda:f.read(8*1024*1024),b""):d.update(b)
assert d.hexdigest()==sha,"weight hash mismatch"
version=subprocess.run(["llama-server","--version"],capture_output=True,text=True)
emit({"stage":"START","realm":"OBSERVED","model":os.environ["MODEL_NAME"],"model_revision":os.environ["MODEL_REVISION"],"model_sha256":sha,"model_bytes":model.stat().st_size,"bank_sha256":h(bankraw),"method_sha256":h(pathlib.Path(__file__).read_bytes()),"runtime_version":(version.stdout+version.stderr).strip(),"arch":platform.machine(),"image":os.environ["IMAGE"],"case_count":len(bank),"conditions":{"greedy":[0,0,0],"sampled":[41,42]},"scope":"actual public RFC excerpts; small authored extraction tasks; open summary ungraded; not hidden reasoning"})
with open("/tmp/server.log","w") as log:
 s=subprocess.Popen(["llama-server","--model",str(model),"--host","127.0.0.1","--port","8080","--ctx-size","1024","--threads","2","--parallel","1","--seed","0"],stdout=log,stderr=subprocess.STDOUT)
 try:
  for _ in range(90):
   if s.poll() is not None:raise RuntimeError("server exited")
   try:
    if urllib.request.urlopen("http://127.0.0.1:8080/health",timeout=2).status==200:break
   except Exception:pass
   time.sleep(2)
  else:raise RuntimeError("server not ready")
  rows=[]
  for c in bank:
   runs=[("greedy",i,0,0) for i in range(3)]
   if c["expected"] is None:runs += [("sampled",i,.7,seed) for i,seed in enumerate([41,42])]
   for condition,i,temp,seed in runs:
    payload={"prompt":c["prompt"],"n_predict":3 if c["expected"] else 16,"temperature":temp,"seed":seed,"stop":["\n"],"cache_prompt":False,"n_probs":5}
    reqbody=json.dumps(payload,ensure_ascii=True,separators=(",",":")).encode()
    row={"stage":"OBSERVATION","case_id":c["case_id"],"condition":condition,"repeat":i,"expected":c["expected"],"request":payload,"request_sha256":h(reqbody),"source_sha256":c["source_sha256"]}
    started=time.monotonic()
    try:
     req=urllib.request.Request("http://127.0.0.1:8080/completion",data=reqbody,headers={"Content-Type":"application/json"})
     raw=urllib.request.urlopen(req,timeout=90).read();result=json.loads(raw);out=result.get("content",""); assert isinstance(out,str)
     m=re.match(r"^\s*([AB])\b",out)
     row.update(raw_response=raw.decode(),response_sha256=h(raw),completion=out,completion_sha256=h(out.encode()),choice=m.group(1) if m else None,probability_trace_present=bool(result.get("completion_probabilities")),seconds=round(time.monotonic()-started,3))
     row["correct"]=(row["choice"]==c["expected"]) if c["expected"] is not None else None
    except Exception as e:row.update(error=type(e).__name__,detail=str(e)[:200],correct=False if c["expected"] else None)
    rows.append(row);emit(row)
  summary=[]
  for c in bank:
   g=[r for r in rows if r["case_id"]==c["case_id"] and r["condition"]=="greedy"]
   sam=[r for r in rows if r["case_id"]==c["case_id"] and r["condition"]=="sampled"]
   summary.append(dict(case_id=c["case_id"],attempted=len(g),received=sum("completion" in r for r in g),unique_greedy_completions=len({r["completion_sha256"] for r in g if "completion_sha256" in r}),unique_greedy_response_bytes=len({r["response_sha256"] for r in g if "response_sha256" in r}),correct=sum(r["correct"] is True for r in g) if c["expected"] else None,sampled_unique=len({r["completion_sha256"] for r in sam if "completion_sha256" in r})))
  emit({"stage":"SUMMARY","observations":len(rows),"received":sum("completion" in r for r in rows),"probability_traces":sum(r.get("probability_trace_present",False) for r in rows),"cases":summary,"claim_boundary":"Observed model completions; no model training, internal activations, universal determinism or independent acceptance."})
 finally:
  s.terminate()
  try:s.wait(timeout=10)
  except subprocess.TimeoutExpired:s.kill()
