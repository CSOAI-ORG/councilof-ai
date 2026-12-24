#!/usr/bin/env python3
"""Independent re-verification of the published measurement-capsule index.

Standard library only. Fetches the public files, recomputes every capsule_id, every batch
Merkle root (RFC 9162, SHA-256), both index roots, the record and file digests and the
Ed25519 signatures, and applies the tree-size rule: the size used to verify an audit path
is the count in the signed record, never a size presented with the path.

Shares no code with the producer. Same organisation, so it is a second code path, not an
independent party. It reads public files only, writes one report, and signs nothing.

    python3 capsule_reverify.py [--base https://councilof.ai] [--out report.json]
Exit 0 when every check matches, 1 when any check does not, 2 when a source is unreachable.
"""
import base64, datetime, gzip, hashlib, json, platform, sys, urllib.request

SCHEMA = "research.capsule-reverification/0.1"
IMPL = "python-stdlib"
BASE = "https://councilof.ai"
INDEX_DIR = "/measurement-capsules/v0.2/"
DID_URL = "https://csoai.org/.well-known/did.json"
KEY_ID = "#board-attestation-1"
PINNED_KEY_SHA256 = "2445d48dbe7c12dc2e371ff938e4a881c7b174dac683d312aa520f2b217fe581"   # sha256 of the raw Ed25519 public key, read 2026-12-04
SAMPLE_PER_BATCH = 16


def sha(b): return hashlib.sha256(b).digest()
def hx(b): return hashlib.sha256(b).hexdigest()


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "capsule-reverify/0.1 (+https://councilof.ai)"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


