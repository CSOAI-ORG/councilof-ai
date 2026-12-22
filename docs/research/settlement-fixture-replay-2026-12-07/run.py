"""Reproduce the expected outcomes, language agreement and receiver readback."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from loopback import verify_loopback
from statements import evaluate

HERE=Path(__file__).resolve().parent
sha=lambda b: hashlib.sha256(b).hexdigest()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("source_directory",type=Path)
    ap.add_argument("--output",type=Path)
    args=ap.parse_args()
    source=args.source_directory.resolve()
    pins=json.loads((HERE/"sources.json").read_bytes())
    for name,pin in pins.items():
        if sha((source/name).read_bytes())!=pin["sha256"]:
            raise ValueError("source hash mismatch for "+name)
    args_node=["node",str(HERE/"replay.mjs"),str(source)]
    first=subprocess.check_output(args_node)
    if subprocess.check_output(args_node)!=first:
        raise ValueError("Node replay drift")
    node=json.loads(first)
    spec=importlib.util.spec_from_file_location("upstream_x402_check",source/"check-python.py")
    profile=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(profile)
    data=(HERE/"vectors.json").read_bytes()
    vectors=json.loads(data)
    keys=json.loads((HERE/"lab-public-keys.json").read_bytes())
    py_http=[]
    for fixture in vectors["http"]:
        r=profile.observe(fixture["capture"],vectors["method"])
        values=[r["terms_source"],r["terms_agreement"],r["availability"]["state"],r["challenge_correctness"]["state"]]
        if values!=fixture["expected"]:
            raise ValueError("HTTP expectation "+fixture["case"])
        py_http.append({"case":fixture["case"],"observation":values})
    py_statements=[]
    for fixture in vectors["statements"]:
        result=evaluate(fixture,keys,vectors["binding"],vectors["at"])
        if {k:v for k,v in result.items() if k!="retained"}!=fixture["expected"]:
            raise ValueError("statement expectation "+fixture["case"])
        py_statements.append({"case":fixture["case"],**result})
    if py_http!=node["http"] or py_statements!=node["statements"]:
        raise ValueError("cross-language disagreement")
    loop=verify_loopback(vectors["statements"],keys,vectors["binding"],vectors["at"])
    report={"scope":"First-party offline research with Council-generated test keys and a loopback receiver",
            "input_sha256":sha(data),"http_cross_language":len(py_http),"statement_cross_language":len(py_statements),
            "external_operator_receipts":0,"executed_payments":0,"business_effects":0,
            "local_receiver":loop,"results":node}
    raw=json.dumps(report,indent=2,sort_keys=True)+"\n"
    if args.output:
        args.output.write_text(raw)
    else:
        sys.stdout.write(raw)
if __name__=="__main__":
    main()
