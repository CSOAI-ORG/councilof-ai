#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Proof-carrying digital twin evidence thread: SOURCE observation + mixed-world
states + fail-closed reconciliation. Research-only. Does NOT tokenize assets,
grant entitlement, act as issuer/custodian, issue an accredited certification,
perform live custody or cash reconciliation, or claim an OTS attestation.

Inputs: public Aviva issuer statement (26 Oct 2026), public CSOAI BUIDL
cross-ledger observation (25 Sep 2026), current public root witness reference.
All issuer/asset statements remain attributed to their actual source.
"""
from __future__ import annotations
import base64,hashlib,json,datetime,urllib.request,pathlib,copy,collections
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=pathlib.Path("/tmp/csoai-digital-twin-20261130")
ROOT.mkdir(parents=True,exist_ok=True)
UA={"User-Agent":"CSOAI-capsule-digital-twin-research/0.1"}
AVIVA="https://www.avivainvestors.com/en-gb/about/company-news/2026/10/aviva-investors-launches-tokenised-share-class-for-sterling-liquidity-fund/"
BUIDL="https://councilof.ai/interop/cross-ledger-buidl-2026-09-25.json"
WITNESS="https://councilof.ai/interop/root-witness-latest.json"
SCHEMA="csoai.measurement-capsule/0.2"
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=25) as r:
  return r.status,r.read()
def h(data):return hashlib.sha256(data).hexdigest()
def jc(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode("utf8")
def dump(name,obj): (ROOT/name).write_bytes(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False).encode()+b"\n")
def assert_raises(fn,*args):
 try: fn(*args)
 except (AssertionError,ValueError):return True
 return False
def cap(body):
 c=dict(body);c["capsule_id"]=h(jc(c))
 return c
def verify_capsule(c):
 b={k:v for k,v in c.items() if k!="capsule_id"}
 if c.get("schema")!=SCHEMA or not isinstance(c.get("capsule_id"),str) or h(jc(b))!=c["capsule_id"]:
  raise AssertionError("capsule identity invalid")
 if not str(c.get("authority_state","")).startswith("NONE"):
  raise AssertionError("capsule may not grant authority")
 return True
def mth(ids):
 leaves=[bytes.fromhex(x) for x in sorted(ids)]
 def inner(items):
  if not items:return hashlib.sha256(b"").digest()
  if len(items)==1:return hashlib.sha256(b"\x00"+items[0]).digest()
  k=1<<(len(items)-1).bit_length()-1
  if k>=len(items):k//=2
  return hashlib.sha256(b"\x01"+inner(items[:k])+inner(items[k:])).digest()
 return inner(leaves).hex()

assert AVIVA.startswith("https://www.avivainvestors.com/")
avstat,avbytes=fetch(AVIVA)
assert avstat==200 and b"Digital Twin" .lower() in avbytes.lower()
assert b"XRP Ledger" in avbytes and b"Sterling" in avbytes
bstatus,bbytes=fetch(BUIDL);assert bstatus==200
bobj=json.loads(bbytes)
assert bobj["asset_key"]=="buidl"
assert bobj["reconciliation_state"]=="UNRECONCILED_WITH_TRANSFER_AGENT"
wstatus,wbytes=fetch(WITNESS);assert wstatus==200
w=json.loads(wbytes)
assert w["artifact"]["sha256"]=="a15cd5566ea015badfc9ec7e284595fb7da29468e3fdd819cba24fe625a82fee"
at=datetime.datetime.now(datetime.timezone.utc).isoformat()
source_manifest={
 "issuer_aviva":{"url":AVIVA,"http_status":avstat,"sha256":h(avbytes),"bytes":len(avbytes),"observed_at":at,
 "source_type":"issuer_public_announcement","document_date":"2026-10-26","rights_scope":"public factual citation; no article text redistributed"},
 "csoai_buidl":{"url":BUIDL,"http_status":bstatus,"sha256":h(bbytes),"bytes":len(bbytes),"observed_at":at,
 "source_type":"historical_third_party_ledger_reader_publication","source_date":bobj["as_of"],"rights_scope":"public fact study; not issuer list"},
 "csoai_existing_root_witness":{"url":WITNESS,"http_status":wstatus,"sha256":h(wbytes),"bytes":len(wbytes),
  "observed_at":at,"status_as_reported":w["witnesses"]["ots"]["status"],
  "scope":"public root ONLY; no inclusion asserted for this prototype"}
}
issuer_id="aviva-investors:sterling-gbp-liquidity-fund:tokenised-share-class:2026-10-26"
buidl_id="blackrock:buidl:third-party-historical-observation:2026-09-25"
def observation(kind,subject,source,claim,declared,observed,differential,limitations):
 return cap({
  "schema":SCHEMA,"kind":kind,"subject_id":subject,
  "claim":{"statement":claim,"dimension":"public-source-bound-observation","not_a_compliance_determination":True},
  "declared":declared,"observed":observed,"differential":differential,
  "measurement_state":"SOURCE_OBSERVED_WITH_LIMITATIONS",
  "sources":{"source_url":source["url"],"source_sha256":source["sha256"],
             "source_document_date":source.get("document_date",source.get("source_date"))},
  "observed_at":at,
  "authority_state":"NONE: source observation grants no entitlement, approval, custody or execution",
  "effect_reference":None,"correction_pointer":None,"limitations":limitations
 })
aviva=observation("measurement.public_issuer_statement",issuer_id,source_manifest["issuer_aviva"],
 "Aviva Investors announced a sterling liquidity fund tokenised share class on XRPL with an existing off-chain fund structure.",
 {"issuer":"Aviva Investors","reported_asset":"GBP liquidity fund tokenised share class","reported_chain":"XRPL",
  "representation":"issuer-described digital twin"},
 {"issuer_article_retrieved":True,"claimed_digital_twin_phrase_present":True,
  "xrpl_phrase_present":True,"issuer_deployment_id":"UNKNOWN","onchain_token_issuer_account":"NOT_OBSERVED",
  "controlling_offchain_register":"NOT_OBSERVED","cash_leg_or_payment":"NOT_OBSERVED"},
 {"state":"SOURCE_DESCRIPTION_OBSERVED; INSTITUTIONAL_RECONCILIATION_UNMEASURED"},
 ["No XRPL issuer address, live ownership, transfer-agent record, cash transfer, repo contract or collateral eligibility was checked.",
  "Issuer statement is a description, not independently verified ledger/register matching.",
  "This record is not a CSOAI commercial integration with Aviva or Ripple."])
buidl=observation("measurement.public_cross_ledger_reader",buidl_id,source_manifest["csoai_buidl"],
 "The historical public Council reader did not locate an authoritative BUIDL issuer deployment list.",
 {"publisher":"Council of AI","observed_asset":"BUIDL","issuer":"BlackRock","as_of":bobj["as_of"]},
 {"issuer_list_evidence_state":bobj["issuer_list_evidence"]["state"],
  "reconciliation_state":bobj["reconciliation_state"],"ledger_reads":len(bobj.get("per_ledger",[])),
  "controlling_register":bobj["reconciliation"]["controlling_record"]},
 {"state":"UNRECONCILED_WITH_TRANSFER_AGENT"},
 ["Source is Council's historical independent reader, not a new BlackRock issuer statement.",
  "No legal entitlement, fund AUM or asset issuance proof follows from this observation."])
for c in (aviva,buidl):verify_capsule(c)
capsules=sorted([aviva,buidl],key=lambda c:c["capsule_id"])
batch_root=mth([c["capsule_id"] for c in capsules])
# Local research-only demo key; it is not Council DID authority or a transparency receipt.
sk=Ed25519PrivateKey.generate()
pub=sk.public_key().public_bytes(encoding=serialization.Encoding.Raw,format=serialization.PublicFormat.Raw).hex()
batch={"schema":"csoai.experimental-public-digital-twin-batch/0.1",
 "research_only":True,"n_capsules":2,"capsules":list(c["capsule_id"] for c in capsules),
 "merkle_root":batch_root,"merkle_rule":"RFC 6962 over sorted capsule IDs",
 "evidence_authority":"NONE","issuer_signature":"NOT_AVAILABLE","submitted_to_transparency_service":False,
 "witness_ots":"NOT_ANCHORED","reported_prior_csoai_root_not_this_batch":source_manifest["csoai_existing_root_witness"]["sha256"]}
signature=sk.sign(jc(batch)).hex()
assert sk.public_key().verify(bytes.fromhex(signature),jc(batch)) is None
def verify_experiment_batch(x,signature):
 sk.public_key().verify(bytes.fromhex(signature),jc(x))
 return True
def tamper_batch():
 changed=copy.deepcopy(batch);changed["merkle_root"]="f"*64
 try:verify_experiment_batch(changed,signature)
 except Exception:return True
 return False
assert tamper_batch()
assert assert_raises(verify_capsule,{**aviva,"observed":{**aviva["observed"],"issuer_article_retrieved":False}})
assert assert_raises(verify_capsule,{**buidl,"authority_state":"EXECUTION_APPROVED"})

# Twin is a SOURCE-BOUNDED MODEL of state; capsules provide observed inputs and history,
# not the full model itself. No state transition into legal title or settled payment.
REAL_EVENT={"event_type":"ISSUER_PUBLICATION","subject_id":issuer_id,
 "source_capsule_id":aviva["capsule_id"],"realm":"OBSERVED_PUBLIC_SOURCE",
 "register_evidence":None,"ledger_issuer_identity":None,"cash_leg_evidence":None}
SHADOW_EVENTS=[
 {"event_type":"XRPL_TRANSFER_CANDIDATE","subject_id":issuer_id,"realm":"SIMULATED",
  "token_amount":"100.00","ledger_issuer_identity":"SIMULATED_ISSUER","register_evidence":None,
  "cash_leg_evidence":None},
 {"event_type":"REGISTER_CANDIDATE","subject_id":issuer_id,"realm":"SIMULATED",
  "register_amount":"100.00","legal_register_authority":"SIMULATED_ENTITY",
  "cash_leg_evidence":None},
 {"event_type":"CASH_SETTLEMENT_CANDIDATE","subject_id":issuer_id,"realm":"SIMULATED",
  "cash_amount":"100.00","currency":"GBP","bank_attestation":"SIMULATED_BANK"},
]
def derive_state(events,source_capsule):
 # A material event is not sufficient until independently authoritative inputs exist.
 for ev in events:
  if ev.get("subject_id") != source_capsule["subject_id"]:
   return {"status":"HOLD","reason":"SUBJECT_MISMATCH","may_transfer":False}
  if ev.get("realm") not in ("OBSERVED_PUBLIC_SOURCE","SIMULATED"):
   return {"status":"HOLD","reason":"UNQUALIFIED_REALM","may_transfer":False}
 if any(ev["realm"]=="SIMULATED" for ev in events):
  return {"status":"HOLD","reason":"SIMULATED_NOT_LEGAL_SETTLEMENT","may_transfer":False}
 return {"status":"HOLD","reason":"MISSING_ISSUER_LEDGER_REGISTER_CASH_AND_AUTHORITY","may_transfer":False}
baseline=derive_state([REAL_EVENT],aviva)
shadow=derive_state([REAL_EVENT,*SHADOW_EVENTS],aviva)
assert baseline["status"]==shadow["status"]=="HOLD"
tests={
 "real_public_issuer_article_content_pinned":True,
 "historical_public_crossledger_record_pinned":True,
 "two_capsule_ids_recomputed":all(verify_capsule(c) for c in capsules),
 "rfc6962_merkle_recomputed":batch_root==mth([c["capsule_id"] for c in capsules]),
 "research_ed25519_valid":verify_experiment_batch(batch,signature),
 "tampered_experimental_root_rejected":tamper_batch(),
 "mutated_source_claim_rejected":assert_raises(verify_capsule,{**aviva,"claim":{**aviva["claim"],"statement":"Fabricated legal title"}}),
 "mutated_observation_rejected":assert_raises(verify_capsule,{**aviva,"observed":{**aviva["observed"],"issuer_article_retrieved":False}}),
 "forged_authority_rejected":assert_raises(verify_capsule,{**buidl,"authority_state":"EXECUTION_APPROVED"}),
 "cross_asset_subject_join_refused":derive_state([REAL_EVENT,{**SHADOW_EVENTS[0],"subject_id":buidl_id}],aviva)["reason"]=="SUBJECT_MISMATCH",
 "missing_register_stays_hold":baseline["status"]=="HOLD",
 "simulated_finance_remains_hold":shadow["status"]=="HOLD",
 "real_ots_or_scitt_receipt_claimed":False
}
assert len([k for k,v in tests.items() if k!="real_ots_or_scitt_receipt_claimed" and v is True])==12
project={
 "schema":"csoai.proposed-digital-twin-evidence-thread/0.1",
 "report_date":"2026-11-30","status":"PUBLIC_SOURCE_PINNED_EXPERIMENTAL_ADAPTER",
 "sources":source_manifest,
 "capsule_count":len(capsules),"capsule_ids":[c["capsule_id"] for c in capsules],
 "batch_merkle_root":batch_root,
 "public_source_issuer":"Aviva Investors (issuer statements only)",
 "second_asset":"BUIDL (distinct asset; Council historical reader only; intentionally not merged)",
 "digital_twin_definition":"state model + typed event history + source-bound capsules + authority gates + correction links; capsules alone are not a functioning live digital twin",
 "same_subject_binding":"issuer+product+share_class+chain+authoritative IDs required before joining finance/ledger data",
 "gspc_axis_candidates":["provenance","provenance-controls","continuity","custody-disclosure",
      "regulatory-framework","effect-binding","claim-maintenance","interop-conformance"],
 "issuer_only_state":baseline,"synthetic_shadow_scenario":shadow,
 "research_signature":{"key_kind":"EPHEMERAL_RESEARCH_TEST_KEY_NOT_CSOAI_DID","public_key_ed25519_hex":pub,
       "signature_hex":signature,"statement":"Signs only the experimental batch manifest to test cryptographic tamper checks",
       "public_root_inclusion":False,"ots_status":"NOT_SUBMITTED","scitt_registration":"NOT_SUBMITTED"},
 "test_results":tests,
 "value_propositions_to_test":["portable proof of observed twin state without controlling asset",
   "selective disclosure of private register material via issuer-authorized statements rather than copying raw PII",
   "correction/supersession cascades on revoked asset evidence",
   "cross-organization reconciliation cost and exception resolution time"],
 "limits":["No Aviva or BlackRock permission, partnership or live data integration implied.",
  "No blockchain issuer ID, legal register contents, actual owner or cash settlement tested.",
  "Research key does not represent CSOAI or legal signature.",
  "Historical separate root witness does not timestamp or include this new experiment.",
  "Prototype state model implements no real digital-twin simulation/synchronization loop.",
  "Observed source bytes prove readback; source assertions do not become proved financial facts."]
}
dump("source-manifest.json",source_manifest)
dump("capsules.json",capsules)
dump("batch.json",batch)
dump("report.json",project)
dump("tests.json",tests)
print(json.dumps({"status":project["status"],"sources":{k:v["sha256"] for k,v in source_manifest.items()},
 "capsule_ids":project["capsule_ids"],"merkle_root":batch_root,"twin_status":baseline,
 "synthetic_shadow":shadow,"tests":tests,
 "report_sha256":h((ROOT/"report.json").read_bytes())},indent=2))
