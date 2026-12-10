import json
from hashlib import sha256
def digest(data):
    return sha256(data).digest()
def tree(items):
    if len(items) == 0:
        return digest(b"")
    if len(items) == 1:
        return digest(b"\0" + bytes.fromhex(items[0]))
    split = 1 << ((len(items) - 1).bit_length() - 1)
    return digest(b"\1" + tree(items[:split]) + tree(items[split:]))
def verify(id_, path, head):
    v = digest(b"\0" + bytes.fromhex(id_))
    for direction, value in path:
        sibling=bytes.fromhex(value)
        if direction not in ("L","R"):
            return False
        v = digest(b"\1" + (sibling + v if direction=="L" else v + sibling))
    return v.hex()==head
events=json.load(open("sealed-replay.json"))["events"]
manifest=json.load(open("root-manifest.json"))["manifest"]
ids=[event["id"] for event in events]
for i, head in enumerate(manifest["heads"],1):
    assert head["size"]==i and head["root"]==tree(ids[:i]).hex()
    assert head["predecessor"]==(tree(ids[:i-1]).hex() if i>1 else None)
head=tree(ids).hex()
for entry in manifest["inclusion"]:
    assert entry["id"]==ids[entry["index"]]
    assert verify(entry["id"],entry["path"],head)
assert not verify(ids[-1],manifest["inclusion"][0]["path"],head)
assert tree(ids[::-1]).hex()!=head and tree(ids[:-1]).hex()!=head
print(json.dumps({"roots":len(ids),"head":head,"verifiedInclusions":len(ids),"scope":"independent code path; not independent operator or signature check"}))