# ---- Ed25519 verification, RFC 8032 section 6 (reference arithmetic) ----
P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
I = pow(2, (P - 1) // 4, P)

def _add(a, b):
    A = (a[1] - a[0]) * (b[1] - b[0]) % P; B = (a[1] + a[0]) * (b[1] + b[0]) % P
    C = 2 * a[3] * b[3] * D % P; Dd = 2 * a[2] * b[2] % P
    E, F, G, H = B - A, Dd - C, Dd + C, B + A
    return (E * F % P, G * H % P, F * G % P, E * H % P)

def _mul(s, pt):
    q = (0, 1, 1, 0)
    while s > 0:
        if s & 1: q = _add(q, pt)
        pt = _add(pt, pt); s >>= 1
    return q

def _decode(b):
    y = int.from_bytes(b, "little"); sign = y >> 255; y &= (1 << 255) - 1
    if y >= P: return None
    x2 = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P != 0: x = x * I % P
    if (x * x - x2) % P != 0: return None
    if x == 0 and sign: return None
    if (x & 1) != sign: x = P - x
    return (x, y, 1, x * y % P)

_GY = 4 * pow(5, P - 2, P) % P
_G = _decode(_GY.to_bytes(32, "little"))

def ed25519_verify(pub, msg, sig):
    if len(pub) != 32 or len(sig) != 64: return False
    A = _decode(pub); R = _decode(sig[:32]); s = int.from_bytes(sig[32:], "little")
    if A is None or R is None or s >= L: return False
    h = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % L
    a, b = _mul(s, _G), _add(R, _mul(h, A))
    return (a[0] * b[2] - b[0] * a[2]) % P == 0 and (a[1] * b[2] - b[1] * a[2]) % P == 0


# ---- RFC 9162 ----
def split(n):
    k = 1
    while k * 2 < n: k *= 2
    return k

class Tree:
    def __init__(self, leaf_hashes): self.L = leaf_hashes; self.c = {}
    def mth(self, lo, hi):
        if hi - lo == 1: return self.L[lo]
        key = (lo, hi)
        if key not in self.c:
            k = split(hi - lo)
            self.c[key] = sha(b"\x01" + self.mth(lo, lo + k) + self.mth(lo + k, hi))
        return self.c[key]
    def root(self): return self.mth(0, len(self.L)) if self.L else sha(b"")
    def path(self, m):
        out, lo, hi, stack = [], 0, len(self.L), []
        while hi - lo > 1:
            k = split(hi - lo)
            if m < lo + k: stack.append(self.mth(lo + k, hi)); hi = lo + k
            else: stack.append(self.mth(lo, lo + k)); lo = lo + k
        return stack[::-1]

def verify_path(leaf_hash, index, size, path, root):
    if index >= size: return False
    fn, sn, r = index, size - 1, leaf_hash
    for p in path:
        if sn == 0: return False
        if (fn & 1) or fn == sn:
            r = sha(b"\x01" + p + r)
            if not (fn & 1):
                while not (fn & 1) and fn != 0: fn >>= 1; sn >>= 1
        else:
            r = sha(b"\x01" + r + p)
        fn >>= 1; sn >>= 1
    return sn == 0 and r == root

def other_size(leaf_hash, index, size, path, root):
    """Smallest other tree size at which the same path verifies for the same index, if any."""
    for n2 in list(range(size + 1, 2 * size + 2)) + list(range(size - 1, index, -1)):
        if verify_path(leaf_hash, index, n2, path, root): return n2
    return None


# ---- capsule_id pre-image: the stored line with its top-level capsule_id member removed ----
def strip_top_level_member(line, key):
    """Remove one top-level member from a compact JSON object given as bytes, by scanning."""
    needle = b'"' + key + b'":'
    depth = 0; i = 0; n = len(line); in_str = False
    while i < n:
        c = line[i]
        if in_str:
            if c == 0x5C: i += 2; continue
            if c == 0x22: in_str = False
            i += 1; continue
        if c == 0x22:
            if depth == 1 and line.startswith(needle, i):
                j = i + len(needle); d2 = 0; s2 = False            # walk the value
                while j < n:
                    ch = line[j]
                    if s2:
                        if ch == 0x5C: j += 2; continue
                        if ch == 0x22: s2 = False
                    elif ch == 0x22: s2 = True
                    elif ch in (0x7B, 0x5B): d2 += 1
                    elif ch in (0x7D, 0x5D):
                        if d2 == 0: break
                        d2 -= 1
                    elif ch == 0x2C and d2 == 0: break
                    j += 1
                if line[j] == 0x2C: return line[:i] + line[j + 1:]          # member, then comma
                if line[i - 1] == 0x2C: return line[:i - 1] + line[j:]      # last member
                return line[:i] + line[j:]                                  # only member
            in_str = True
        elif c in (0x7B, 0x5B): depth += 1
        elif c in (0x7D, 0x5D): depth -= 1
        i += 1
    return None


def jcs(o):  # sufficient for the signed payloads here: strings, integers, null, arrays, objects
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def run(base=BASE):
    checks = []
    def chk(cid, ok, detail=""): checks.append({"id": cid, "ok": bool(ok), "detail": detail})
    d = base + INDEX_DIR
    index_b = get(d + "index.json"); index = json.loads(index_b)
    signed = json.loads(get(d + "index.signed.json")); payload = signed["payload"]
    downloads = json.loads(get(d + "downloads.json"))
    didj = json.loads(get(DID_URL))
    vm = [v for v in didj["verificationMethod"] if v["id"].endswith(KEY_ID)]
    pub = base64.urlsafe_b64decode(vm[0]["publicKeyJwk"]["x"] + "==") if vm else b""
    chk("key.live-equals-pinned", hx(pub) == PINNED_KEY_SHA256, hx(pub)[:16])

    chk("index.sha256-equals-signed", hx(index_b) == payload["artifact"]["sha256"] == downloads["index_sha256"])
    def sig_ok(s):
        return (hx(jcs(s["payload"])) == s["signature"]["payload_sha256"]
                and ed25519_verify(pub, jcs(s["payload"]), bytes.fromhex(s["signature"]["sig_ed25519"])))
    chk("index.signature", sig_ok(signed))
    chk("index.signed-counts", payload["n_batches"] == len(index["batches"]) == len(payload["batches"])
        and payload["n_capsules_total"] == index["n_capsules_total"] == sum(b["n_capsules"] for b in index["batches"]))

    all_ids, batch_rows, n_ids_ok, n_lines = [], [], 0, 0
    samp = {"paths": 0, "verify_at_signed_size": 0, "also_verify_at_other_size": 0,
            "other_size_rejected_by_rule": 0, "other_index_at_signed_size_accepted": 0}
    for b, dl, sb in zip(index["batches"], downloads["batches"], payload["batches"]):
        name = dl["paths"]["record.json"].split("/")[-2]
        rec_b = get(base + dl["paths"]["record.json"]); rec = json.loads(rec_b)
        rsig = json.loads(get(base + dl["paths"]["record.signed.json"]))
        gz = get(base + dl["paths"]["capsules.jsonl.gz"]); lines = gzip.decompress(gz).split(b"\n")
        tail_ok = lines[-1] == b""; lines = lines[:-1]
        ids = []; ok_ids = 0
        for ln in lines:
            cid = json.loads(ln)["capsule_id"]; ids.append(cid)
            pre = strip_top_level_member(ln, b"capsule_id")
            ok_ids += pre is not None and hx(pre) == cid
        n_ids_ok += ok_ids; n_lines += len(lines)
        t = Tree([sha(b"\x00" + bytes.fromhex(c)) for c in ids]); root = t.root()
        n_signed = sb[1]
        row = {
            "batch": name, "n_signed": n_signed, "lines": len(lines), "root": root.hex(),
            "record-sha": hx(rec_b) == b["record_sha256"] == sb[3],
            "record-signature": sig_ok(rsig),
            "file-sha": hx(gz) == rec["capsules_file"]["sha256"] == b["capsules_sha256"],
            "count": tail_ok and len(lines) == rec["n_capsules"] == b["n_capsules"] == n_signed,
            "sorted-distinct": all(ids[i] < ids[i + 1] for i in range(len(ids) - 1)),
            "capsule-ids": ok_ids == len(lines),
            "root-match": root.hex() == rec["merkle_root"] == b["merkle_root"] == sb[2],
        }
        for k in ("record-sha", "record-signature", "file-sha", "count", "sorted-distinct", "capsule-ids", "root-match"):
            chk("batch.%s.%s" % (name, k), row[k])
        # tree-size rule on a deterministic sample of real audit paths
        n = len(ids); seed = int(hx((payload["artifact"]["sha256"] + name).encode())[:12], 16)
        for j in range(min(SAMPLE_PER_BATCH, n)):
            m = (seed + j * 2654435761) % n
            p = t.path(m); lh = t.L[m]; samp["paths"] += 1
            samp["verify_at_signed_size"] += verify_path(lh, m, n_signed, p, root)
            alt = other_size(lh, m, n, p, root)
            if alt is not None:
                samp["also_verify_at_other_size"] += 1
                samp["other_size_rejected_by_rule"] += (alt != n_signed)   # the rule: size must equal the signed count
            if n > 1:
                samp["other_index_at_signed_size_accepted"] += verify_path(lh, (m + 1) % n, n_signed, p, root)
        batch_rows.append(row); all_ids += ids

    u = sorted(all_ids)
    chk("index.union-distinct", len(set(u)) == len(u) == payload["n_capsules_total"])
    chk("index.index-root", Tree([sha(b"\x00" + bytes.fromhex(c)) for c in u]).root().hex() == index["index_root"] == payload["index_root"])
    br = sorted(r["root"] for r in batch_rows)
    chk("index.root-over-batch-roots", Tree([sha(b"\x00" + bytes.fromhex(c)) for c in br]).root().hex()
        == index["root_over_batch_merkle_roots"] == payload["root_over_batch_merkle_roots"])
    chk("size-rule.paths-verify-at-signed-size", samp["verify_at_signed_size"] == samp["paths"])
    chk("size-rule.other-size-rejected", samp["other_size_rejected_by_rule"] == samp["also_verify_at_other_size"])
    chk("size-rule.no-other-index-at-signed-size", samp["other_index_at_signed_size_accepted"] == 0)

    now = datetime.datetime.now(datetime.timezone.utc)
    as_of = datetime.datetime.strptime(index["as_of"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    failed = [c["id"] for c in checks if not c["ok"]]
    comparable = {"index_sha256": hx(index_b), "n_capsules_total": len(u), "capsule_ids_recomputed": n_ids_ok,
                  "batches": [[r["batch"], r["lines"], r["root"]] for r in batch_rows],
                  "checks": sorted([c["id"], c["ok"]] for c in checks), "size_rule_sample": samp}
    return {
        "schema": SCHEMA,
        "what_this_is": "A recomputation of the published capsule index from its public files by a second code path of the same organisation. It checks bytes, digests, roots, counts and signatures. It says nothing about whether any measurement is correct.",
        "run_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime": {"impl": IMPL, "python": platform.python_version(), "platform": platform.platform()},
        "source": base + INDEX_DIR,
        "index": {"as_of": index["as_of"], "age_days": round((now - as_of).total_seconds() / 86400, 2),
                  "chain_seq": index.get("chain_seq"), "gap_days": index.get("gap_days")},
        "outcome": "MATCH" if not failed else "MISMATCH",
        "checks_total": len(checks), "checks_matching": len(checks) - len(failed), "checks_not_matching": failed,
        "capsules": {"lines": n_lines, "capsule_ids_recomputed": n_ids_ok},
        "size_rule_sample": samp,
        "comparable": comparable,
        "comparable_sha256": hx(jcs(comparable)),
        "checks": checks,
    }


def main(argv):
    base = argv[argv.index("--base") + 1] if "--base" in argv else BASE
    try:
        rep = run(base)
    except Exception as e:  # unreachable source or malformed file: report it, never guess
        print(json.dumps({"schema": SCHEMA, "outcome": "SOURCE_UNREADABLE", "error": "%s: %s" % (type(e).__name__, e)}))
        return 2
    out = json.dumps(rep, indent=1, ensure_ascii=False)
    if "--out" in argv:
        open(argv[argv.index("--out") + 1], "w", encoding="utf-8").write(out + "\n")
    print(json.dumps({k: rep[k] for k in ("schema", "run_at", "outcome", "checks_total", "checks_matching",
                                          "checks_not_matching", "capsules", "size_rule_sample", "index",
                                          "comparable_sha256")}))
    return 0 if rep["outcome"] == "MATCH" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
