#!/usr/bin/env python3
"""Verify the published slice of the CSOAI lab chain (entries 46-84): every entry's Ed25519 signature over its canonical body, every
'prev' link inside the slice, and every published file's sha256 against the file list sealed in its entry. Needs: pip install cryptography
usage: python3 verify_chain.py   (run inside this folder)"""
import json, hashlib, os, glob
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
def canon(b): return json.dumps(b, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
rows = [json.loads(l) for l in open("lab-chain-seq46-84.jsonl") if l.strip()]
ok = True; prev = None
for r in rows:
    b = r["body"]
    try: Ed25519PublicKey.from_public_bytes(bytes.fromhex(b["signer"])).verify(bytes.fromhex(r["sig"]), canon(b)); sig = "sig ok"
    except Exception: sig = "SIG BAD"; ok = False
    link = "first in slice" if prev is None else ("link ok" if b["prev"] == prev else "LINK BAD")
    if link == "LINK BAD": ok = False
    prev = r["hash"]
    d = glob.glob(f"entries/{b['seq']:02d}-*"); files = []
    if d:
        for p in sorted(os.listdir(d[0])):
            want = (b.get("files") or {}).get(p)
            got = hashlib.sha256(open(os.path.join(d[0], p), "rb").read()).hexdigest()
            files.append(f"{p}:{'ok' if want == got else 'MISMATCH'}"); ok &= want == got
    print(b["seq"], b["run"], sig, link, " ".join(files))
print("ALL VALID" if ok else "PROBLEMS FOUND")
