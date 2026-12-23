"""Read-only navigation of the exact retained source atlas."""
import argparse, hashlib, json
from pathlib import Path
PIN="7c118b88d83b01aea17f40ebf95e5f98882d50e6173a4782a4126daa2c45f8d0"
def load(path):
    b=path.read_bytes()
    if hashlib.sha256(b).hexdigest()!=PIN:raise ValueError("atlas identity mismatch")
    return json.loads(b)
def query(data,edition,module):
    if edition not in data["editions"]:raise ValueError("unknown edition")
    mods=data["editions"][edition]["modules"]
    if module not in mods:raise ValueError("unknown module")
    seen=set();pending=[module]
    while pending:
        n=pending.pop()
        if n in seen:continue
        seen.add(n);pending.extend(x for x in mods[n]["imports"] if x in mods)
    return {"scope":"lexical module navigation, not mathematical verification",
      "edition":edition,"module":module,"source_sha256":mods[module]["sha256"],
      "imports":mods[module]["imports"],"direct_local_dependants":sorted(n for n,v in mods.items() if module in v["imports"]),
      "reachable_local_modules_including_self":len(seen),"authority":"NONE"}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("edition",choices=["grh","grh-compact"])
    p.add_argument("module")
    a=p.parse_args()
    print(json.dumps(query(load(Path(__file__).with_name("atlas.json")),a.edition,a.module),indent=2))
