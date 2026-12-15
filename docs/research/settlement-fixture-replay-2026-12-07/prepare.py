"""Optional acquisition of six pinned, public source files. Replay uses local files only."""
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import urlopen

out=Path(sys.argv[1])
out.mkdir(exist_ok=True,parents=True)
for name,pin in json.loads(Path(__file__).with_name("sources.json").read_bytes()).items():
    dest=out/name
    if dest.exists():
        data=dest.read_bytes()
    else:
        with urlopen(pin["url"],timeout=30) as response:
            data=response.read(1_000_001)
    if len(data)>1_000_000 or hashlib.sha256(data).hexdigest()!=pin["sha256"]:
        raise ValueError("source digest mismatch: "+name)
    if not dest.exists():
        dest.write_bytes(data)
