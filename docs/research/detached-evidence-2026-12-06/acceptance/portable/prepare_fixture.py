import argparse,base64,json,pathlib,collections
p=argparse.ArgumentParser();p.add_argument('corpus',type=pathlib.Path);a=p.parse_args();root=a.corpus
cat=json.loads((root/'catalog.json').read_bytes());groups=collections.defaultdict(list)
for r in cat:groups[r['batch']].append(r)
chosen=[]
for group in groups.values():
 for i in sorted({0,len(group)//2,len(group)-1}):chosen.append(group[i])
largest=max(cat,key=lambda r:r['length'])
if largest['id'] not in {r['id'] for r in chosen}:chosen.append(largest)
samples=[{'id':r['id'],'digest':r['digest'],'length':r['length'],'envelope_hex':(root/'envelopes'/(r['id']+'.mcd')).read_bytes().hex(),'body_b64':base64.b64encode((root/'objects'/(r['digest']+'.json')).read_bytes()).decode()} for r in chosen]
f={n:base64.b64encode((root/n).read_bytes()).decode() for n in ['index.json','index.signed.json','prior-index.json','prior-index.signed.json']};f['samples']=samples
with pathlib.Path('fixture.mjs').open('x') as fp:fp.write('export default '+json.dumps(f,separators=(',',':'))+';\n')
