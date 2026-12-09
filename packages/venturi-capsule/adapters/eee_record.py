# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
"""eee_record: published evaluation results in Every Eval Ever (evaleval/EEE_datastore) -> capsules.

Two modes, chosen by --aux:

  FROZEN (no --aux): --src is one frozen manifest (scripts/freeze/hf_freeze.py). One capsule per evaluation record
  (*.json under data/). Where the record ships an instance-level sidecar (*_samples.jsonl) and that sidecar has been
  fetched into --src's sidecar cache, every evaluation_result whose score is a mean of instance scores is recomputed
  from the sidecar: MATCH or MISMATCH. A record with no sidecar, or a metric that is not a mean of instance scores,
  is UNCHECKABLE for recomputation and is still pinned by its content digest at the frozen commit. UNCHECKABLE is
  never a pass.

  FLUID (--aux = a later manifest): one capsule per record that was ADDED, CHANGED (record or per-item sidecar pin differs) or
  REMOVED between the two commits. Unchanged records get no capsule; they are counted in the batch record. Nothing is
  re-signed because a day passed.

Measurement only. A MISMATCH says the published aggregate does not equal the mean of the published per-item scores at
that commit; it does not say who is wrong, why, or that the result is false. Nothing here judges the benchmark, the
model or the submitter. The record's own text is never copied into the capsule; only digests, ids and numbers are.
"""
import collections, gzip, hashlib, json, math, pathlib, re
import venturi_capsule as v
from adapters import PendingSource

NAME = "eee_record"
KIND = "measurement.eee_record"
REPO = "evaleval/EEE_datastore"
TOL = 1e-6
LIMITS_FROZEN = [
    "recomputation checks one arithmetic relation only: published aggregate score = mean of the published per-item scores "
    "for the same evaluation_result_id (on a 0-100 scale when the metric declares one), within half a unit of the "
    "published value's last decimal place; it does not re-run the model, re-grade any item or test the benchmark's validity",
    "a MISMATCH can come from an aggregation rule this check does not model (weighting, per-category means, best-of-n, "
    "repeated samples per item); it says the two published numbers disagree under this rule, not that either is wrong",
    "a record without a per-item sidecar, or with a metric that is not a mean of per-item scores, is UNCHECKABLE, not a pass",
    "pinned at one Hugging Face commit; the record may have changed since (see the fluid capsules)",
    "the submitter's metadata is read as published and not verified",
]
LIMITS_FLUID = [
    "a recorded difference between two commits of the datastore; it does not say why the record changed and never judges intent",
    "join is by exact file path; a record moved to a new path reads as one REMOVED and one ADDED",
    "changes include record and per-item sidecar presence, content identity or byte length",
    "unchanged records carry no capsule; they are counted in the batch record",
]


def load_manifest(path):
    """{'commit', 'repo', 'rows': {path: {oid, size}}} from a frozen manifest (.jsonl or .jsonl.gz + .meta.json)."""
    p = pathlib.Path(path)
    if not p.exists():
        raise PendingSource(f"no frozen manifest at {p}")
    meta_p = p.with_name(p.name.split(".jsonl")[0] + ".meta.json")
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    op = gzip.open if p.name.endswith(".gz") else open
    rows = {}
    with op(p, "rt") as f:
        for line in f:
            r = json.loads(line)
            rows[r["path"]] = {"oid": r["oid"], "size": r["size"]}
    return {"commit": meta.get("commit"), "repo": meta.get("repo", REPO), "file_sha256": v.file_sha(p), "rows": rows,
            "sidecar_dir": meta.get("sidecar_dir"), "frozen_at": meta.get("frozen_at")}


def is_record(path):
    return path.startswith("data/") and path.endswith(".json")


def sidecar_path(path):
    return path[:-len(".json")] + "_samples.jsonl"


def _tol(pub):
    """Half a unit in the last published decimal place (a published 0.57 allows 0.565..0.575), floored at TOL."""
    r = repr(float(pub))
    if "e" in r or "." not in r:
        return TOL
    places = len(r.split(".")[1].rstrip("0"))
    return max(TOL, 0.5 * 10 ** -places) if places <= 6 else TOL


def _sample_mean(scores, sample_ids):
    """-> (mean, n_samples). n_samples is None when no sample_id repeats (flat mean, unchanged behaviour)."""
    if len(sample_ids) != len(scores) or any(s is None for s in sample_ids) or len(set(sample_ids)) == len(sample_ids):
        return sum(scores) / len(scores), None
    per = collections.defaultdict(list)
    for s, x in zip(sample_ids, scores):
        per[s].append(x)
    return sum(sum(v) / len(v) for v in per.values()) / len(per), len(per)


