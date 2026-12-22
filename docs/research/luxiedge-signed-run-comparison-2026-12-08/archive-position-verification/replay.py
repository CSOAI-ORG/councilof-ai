"""Offline import of three LuxiEdge study directories through the published W16 frontier."""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


SPACE = "e26cdd9462d6df364c1a31633f542e10d5eedec6"
LUXI = "8cebfea00dde142e6f65de29945894038d9fba93"
PINS = {
    "app.py": "b7b2783703c55918a53248512024338a27320c3e381d6d3055d14861fb2bcc85",
    "expected.json": "7257c5b5e52c55b4b6670dec2e06d2091b73fdec50361e8c450cad71d2993b42",
    "seeds.json": "d394fc8fe83dbaa8ac3041cac376a7661ff0a867caac5ab7570cee718ed289ac",
    "verify.py": "f4c57198fe6ea2f7da3e45719a9001eab99966dd1330242c03b7cc80b4061b82",
    "signed-statements.json.gz": "b4bae704c99dd7c074df783291ec3a49f4a6e26249332330f5765f3ccff6aa96",
}
SLOTS = ("A1", "A2", "B1")


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checkpoint(w16, frontiers, size):
    roots = [f.snapshot()[0].hex() for f in frontiers]
    return {"schema": "csoai.research-three-lane-checkpoint/0.1", "epoch": 1,
            "size": size, "combined_root": roots[0],
            "lanes": dict(zip([r.decode() for r in w16.roles], roots[1:])),
            "profile": w16.P[:-1].decode(), "authority": "NONE_RESEARCH_ONLY"}


def run(space_dir, study_dir):
    for folder, names in ((space_dir, ("app.py", "expected.json", "seeds.json")),
                          (study_dir, ("verify.py", "signed-statements.json.gz"))):
        for name in names:
            require(hashlib.sha256((folder / name).read_bytes()).hexdigest() == PINS[name], name)
    w16 = load_module("w16_pinned", space_dir / "app.py")
    luxi = load_module("luxi_pinned", study_dir / "verify.py")

    original = [w16.Frontier() for _ in range(4)]
    for i in range(24):
        for f, leaf in zip(original, w16.leaves(i, w16.parts(i))):
            f.append(leaf)
    reference = w16.H(w16.enc(checkpoint(w16, original, 24))).hex()
    require(reference == w16.expected["24"], "W16 published 24-entry checkpoint")

    records = json.loads(gzip.decompress((study_dir / "signed-statements.json.gz").read_bytes()))
    jobs = sorted(records[SLOTS[0]])
    require(len(jobs) == 32 and all(sorted(records[s]) == jobs for s in SLOTS), "study jobs")
    rows = []
    for slot in SLOTS:
        for job in jobs:
            record = records[slot][job]
            luxi.signed_fields(job, record, luxi.STUDY_KEY)
            token = record["receipt"].split("_", 1)[1]
            envelope = base64.b64decode(token + "=" * (-len(token) % 4), altchars=b"-_", validate=True)
            rows.append({"position": len(rows), "slot": slot, "job": job,
                         "envelope_sha256": w16.H(envelope).hex(),
                         "payload_sha256": w16.H(record["payload"].encode("utf-8")).hex()})
    mapping = w16.H(w16.enc(rows)).hex()
    admission = w16.H(w16.enc({"kind": "research_import_list", "source_sha256": PINS["signed-statements.json.gz"],
                               "map_sha256": mapping, "order": "A1,A2,B1; ascending job ID within each"}))
    components = []
    for row in rows:
        appraisal = w16.H(w16.enc({"kind": "source_signature_verified_at_import",
                                   "verifier_sha256": PINS["verify.py"], "key_hex": luxi.STUDY_KEY,
                                   "payload_sha256": row["payload_sha256"]}))
        components.append([bytes.fromhex(row["envelope_sha256"]), appraisal, admission])

    frontiers = [w16.Frontier() for _ in range(4)]
    combined = set()
    controls = Counter()
    for i, parts in enumerate(components):
        leaves = w16.leaves(i, parts)
        combined.add(leaves[0])
        # At this same position, switch the observation to another verified job's envelope.
        other = components[(i + 1) % len(rows)][0]
        require(other != parts[0], "changed-content control must differ")
        wrong_content = w16.leaves(i, [other, parts[1], parts[2]])
        wrong_position = w16.leaves((i + 1) % len(rows), parts)
        for lane, (frontier, leaf) in enumerate(zip(frontiers, leaves)):
            frontier.append(leaf)
            root, proof = frontier.snapshot()
            require(w16.verify_last(leaf, proof, root), "valid prefix membership")
            require(not w16.verify_last(wrong_position[lane], proof, root), "wrong position")
            controls["valid_prefix_memberships"] += 1
            controls["wrong_position_rejections"] += 1
            if lane in (0, 1):
                require(not w16.verify_last(wrong_content[lane], proof, root), "wrong observation")
                controls["wrong_content_at_correct_position_rejections"] += 1
            if lane == 0 and rows[i]["slot"] == "A2":
                prior = i - len(jobs)
                require(parts == components[prior] and rows[i]["job"] == rows[prior]["job"],
                        "A1/A2 matching components")
                require(not w16.verify_last(w16.leaves(prior, components[prior])[0], proof, root),
                        "earlier occurrence claimed as current")
                controls["same_components_A1_position_rejected_at_A2"] += 1
    cp = checkpoint(w16, frontiers, len(rows))
    return {"study_source": LUXI, "w16_source": SPACE, "source_sha256": PINS,
            "w16_published_24_entry_checkpoint_sha256": reference,
            "selection": list(SLOTS), "signature_verified_import_rows": len(rows),
            "distinct_signed_envelopes": len({r["envelope_sha256"] for r in rows}),
            "distinct_signed_payloads": len({r["payload_sha256"] for r in rows}),
            "distinct_position_bound_combined_leaves": len(combined),
            "mapping_sha256": mapping, "controls": dict(controls), "checkpoint": cp,
            "checkpoint_sha256": w16.H(w16.enc(cp)).hex(),
            "proof_scope": "Last leaf of each growing prefix. Prefix sizes 1 through 96.",
            "meaning": "A deterministic research import of the supplier's 96 retained entries; original execution count and time remain unverified by this checkpoint."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("space_dir", type=Path, help="pinned Space app.py, seeds.json and expected.json")
    parser.add_argument("study_dir", type=Path, help="pinned study verify.py and signed-statements.json.gz")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    print(json.dumps(run(args.space_dir, args.study_dir), indent=2, sort_keys=True))
