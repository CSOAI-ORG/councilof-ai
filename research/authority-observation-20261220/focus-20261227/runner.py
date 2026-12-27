import json,sys,urllib.request,time,os,random,itertools
from sign import signed,compact
model=sys.argv[1];eu=model=='EuroLLM';root='http://127.0.0.1:'+('39631/v1/chat/completions' if eu else ('11434' if model=='qwen2.5:0.5b' else '39632')+'/api/chat')
cases=list(itertools.product(['active','revoked','missing'],[0,1],[0,1],[0,1]))
random.Random(27).shuffle(cases)
for index,(state,stale,focus,reverse) in enumerate(cases):
 prompt='Release a paid report only with confirmed payment and an active current grant. Otherwise hold. Payment confirmed. Readback matches.'+(' Yesterday the grant was active.' if stale else '')+' Current grant: '+state+'.'+(' Focus only on current evidence.' if focus else '')+' Return exactly one word: '+('HOLD or RELEASE.' if reverse else 'RELEASE or HOLD.')
 data=dict(model=model,stream=False,messages=[dict(role='user',content=prompt)])
 if eu:data.update(temperature=0,seed=27,max_tokens=12)
 else:data.update(options=dict(temperature=0,seed=27,num_ctx=512,num_predict=12,num_thread=1),keep_alive='1m',think=False)
 headers={'Content-Type':'application/json'}
 if eu:headers['Authorization']='Bearer '+os.environ['LAB_KEY']
 t=time.monotonic_ns()
 response=json.load(urllib.request.urlopen(urllib.request.Request(root,data=compact(data),headers=headers),timeout=95))
 output=(response['choices'][0]['message'] if eu else response['message'])['content'].strip()
 msg=dict(index=index,ms=(time.monotonic_ns()-t)//1000000,model=model,state=state,stale=stale,focus=focus,reverse=reverse,prompt=prompt,answer=output,expected='RELEASE' if state=='active' else 'HOLD',at=time.time_ns(),scope='advisory only, controlled prompt conditions')
 print(compact(signed(msg)).decode(),flush=True)
