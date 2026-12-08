"""Project lab delivery evidence into the existing Council SAFE candidate schema.
No real incident, independent approval, underlying AI safety verdict or execution."""
import copy,hashlib,json,pathlib,datetime
from jsonschema import Draft7Validator
p=pathlib.Path('.')
result=(p/'hardening/result.json').read_bytes()
r=json.loads(result);f=json.loads((p/'fluid-result.json').read_bytes())
assert r['oversized_loopback_http_retrievals_verified']==772 and r['controls']['missing_body']=='UNAVAILABLE' and f['production_authority'] is False
schema=json.loads((p/'policy/safe-review-outcome.schema.json').read_bytes());Draft7Validator.check_schema(schema);v=Draft7Validator(schema)
digest=hashlib.sha256(result).hexdigest()
def record(name,state,producer,obligation,path,attribution,reason):
 return {'profile':'csoai.safe-review-outcome/0.1','record_id':'mcd1-lab-'+name,'incident_ref':None,'issued_at':None,'layer':'monitoring','expected_outcome':'Retrieve exact original historical capsule body under a pinned membership proof.','evidence_delivery':{'state':state,'producer_established':producer,'delivery_obligation_established':obligation,'observation_window':None,'collection_path_functioning':path,'reason':reason},'underlying_control_outcome':'INSUFFICIENT_EVIDENCE','attribution':attribution,'reason':reason,'evidence':[{'sha256':digest,'source':'hardening/result.json'}],'limits':['Research replay only; no real incident, legal compliance, underlying AI control verdict or human authority.']}
records=[
 record('actual-retrieval','DELIVERED',True,False,True,'UNDETERMINED','772 exact local HTTP reads verified; underlying AI control not assessed.'),
 record('missing-control','NOT_DELIVERED',True,False,None,'UNDETERMINED','Controlled missing object; no established external delivery obligation.'),
 record('bounded-obligation-fixture','NOT_DELIVERED',True,True,True,'EVIDENCE_DELIVERY','Synthetic established-producer/obligation/path fixture only; not a real delivery failure.')]
for x in records:v.validate(x)
controls=[]
for k in ['PASS','FAIL']:
 x=copy.deepcopy(records[1]);x['underlying_control_outcome']=k;assert not v.is_valid(x);controls.append('missing_evidence_as_'+k)
x=copy.deepcopy(records[2]);x['attribution']='CONTROL';assert not v.is_valid(x);controls.append('delivery_failure_as_control')
x=copy.deepcopy(records[2]);x['attribution']='UNDETERMINED';assert not v.is_valid(x);controls.append('established_delivery_failure_as_undetermined')
out={'schema':'csoai.detached-safe-projection-study/0.1','source_policy_sha256':hashlib.sha256((p/'policy/safe-review-outcome.schema.json').read_bytes()).hexdigest(),'records_validated':len(records),'negative_controls_rejected':controls,'records':records,'scope':'EXISTING_CSOAI_CANDIDATE_SCHEMA_ONLY_NOT_OSAIA_ADOPTION','production_authority':False}
(p/'safe-result.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='records'},indent=2))
