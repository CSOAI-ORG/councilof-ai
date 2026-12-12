"""Public research reference: exact values and controlled descriptions of retained source records.
Not a new signing scheme, language of legal authority, or product implementation."""
import hashlib,json,pathlib,re
p=pathlib.Path('.')
H=lambda b:hashlib.sha256(b).hexdigest()
RAW=(p/'wrapped.json').read_bytes()
PIN='39283889353388c211c347250c41c664b3bb72e54fb366be231a3df59949fe4f'
assert H(RAW)==PIN
doc=json.loads(RAW)
def normalize(a,d):
    assert re.fullmatch(r'0|[1-9][0-9]*',a) and type(d)==int and 0<=d<=255
    if d==0:return a
    s=a.zfill(d+1);return s[:-d]+'.'+s[-d:]
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True)+'\n').encode()
def statement(x):
    return 'HISTORICAL_READ '+' '.join(x[k] for k in ['record','read','chain','contract','block','block_hash','atomic','scale','amount','symbol','raw_sha256','source_sha256','source_as_of','state'])+' CURRENT_VALIDITY_UNKNOWN AUTHORITY_NONE'
def parse(s):
    parts=s.split(' ');assert len(parts)==17 and parts[0]=='HISTORICAL_READ' and parts[-2:]==['CURRENT_VALIDITY_UNKNOWN','AUTHORITY_NONE']
    keys=['record','read','chain','contract','block','block_hash','atomic','scale','amount','symbol','raw_sha256','source_sha256','source_as_of','state']
    x=dict(zip(keys,parts[1:-2]))
    assert re.fullmatch(r'0|[1-9][0-9]*',x['scale']) and normalize(x['atomic'],int(x['scale']))==x['amount']
    return x
rows=[];ratio=[];missing=[];states={}
for r in doc['records']:
    states[r['state']]=states.get(r['state'],0)+1
    for key in ['wrapped_total_supply','escrow_balance']:
        v=r.get('reads',{}).get(key)
        if not v:
            missing.append({'record':r['id'],'read':key,'source_state':r['state'],'value':None})
            continue
        side=r['wrapped'] if key=='wrapped_total_supply' else r['canonical']
        assert re.fullmatch(r'0x[0-9a-fA-F]{64}',v['raw'])
        assert H(v['raw'].encode())==v['raw_sha256']
        assert str(int(v['raw'],16))==v['atomic'] and normalize(v['atomic'],v['decimals'])==v['normalized']
        x={'record':r['id'],'read':key,'chain':side['chain'],'contract':side['address'],'block':str(side['block']['number']),'block_hash':side['block']['hash'],'atomic':v['atomic'],'scale':str(v['decimals']),'amount':v['normalized'],'symbol':side['symbol'],'raw_sha256':v['raw_sha256'],'source_sha256':PIN,'source_as_of':doc['as_of'],'state':r['state']}
        assert parse(statement(x))==x
        n=int(v['atomic']);delta=int(float(n))-n
        rows.append({'fields':x,'statement':statement(x),'statement_sha256':H(statement(x).encode()),'binary64_integer_delta':str(delta),'safe_integer_range_exceeded':n>2**53-1,'view_bytes':len(canonical({'fields':x,'statement':statement(x),'authority':'NONE','current_validity':'UNKNOWN'}))})
    if r.get('escrow_over_wrapped') is not None:
        a=r['reads']['escrow_balance'];b=r['reads']['wrapped_total_supply']
        n=int(a['atomic']);d=int(b['atomic']);assert d>0
        q=n*1000000//d
        expected=str(q//1000000)+'.'+str(q%1000000).zfill(6)
        assert expected==r['escrow_over_wrapped']
        ratio.append({'record':r['id'],'exact_numerator_atomic':str(n),'exact_denominator_atomic':str(d),'source_six_place_truncated':expected,'scale_rule':'source uses wrapped-token decimals for both; canonical-token decimals not separately proved by this replay'})
# Test precise syntax separately from source verification. A grammatical lie remains grammatical.
base=rows[0]['fields']
def accept(text,expected):
    try:return parse(text)==expected
    except (ValueError,AssertionError):return False
variants={}
for name,key,val in [('different_amount','atomic',str(int(base['atomic'])+1)),('wrong_unit','symbol','GBP'),('wrong_block','block',str(int(base['block'])+1)),('wrong_source','source_sha256','0'*64),('wrong_state','state','MEASURED'),('wrong_scale','scale','7')]:
    q=base.copy();q[key]=val
    if key in ('atomic','scale'):q['amount']=normalize(q['atomic'],int(q['scale']))
    t=statement(q);assert parse(t)==q;assert not accept(t,base);variants[name]={'syntax_valid':True,'source_binding_rejected':True}
assert not accept(statement(base).replace('AUTHORITY_NONE','AUTHORITY_ALLOW'),base)
assert not accept(statement(base).replace(base['amount'],'0',1),base)
variants['authority_escalation']={'source_binding_rejected':True}
variants['inconsistent_atomic_decimal']={'source_binding_rejected':True}
out={'schema':'csoai.research.precise-language-observation/0.1','source_sha256':PIN,'source_revision':'fbb6ef1615679c9afbc7964c130e8f7c6509c86b','source_as_of':doc['as_of'],'record_count':len(doc['records']),'source_states':states,'present_read_count':len(rows),'missing_read_count':len(missing),'exact_raw_hash_atomic_decimal_checks':len(rows),'exact_ratio_recomputations':len(ratio),'language_roundtrips':len(rows),'binary64_changed_values':sum(int(x['binary64_integer_delta'])!=0 for x in rows),'unsafe_range_values':sum(x['safe_integer_range_exceeded'] for x in rows),'max_absolute_atomic_delta':str(max(abs(int(x['binary64_integer_delta'])) for x in rows)),'max_view_bytes':max(x['view_bytes'] for x in rows),'negative_controls':variants,'ratios':ratio,'missing':missing,'limitations':'Historical retained records only; raw text digest and derived amounts, not independent blockchain state, reserves, collateral, or legal title. Source-reported scale, not separate token metadata verification. No source correction warranted by this replay. Controlled sentences require evidence binding. Authority NONE.'}
(p/'statements.jsonl').write_bytes(b''.join(canonical(x) for x in rows))
out['statements_sha256']=H((p/'statements.jsonl').read_bytes())
(p/'precision-result.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in out.items() if k not in ('ratios','missing')},indent=2))
for x in rows:
    if int(x['binary64_integer_delta']):print(x['fields']['record'],x['fields']['read'],x['fields']['atomic'],x['binary64_integer_delta'])
