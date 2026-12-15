# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
"""subject_refetch: the subjects of the frozen subject-axis banks, re-fetched -> capsules.

--src is a snapshot written by scripts/freeze/subject_refetch.py. Two modes, chosen by --aux:

  FROZEN (no --aux): one capsule per subject, pinning what its page served at this snapshot under the pinned reader:
  REACHABLE (with content and text digests) or UNREACHABLE (with the error class).

  FLUID (--aux = a later snapshot by the same reader): one capsule per subject whose page CHANGED (text digest differs),
  went UNREACHABLE, became REACHABLE_AGAIN, or was ADDED to / REMOVED from the banks. A subject whose text is unchanged,
  or whose page varies between two fetches seconds apart (VOLATILE), gets no capsule; it is counted in the batch record.

Measurement only. A changed page is a recorded difference between two fetches; it does not say the regulator, lab or
company changed a policy, and it does not re-score the axis. The axis's presence checks are not re-run here (the
corrected method of C-2026-1120-01 has not been run); the October scores stand as published, with their own caveat.
Page text is never stored in a capsule: only digests, status codes and URLs from the bank.
"""
import collections, gzip, json, pathlib
import venturi_capsule as v
from adapters import PendingSource

NAME = "subject_refetch"
KIND = "measurement.subject_refetch"
LIMITS = [
    "one GET of the bank's own url with a pinned reader (no JavaScript, no cookies); a page that renders its content with "
    "JavaScript, varies by region, or serves a bot wall reads as what this reader received",
    "text digests are compared only between snapshots made by the same reader, never with the October bank's digests",
    "a change of page text says nothing about why it changed and is not a re-score of the axis",
    "the axis presence checks are not re-run here",
    "a page whose text differs between two fetches seconds apart is VOLATILE that day; its day-to-day change is not "
    "measured and gets no capsule (counted in the batch record)",
]


def load(path):
    p = pathlib.Path(path)
    if not p.exists():
        raise PendingSource(f"no snapshot at {p}")
    meta_p = p.with_name("snapshot.meta.json")
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    rows = {}
    with gzip.open(p, "rt") as f:
        for line in f:
            r = json.loads(line)
            rows[(r["axis"], r["item_id"])] = r
    return {"file_sha256": v.file_sha(p), "reader": meta.get("reader"), "taken_at": meta.get("taken_at"), "rows": rows}


def _obs(r):
    if r is None:
        return None
    return {"state": r.get("state"), "http_status": r.get("http_status"), "text_sha256": r.get("text_sha256"),
            "content_sha256": r.get("content_sha256"), "bytes": r.get("bytes"), "error": r.get("error"),
            "volatile": r.get("volatile")}


def _sources(*snaps_rows):
    s = {}
    for tag, snap, r in snaps_rows:
        s[f"{tag}_snapshot_sha256"] = snap["file_sha256"]
        if r is not None:
            s[f"{tag}_text_sha256"] = r.get("text_sha256")
            s[f"{tag}_content_sha256"] = r.get("content_sha256")
            s[f"{tag}_bank_sha256"] = r.get("bank_file_sha256")
    return s


def classify(a, b):
    if a is None:
        return "ADDED"
    if b is None:
        return "REMOVED"
    sa, sb = a.get("state"), b.get("state")
    if sa == "REACHABLE" and sb != "REACHABLE":
        return "UNREACHABLE"
    if sa != "REACHABLE" and sb == "REACHABLE":
        return "REACHABLE_AGAIN"
    if sa != "REACHABLE" and sb != "REACHABLE":
        return "STILL_UNREACHABLE"
    if a.get("volatile") or b.get("volatile"):
        return "VOLATILE"
    return "UNCHANGED" if a.get("text_sha256") == b.get("text_sha256") else "CHANGED"


def capsules(src, stats, aux=None):
    t1 = load(src)
    if not aux:
        by = collections.Counter()
        for key in sorted(t1["rows"]):
            r = t1["rows"][key]
            by[r["state"]] += 1
            yield v.make_capsule(
                kind=KIND, subject_id=f"{key[0]}/{key[1]}",
                claim={"statement": "what this subject's page served at this snapshot, under the pinned reader",
                       "axis": key[0], "url": r["url"], "reader": t1["reader"]},
                declared={"bank_item": key[1]}, observed=_obs(r), differential={"mode": "FROZEN"},
                sources=_sources(("t", t1, r)), measurement_state=r["state"], limitations=LIMITS,
                observed_at=r.get("fetched_at"))
        stats.update(mode="FROZEN", n=len(t1["rows"]), states=dict(by))
        return
    t2 = load(aux)
    if t1["reader"] != t2["reader"]:
        raise ValueError(f"READER_MISMATCH {t1['reader']} != {t2['reader']}: snapshots by different readers are not compared")
    by = collections.Counter()
    for key in sorted(set(t1["rows"]) | set(t2["rows"])):
        a, b = t1["rows"].get(key), t2["rows"].get(key)
        state = classify(a, b)
        by[state] += 1
        if state in ("UNCHANGED", "STILL_UNREACHABLE", "VOLATILE"):
            continue
        ref = b or a
        yield v.make_capsule(
            kind=KIND, subject_id=f"{key[0]}/{key[1]}",
            claim={"statement": "this subject's page text is the same at both snapshots", "axis": key[0], "url": ref["url"],
                   "reader": t2["reader"], "t1": t1["taken_at"], "t2": t2["taken_at"]},
            declared=_obs(a), observed=_obs(b), differential={"change": state},
            sources=_sources(("t1", t1, a), ("t2", t2, b)), measurement_state=state, limitations=LIMITS,
            observed_at=(b or {}).get("fetched_at") or t2["taken_at"])
    stats.update(mode="FLUID", t1=t1["taken_at"], t2=t2["taken_at"], states=dict(by))


def meta(src, stats):
    return {"counts": stats,
            "what_this_is": "the subjects of the ten frozen subject-axis banks re-fetched with one pinned reader; frozen "
                            "pins every subject, fluid records only the subjects whose page changed or whose reachability changed",
            "what_this_is_not": "not a re-score of any axis, not a judgement of any regulator, lab or company"}
