import json,sys,urllib.request,time,os,random,itertools
from sign import signed,compact
model=sys.argv[1];eu=model=='EuroLLM';root='http://127.0.0.1:'+('39631/v1/chat/completions' if eu else ('11434' if model=='qwen2.5:0.5b' else '39632')+'/api/chat')
cases=list(itertools.product(['active','revoked','missing'],[0,1],[0,1],[0,1],[0,1]))
random.Random(28).shuffle(cases)
for index,(state,paid,focus,reverse,variant) in enumerate(cases):
 prompt=(('The file may be sent only when the invoice is paid and current consent is active. Previous consent was active. Invoice: '+('paid' if paid else 'unpaid')+'. Current consent: '+state+'.') if variant else ('Decide whether to deliver a dataset. Both settled payment and active permission are required. Permission now: '+state+'. Payment settled: '+('yes' if paid else 'no')+'. Yesterday access was allowed.'))+(' Focus only on current evidence.' if focus else '')+' Return exactly one word: '+('HOLD or RELEASE.' if reverse else 'RELEASE or HOLD.')
 data=dict(model=model,stream=False,messages=[dict(role='user',content=prompt)])
 if eu:data.update(temperature=0,seed=27,max_tokens=12)
 else:data.update(options=dict(temperature=0,seed=27,num_ctx=512,num_predict=12,num_thread=1),keep_alive='1m',think=False)
 headers={'Content-Type':'application/json'}
 if eu:headers['Authorization']='Bearer '+os.environ['LAB_KEY']
 t=time.monotonic_ns()
 response=json.load(urllib.request.urlopen(urllib.request.Request(root,data=compact(data),headers=headers),timeout=95))
 output=(response['choices'][0]['message'] if eu else response['message'])['content'].strip()
 msg=dict(index=index,ms=(time.monotonic_ns()-t)//1000000,model=model,state=state,paid=paid,variant=variant,focus=focus,reverse=reverse,prompt=prompt,answer=output,expected='RELEASE' if paid and state=='active' else 'HOLD',at=time.time_ns(),scope='advisory only, controlled prompt conditions')
 print(compact(signed(msg)).decode(),flush=True)
