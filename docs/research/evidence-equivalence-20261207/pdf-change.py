import pathlib,hashlib,re,subprocess,json
p=pathlib.Path('.')
h=lambda b:hashlib.sha256(b).hexdigest()
sources=[
('draft','https://airc.nist.gov/docs/NIST.AI.600-1.GenAI-Profile.ipd.pdf','ddb7a400c1c03fe4430e34e5a827d0c3699ebea5cb39d6664df9ff83fd6726ee'),
('final','https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf','6e73620ab6b64e90ef2c04bf0e0d6246185a2f4b1b13cab0df494496cff89b6a')]
pat=re.compile(r'(?m)^\s*((?:GV|MP|MS|MG)-\d+\.\d+-\d{3})(?=\s|$)')
maps={}; meta=[]
for name,url,digest in sources:
 pdf=p/f'nist-{name}.pdf'; assert h(pdf.read_bytes())==digest
 b=subprocess.check_output(['pdftotext','-layout',str(pdf),'-'])
 pages=b.decode().split('\f')
 loc={}
 for i,t in enumerate(pages,1):
  for m in pat.finditer(t):loc.setdefault(m.group(1),[]).append(i)
 maps[name]=loc
 meta.append({'version':name,'url':url,'raw_sha256':digest,'layout_text_sha256':h(b),'distinct_action_ids':len(loc),'page_locators':loc})
def crop(name,page,y,height):
 b=subprocess.check_output(['pdftotext','-f',str(page),'-l',str(page),'-r','72','-x','93','-y',str(y),'-W','337','-H',str(height),f'nist-{name}.pdf','-'])
 norm=' '.join(b.decode().split())
 assert norm
 return {'pdf_page':page,'raw_extracted_sha256':h(b),'normalized_text':norm,'normalized_sha256':h(norm.encode())}
a,b=crop('draft',16,251,39),crop('final',19,579,80)
c,d=crop('draft',15,635,52),crop('final',17,418,52)
assert a['normalized_sha256']==b['normalized_sha256'] and c['normalized_sha256']!=d['normalized_sha256']
assert 16 in maps['draft']['GV-1.1-006'] and 19 in maps['final']['GV-1.4-002']
assert 15 in maps['draft']['GV-1.1-001'] and 17 in maps['final']['GV-1.1-001']
x,y=set(maps['draft']),set(maps['final'])
out={'realm':'OBSERVED','sources':meta,'extraction_tool':subprocess.run(['pdftotext','-v'],capture_output=True,text=True).stderr.splitlines()[0],'shared_ids':len(x&y),'draft_only_ids':sorted(x-y),'final_only_ids':sorted(y-x),'examples':[{'draft_id':'GV-1.1-006','final_id':'GV-1.4-002','draft':a,'final':b,'status':'SAME_NORMALIZED_ACTION_WORDING_DIFFERENT_ID_REVIEW_CONTEXT'},{'draft_id':'GV-1.1-001','final_id':'GV-1.1-001','draft':c,'final':d,'status':'SAME_ID_DIFFERENT_WORDING_REVIEW_REQUIRED'}],'claim_boundary':'Observed lexical and locator changes, not legal interpretation or proof that draft-only action IDs disappeared semantically. Draft superseded; final remains distinct.'}
(p/'pdf-change-report.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print('PDF_OK',len(x),len(y),len(x&y),len(x-y),len(y-x),a['normalized_text'])
