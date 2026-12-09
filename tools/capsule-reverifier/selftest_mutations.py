#!/usr/bin/env python3
"""Mutation controls for capsule_reverify.py.

Fetches the public files once, then re-runs the verifier on in-memory copies that have each been
changed in one way. A clean copy must give MATCH; every changed copy must give MISMATCH. This
tests the verifier, not the published data. Standard library only; needs network once.

    python3 selftest_mutations.py
Exit 0 when the clean copy matches and every mutation is caught.
"""
import copy, gzip, io, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capsule_reverify as cr  # noqa: E402

BASE = cr.BASE
D = BASE + cr.INDEX_DIR


def regz(raw):
    bio = io.BytesIO()
    with gzip.GzipFile(fileobj=bio, mode="wb", mtime=0, compresslevel=9) as g:
        g.write(raw)
    return bio.getvalue()


def main():
    real_get = cr.get
    mirror = {}
    def cached(url):
        if url not in mirror:
            mirror[url] = real_get(url)
        return mirror[url]
    cr.get = cached
    clean = cr.run(BASE)
    print("clean copy: %s (%d of %d checks)" % (clean["outcome"], clean["checks_matching"], clean["checks_total"]))

    def run_with(m):
        cr.get = lambda url: m[url]
        return cr.run(BASE)

    dl = json.loads(mirror[D + "downloads.json"])
    first = dl["batches"][0]["paths"]
    key_gz = BASE + first["capsules.jsonl.gz"]
    lines = gzip.decompress(mirror[key_gz]).split(b"\n")[:-1]
    did = json.loads(mirror[cr.DID_URL])
    muts = {}

    m = dict(mirror); l2 = list(lines); l2[0] = l2[0][:-1] + b',"x":1}'; m[key_gz] = regz(b"\n".join(l2) + b"\n")
    muts["M1 one capsule body changed"] = m
    m = dict(mirror); m[key_gz] = regz(b"\n".join(lines[:-1]) + b"\n")
    muts["M2 last capsule dropped"] = m
    m = dict(mirror); l2 = list(lines); l2[1], l2[2] = l2[2], l2[1]; m[key_gz] = regz(b"\n".join(l2) + b"\n")
    muts["M3 two lines swapped"] = m
    m = dict(mirror); m[key_gz] = regz(b"\n".join(lines + [lines[-1]]) + b"\n")
    muts["M4 last capsule repeated"] = m
    m = dict(mirror); s = json.loads(m[D + "index.signed.json"]); s["payload"]["batches"][0][1] += 1
    s["payload"]["n_capsules_total"] += 1; m[D + "index.signed.json"] = json.dumps(s).encode()
    muts["M5 signed count edited"] = m
    m = dict(mirror); s = json.loads(m[D + "index.signed.json"]); sig = s["signature"]["sig_ed25519"]
    s["signature"]["sig_ed25519"] = sig[:-2] + ("00" if sig[-2:] != "00" else "01"); m[D + "index.signed.json"] = json.dumps(s).encode()
    muts["M6 signature byte changed"] = m
    m = dict(mirror); dd = copy.deepcopy(did)
    vms = dd["verificationMethod"]; tgt = [v for v in vms if v["id"].endswith(cr.KEY_ID)][0]
    other = [v for v in vms if not v["id"].endswith(cr.KEY_ID)][0]
    tgt["publicKeyJwk"]["x"] = other["publicKeyJwk"]["x"]; m[cr.DID_URL] = json.dumps(dd).encode()
    muts["M7 did.json key swapped"] = m
    m = dict(mirror); m[D + "index.json"] = m[D + "index.json"] + b" "
    muts["M8 index.json byte added"] = m

    missed = 0
    for name, mm in muts.items():
        r = run_with(mm)
        caught = r["outcome"] == "MISMATCH"
        missed += not caught
        print("%s %s -> %s (%d checks not matching)" % ("CAUGHT" if caught else "MISSED", name, r["outcome"], len(r["checks_not_matching"])))
    ok = clean["outcome"] == "MATCH" and missed == 0
    print("%d of %d mutations caught; clean copy %s" % (len(muts) - missed, len(muts), clean["outcome"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
