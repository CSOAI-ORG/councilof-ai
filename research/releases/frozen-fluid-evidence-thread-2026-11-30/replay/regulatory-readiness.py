#!/usr/bin/env python3
"""Six official legal publication/discovery endpoint readbacks, not a global compliance engine.
No authorisation, no legal applicability or 'as-of law' conclusion. Safe source-only capture.
"""
import urllib.request,hashlib,json,datetime,pathlib
targets={
 "EU_AI_ACT_ELI":{"url":"https://eur-lex.europa.eu/eli/reg/2024/1689/oj","jurisdiction":"EU","required_media":"legal_text"},
 "UK_DPA_S1":{"url":"https://www.legislation.gov.uk/ukpga/2018/12/section/1/data.xml","jurisdiction":"UK","required_media":"provision_xml"},
 "UK_CHANGE_LIST":{"url":"https://www.legislation.gov.uk/changes","jurisdiction":"UK","required_media":"change_index"},
 "US_FEDERAL_REGISTER":{"url":"https://www.federalregister.gov/api/v1/documents.json?per_page=1&order=newest","jurisdiction":"US","required_media":"discovery_json"},
 "CANADA_PRIVACY_LAW":{"url":"https://laws-lois.justice.gc.ca/eng/acts/P-21/","jurisdiction":"Canada","required_media":"law_html"},
 "AUSTRALIA_PRIVACY_LAW":{"url":"https://www.legislation.gov.au/C2004A03712/latest/text","jurisdiction":"Australia","required_media":"law_html"}
}
out={"schema":"csoai.official-regulatory-source-readiness/0.1",
"observed_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
"purpose":"HTTP/media/source identity readiness ONLY",
"as_of_legal_determination":"NOT_TESTED","legal_applicability":"NOT_TESTED",
"article_clause_version_coverage":"NOT_TESTED","sites":{}}
for k,info in targets.items():
 try:
  req=urllib.request.Request(info['url'],headers={"User-Agent":"CSOAI-public-regulatory-source-readiness/0.1","Accept":"application/json,application/xml,text/html"})
  with urllib.request.urlopen(req,timeout=20) as resp:
   b=resp.read(3_000_001)
   status=resp.status;typ=resp.headers.get('content-type','')
  is_legal=not (status==202 or len(b)>3000000)
  state='READABLE_SOURCE' if is_legal else 'UNQUALIFIED_RESPONSE'
  item={**info,"http_status":status,"size_bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"content_type":typ,"readiness":state}
  if k=="US_FEDERAL_REGISTER" and state=="READABLE_SOURCE":
   payload=json.loads(b);item["entries_on_page"]=len(payload.get("results",[]))
   item["example_document_id"]=payload.get('results',[{}])[0].get('document_number')
  if k=="EU_AI_ACT_ELI" and status==202:
   item["note"]="202 response body is not admitted as official legal text; fetch alternative Cellar retrieval before clause mapping."
  out['sites'][k]=item
 except Exception as e:
  out['sites'][k]={**info,"readiness":"UNAVAILABLE","error_type":type(e).__name__}
path=pathlib.Path('/tmp/csoai-regulatory-source-readiness-20261130.json')
path.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print(json.dumps({"sites":{k:{"readiness":v["readiness"],"status":v.get('http_status')} for k,v in out['sites'].items()},"path":str(path)}))