def recompute(record, sidecar_lines):
    """-> (state, per_result list). Pure.

    A result is compared only when (1) it has a numeric published score, (2) the sidecar has numeric per-item scores for
    the same evaluation_result_id, (3) the published sample count, where stated (score_details.uncertainty.num_samples),
    equals the number of per-item rows, and (4) the metric is a continuous or binary score. The per-item mean is put on
    the published scale when the metric declares max_score 100 and every per-item score lies in [0, 1]. Agreement is
    within half a unit of the published value's last decimal place. Anything else is UNCHECKABLE, never a pass.

    Repeated samples (several rows with the same sample_id, e.g. inspect_ai epochs) are reduced first: the mean score
    per sample_id, then the mean over samples. This is inspect_ai's default epochs reducer ("mean"). Without it, a sample
    whose epochs partly errored (rows missing) is under-weighted against complete samples, and the flat row mean drifts
    from the published value (EEE store at 7a8d7be: 4 Epoch AI records). Rows without a sample_id keep the flat mean."""
    by_id = collections.defaultdict(list)
    sid_by_id = collections.defaultdict(list)
    for r in sidecar_lines:
        by_id[r.get("evaluation_result_id")].append((r.get("evaluation") or {}).get("score"))
        sid_by_id[r.get("evaluation_result_id")].append(r.get("sample_id"))
    out = []
    for er in record.get("evaluation_results") or []:
        rid = er.get("evaluation_result_id")
        sd = er.get("score_details") or {}
        pub = sd.get("score")
        mc = er.get("metric_config") or {}
        scores = by_id.get(rid) or []
        rid_h = v.sha(str(rid).encode())
        def unc(reason):
            out.append({"result_id_sha256": rid_h, "state": "UNCHECKABLE", "reason": reason})
        if not isinstance(pub, (int, float)) or isinstance(pub, bool):
            unc("no numeric published score"); continue
        if not scores:
            unc("no per-item rows for this result id"); continue
        if mc.get("score_type") not in (None, "continuous", "binary") or any(not isinstance(x, (int, float)) or isinstance(x, bool) for x in scores):
            unc("metric is not a mean of numeric per-item scores"); continue
        n_pub = (sd.get("uncertainty") or {}).get("num_samples")
        if isinstance(n_pub, int) and n_pub != len(scores):
            unc(f"published sample count {n_pub} differs from {len(scores)} per-item rows"); continue
        mean, n_samples = _sample_mean(scores, sid_by_id.get(rid) or [])
        scale = 1
        if mc.get("max_score") in (100, 100.0) and all(0 <= x <= 1 for x in scores):
            scale = 100
        val = mean * scale
        tol = _tol(pub) * (1 if scale == 1 else 1)
        ok = math.isclose(val, pub, rel_tol=0, abs_tol=tol)
        out.append({"result_id_sha256": rid_h, "state": "MATCH" if ok else "MISMATCH",
                    "published": repr(float(pub)), "recomputed": "%.12f" % val, "scale": scale, "n_items": len(scores),
                    "abs_diff": "%.3e" % abs(val - pub), "tolerance": "%.1e" % tol})
        if n_samples is not None:
            out[-1].update(reducer="mean per sample_id, then mean over samples", n_samples=n_samples)
    states = {o["state"] for o in out}
    if "MISMATCH" in states:
        return "MISMATCH", out
    return ("MATCH" if states == {"MATCH"} else "UNCHECKABLE"), out


def _pinned_bytes(file, pin):
    """Read once; validate the bytes subsequently parsed, not just an earlier download."""
    if file.is_symlink() or not file.is_file():
        raise ValueError("cache entry is not a regular file")
    oid, size = pin.get("oid"), pin.get("size")
    if type(size) is not int or size < 0 or not isinstance(oid, str):
        raise ValueError("invalid source pin")
    if file.stat().st_size != size:
        raise ValueError("cached length differs from manifest")
    raw = file.read_bytes()
    if len(raw) != size:
        raise ValueError("cached length differs from manifest")
    if re.fullmatch(r"[0-9a-f]{40}", oid):
        got = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
    elif re.fullmatch(r"[0-9a-f]{64}", oid):
        got = hashlib.sha256(raw).hexdigest()
    else:
        raise ValueError("unsupported source pin")
    if got != oid:
        raise ValueError("cached digest differs from manifest")
    return raw


