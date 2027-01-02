"""Offline verification of captured TEST consensus evidence; not a live quorum read."""
import hashlib
import json
import sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

if not __debug__:
    raise RuntimeError("Do not disable assertions")
p = json.loads(Path(sys.argv[1] if len(sys.argv)>1 else "quorum-restart-evidence.json").read_text())
compact = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
pins = p["pins"]
assert len(pins) == len(set(pins)) == 3

def checked(record):
    key = record["key"]
    assert key in pins
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
        bytes.fromhex(record["signature"]), compact(record["msg"]))
    return pins.index(key), record["msg"]

management = [checked(r) for r in p["restart"]]
assert [(m["op"], i) for i,m in management] == [(op,i) for op in ("stop","start") for i in range(3)]
assert all(m["slot"]==i and m["up"]==(m["op"]=="start") for i,m in management)
assert len({m["host_hash"] for i,m in management})==3
assert all(management[i][1]["host_hash"]==management[i+3][1]["host_hash"] for i in range(3))
last=max(m["time"] for i,m in management if m["op"]=="start")
final=[checked(r) for r in p["final"]]
assert len(final)==3 and {i for i,m in final}=={0,1,2}
assert all(m["request"][0]=="status" and m["at"]>last for i,m in final)
state=final[0][1]["result"]
assert all(m["result"]==state for i,m in final)
assert hashlib.sha256(compact(state)).hexdigest()==p["stateDigest"]
orders=state[2]
assert len(orders)==15
dupes=[checked(r) for r in p["duplicateControls"]]
assert len(dupes)==15
assert {m["request"][1] for i,m in dupes}==set(orders)
assert all(m["request"][0]=="reserve" and m["request"][2]=="again" and m["result"]=="HOLD" and m["at"]>last for i,m in dupes)
assert len({m["challenge"] for i,m in final+dupes})==18
print("PASS: 6 signed management observations, 3 signed matching post-restart snapshots, 15 signed duplicate holds.")
print("Trust anchors are captured TEST keys; host labels and timestamps are recorded, not independently attested.")
