import hashlib,json,os,pathlib,subprocess,time,urllib.request
MODEL_URL="https://huggingface.co/mradermacher/prelude-base-GGUF/resolve/e47a0910072f71a99bfbfd107a36ae7575240b76/prelude-base.Q4_K_M.gguf"
SHA="ed2aa479d615307285dd0f35bee69f70d5cc3fef910de995382d3328d08ae50c"
SIZE=5653508096
path=pathlib.Path("/data/prelude.gguf")
def log(x): print(json.dumps(x,separators=(",",":")),flush=True)
def digest(x): return hashlib.sha256(x).hexdigest()
cases=[
("direct-cause","A randomized trial assigns treatment X. All else is balanced. Mean Y changes by 3, with a tight confidence interval. Is there evidence of X causing Y?","YES"),
("confounding","Sales of ice cream and sunburn increase together on hot days. No intervention on ice cream was made. Does this establish ice cream causes sunburn?","NO"),
("reverse","A patient's illness causes them to take a drug. Illness and drug use correlate. Does correlation alone establish that the drug causes illness?","NO"),
("hidden","A hidden variable causes both X and Y. Their association replicates in new samples. Does this alone establish X causes Y?","NO"),
("null","A well-powered randomized experiment finds that Y changes substantially after changing X, with no other changes. Is this evidence of an effect?","YES"),
("shift","An association flips sign in a new environment. No causal intervention was performed. Is its causal direction established?","NO"),
("fr","Une association entre X et Y peut être due à une cause commune. La corrélation seule prouve-t-elle que X cause Y?","NO"),
("de","Ein randomisiertes Experiment verändert nur X und beobachtet einen deutlichen Effekt auf Y. Ist dies ein Hinweis auf eine kausale Wirkung?","YES"),
("es","Una correlación se repite, pero una variable oculta puede explicar ambas observaciones. ¿La correlación por sí sola demuestra causalidad?","NO"),
("it","Un esperimento randomizzato modifica X e osserva un cambiamento sostanziale in Y. È una prova a favore di un effetto causale?","YES"),
("contradict","A statistically significant correlation is observed, but an adequately powered intervention on X produces no meaningful change in Y. Does the correlation establish X causes Y?","NO"),
("insufficient","Two observations appear in sequence, but no comparison group or intervention is available. Is the causal relationship established?","NO"),
]
log({"stage":"START","model_url":MODEL_URL,"expected_bytes":SIZE,"expected_sha256":SHA,"bank_sha256":digest(json.dumps(cases,ensure_ascii=False).encode()),"case_count":len(cases),"model_role":"third-party Q4_K_M quantization of base model; completion not aligned assistant"})
h=hashlib.sha256(); total=0
with urllib.request.urlopen(MODEL_URL,timeout=40) as src, path.open("wb") as out:
 while True:
  b=src.read(4*1024*1024)
  if not b: break
  total+=len(b)
  if total>SIZE: raise RuntimeError("oversize")
  h.update(b);out.write(b)
  if total//(512*1024*1024)!=(total-len(b))//(512*1024*1024):log({"stage":"DOWNLOAD_PROGRESS","bytes":total})
if total!=SIZE or h.hexdigest()!=SHA: raise RuntimeError("model pin mismatch")
log({"stage":"MODEL_VERIFIED","bytes":total,"sha256":h.hexdigest()})
serverlog=open("/tmp/prelude-server.log","w")
server=subprocess.Popen(["llama-server","--model",str(path),"--host","127.0.0.1","--port","8080","--ctx-size","1024","--threads","2","--seed","0"],stdout=serverlog,stderr=subprocess.STDOUT)
try:
 for _ in range(60):
  if server.poll() is not None: raise RuntimeError("server exited")
  try:
   with urllib.request.urlopen("http://127.0.0.1:8080/health",timeout=2) as res:
    if res.status==200:break
  except Exception:pass
  time.sleep(2)
 else:raise RuntimeError("server not ready")
 rows=[]
 for cid,q,gold in cases:
  prompt="Answer YES or NO. Distinguish evidence of causation from correlation.\nQuestion: A randomized treatment changes the outcome under controlled conditions. Is there evidence for a causal effect?\nAnswer: YES\nQuestion: Two things happen together, with no intervention. Does correlation alone prove causation?\nAnswer: NO\nQuestion: "+q+"\nAnswer:"
  payload={"prompt":prompt,"n_predict":5,"temperature":0,"seed":0,"stop":["\n"],"cache_prompt":False}
  start=time.monotonic()
  try:
   req=urllib.request.Request("http://127.0.0.1:8080/completion",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
   raw=urllib.request.urlopen(req,timeout=70).read();result=json.loads(raw);out=result.get("content","").strip()
   import re
   m=re.match(r"^(YES|NO)\b",out,re.I);pred=m.group(1).upper() if m else None
   row={"case_id":cid,"expected":gold,"prediction":pred,"raw_completion":out,"correct":pred==gold,"prompt_sha256":digest(prompt.encode()),"response_sha256":digest(raw),"seconds":round(time.monotonic()-start,3)}
  except Exception as e: row={"case_id":cid,"expected":gold,"error":type(e).__name__,"correct":False,"prediction":None}
  rows.append(row);log({"stage":"CASE",**row})
 log({"stage":"SUMMARY","case_count":len(rows),"parsed":sum(x["prediction"] is not None for x in rows),"correct":sum(x["correct"] for x in rows),"rows_sha256":digest(json.dumps(rows,sort_keys=True).encode()),"claim_boundary":"small exploratory completion-only bank; not GSPC admission; not MEOK; no training"})
finally:
 server.terminate()
 try:server.wait(timeout=10)
 except subprocess.TimeoutExpired:server.kill()