def _frozen_capsule(m, path, cache):
    row = m["rows"][path]
    sc = sidecar_path(path)
    rec_file = cache / path if cache else None
    sc_file = cache / sc if cache else None
    sources = {"record_oid": row["oid"], "manifest_sha256": m["file_sha256"], "commit": m["commit"]}
    if sc not in m["rows"]:
        state, diff = "UNCHECKABLE", {"recompute": "UNCHECKABLE", "reason": "record ships no per-item sidecar"}
    elif not (rec_file and rec_file.exists() and sc_file and sc_file.exists()):
        state, diff = "UNCHECKABLE", {"recompute": "UNCHECKABLE", "reason": "sidecar listed but not fetched in this run"}
        sources["sidecar_oid"] = m["rows"][sc]["oid"]
    else:
        sources["sidecar_oid"] = m["rows"][sc]["oid"]
        try:
            record_bytes = _pinned_bytes(rec_file, row)
            sidecar_bytes = _pinned_bytes(sc_file, m["rows"][sc])
            record = json.loads(record_bytes.decode("utf-8"))
            lines = [json.loads(l) for l in sidecar_bytes.decode("utf-8").splitlines() if l.strip()]
        except (OSError, ValueError):
            state, diff = "UNCHECKABLE", {"recompute": "UNCHECKABLE", "reason": "cached source bytes failed pin or parse check"}
        else:
            state, per = recompute(record, lines)
            diff = {"recompute": state, "results": per}
            sources.update(record_sha256=v.sha(record_bytes), sidecar_sha256=v.sha(sidecar_bytes))
    return v.make_capsule(
        kind=KIND, subject_id=f"hf://datasets/{m['repo']}@{m['commit']}/{path}",
        claim={"statement": "the published aggregate score equals the mean of the published per-item scores",
               "frozen_commit": m["commit"]},
        declared={"record_oid": row["oid"], "record_bytes": row["size"]},
        observed={"sidecar_present": sc in m["rows"]}, differential=diff, sources=sources,
        measurement_state=state, limitations=LIMITS_FROZEN, observed_at=m.get("frozen_at"))


def _fluid_capsule(t1, t2, path):
    a, b = t1["rows"].get(path), t2["rows"].get(path)
    sc = sidecar_path(path)
    sa, sb = t1["rows"].get(sc), t2["rows"].get(sc)
    state = "ADDED" if a is None else "REMOVED" if b is None else "CHANGED"
    return v.make_capsule(
        kind=KIND, subject_id=f"hf://datasets/{t2['repo']}/{path}",
        claim={"statement": "this evaluation record and its per-item sidecar have identical pins at both commits",
               "t1_commit": t1["commit"], "t2_commit": t2["commit"]},
        declared={"oid": a and a["oid"], "bytes": a and a["size"], "sidecar": sa},
        observed={"oid": b and b["oid"], "bytes": b and b["size"], "sidecar": sb},
        differential={"change": state, "record_changed": a != b, "sidecar_changed": sa != sb},
        sources={"t1_manifest_sha256": t1["file_sha256"], "t2_manifest_sha256": t2["file_sha256"],
                 "t1_oid": a and a["oid"], "t2_oid": b and b["oid"],
                 "t1_sidecar_oid": sa and sa["oid"], "t2_sidecar_oid": sb and sb["oid"]},
        measurement_state=state, limitations=LIMITS_FLUID, observed_at=t2.get("frozen_at"))


def capsules(src, stats, aux=None):
    t1 = load_manifest(src)
    recs1 = [p for p in t1["rows"] if is_record(p)]
    if not aux:
        cache = pathlib.Path(t1["sidecar_dir"]) if t1.get("sidecar_dir") else None
        by = collections.Counter()
        stats.update(mode="FROZEN", commit=t1["commit"], n_records=len(recs1),
                     n_with_sidecar=sum(1 for p in recs1 if sidecar_path(p) in t1["rows"]))
        for p in sorted(recs1):
            c = _frozen_capsule(t1, p, cache)
            by[c["measurement_state"]] += 1
            yield c
        stats["states"] = dict(by)
        return
    t2 = load_manifest(aux)
    recs2 = {p for p in t2["rows"] if is_record(p)}
    s1 = set(recs1)
    changed = sorted(p for p in s1 & recs2
                     if t1["rows"][p] != t2["rows"][p]
                     or t1["rows"].get(sidecar_path(p)) != t2["rows"].get(sidecar_path(p)))
    added, removed = sorted(recs2 - s1), sorted(s1 - recs2)
    stats.update(mode="FLUID", t1_commit=t1["commit"], t2_commit=t2["commit"], n_t1=len(s1), n_t2=len(recs2),
                 n_added=len(added), n_removed=len(removed), n_changed=len(changed),
                 n_unchanged=len(s1 & recs2) - len(changed))
    for p in added + removed + changed:
        yield _fluid_capsule(t1, t2, p)


def meta(src, stats):
    return {"source": {"repo": REPO, **{k: stats.get(k) for k in ("commit", "t1_commit", "t2_commit")}},
            "counts": {k: stats[k] for k in stats if k.startswith("n_") or k in ("mode", "states")},
            "what_this_is": "one capsule per published evaluation record (frozen) or per record that changed between "
                            "two commits (fluid), in the Every Eval Ever datastore",
            "what_this_is_not": "not a re-run of any model, not a grade of any benchmark, not an endorsement, "
                                "not a judgement of any submitter"}
