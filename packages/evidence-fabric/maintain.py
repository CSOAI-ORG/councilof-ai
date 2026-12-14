#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Claim maintenance for signed evidence batches: day 7, 30 and 90 re-reads of the same public surfaces.

    python3 maintain.py plan  ROOT                  write ROOT/<member>/<dir>/maintenance.json for every signed batch dir
    python3 maintain.py due   ROOT --today D        list the re-reads due on or before D that have not run
    python3 maintain.py pending ROOT --today D      read-only inventory of interrupted local work and downstream
                                                    signing/verification/publication requiring reconciliation
    python3 maintain.py run   ROOT --today D [--census-dir DIR]
                                                    re-run each due dir's probes into ROOT/<member>/<dir>.<check>/ and write an
                                                    UNSIGNED batch.json there (the signing step is separate, as for every batch)

A re-read uses the target files saved in the batch dir (release-targets.json, licence-targets.json, quotes.json,
a2a-card.txt, mcp-registry.txt) with the same probe code, so a difference is a difference in the surface.
Events that came from a one-off capture (garak report, openshell capture, SARIF, OASF validation, SAFE records) are
not re-read; they are listed as not_rereadable, never silently dropped.
A due check stays due until a complete local checkpoint validates. Existing invalid or interrupted output is
preserved for review. Local completion does not establish signing, verification, upload or recipient acceptance.
"""
import argparse, datetime, fcntl, glob, json, os, shutil, subprocess, sys, tempfile

import event as E

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
CHECKS = (("d7", 7), ("d30", 30), ("d90", 90))
REREADABLE = {"release-targets.json": ("probe/release_parity.py", "release.events.jsonl"),
              "licence-targets.json": ("probe/licence_parity.py", "licence.events.jsonl"),
              "quotes.json": ("probe/quote_reread.py", "quotes.events.jsonl")}
EXTRA = (("a2a-card.txt", "probe/a2a_card.py", "a2a.events.jsonl"), ("mcp-registry.txt", "probe/mcp_registry.py", "registry.events.jsonl"))
DOWNSTREAM_FILES = ("batch.signed.json", "batch.json.ots", "batch.ots.json", "batch.rekor.json", "verify.json")


def batch_dirs(root):
    return sorted(os.path.dirname(p) for p in glob.glob(os.path.join(root, "*", "*", "batch.signed.json")))


def plan(root):
    out = []
    for d in batch_dirs(root):
        if os.path.basename(d).split(".")[-1] in {c for c, _ in CHECKS}:
            continue  # a re-read dir is not itself scheduled
        b = _read_object(os.path.join(d, "batch.json"))
        t0 = _utc(b["as_of"])
        targets = [f for f in REREADABLE if os.path.exists(os.path.join(d, f))]
        extra = [x for x, _, _ in EXTRA if os.path.exists(os.path.join(d, x))]
        outs = {REREADABLE[k][1] for k in targets} | {o for x, _, o in EXTRA if x in extra}
        m = {"schema": "csoai.evidence-maintenance/0.1", "batch": os.path.relpath(d, root), "as_of": b["as_of"],
             "events_sha256": b["events_file"]["sha256"], "rereadable_targets": targets + extra,
             "not_rereadable": sorted({f for f in os.listdir(d) if f.endswith(".events.jsonl")} - outs),
             "checks": [{"check": c, "next_read_utc": (t0 + datetime.timedelta(days=n)).strftime("%Y-%m-%dT%H:%M:%SZ"), "state": "SCHEDULED"}
                        for c, n in CHECKS],
             "rule": "a due check stays due until a run completes it; a changed surface is a new event in a new signed batch, never an edit"}
        _write_json_atomic(os.path.join(d, "maintenance.json"), m)
        out.append(m)
    return out


def scheduled_rows(root, today):
    t = datetime.datetime.fromisoformat(today + "T23:59:59+00:00")
    rows = []
    for d in batch_dirs(root):
        mp = os.path.join(d, "maintenance.json")
        if not os.path.exists(mp):
            continue
        m = _read_object(mp)
        if m.get("batch") != os.path.relpath(d, root):
            raise ValueError("maintenance batch does not match its directory: " + mp)
        for c in m["checks"]:
            when = datetime.datetime.fromisoformat(c["next_read_utc"].replace("Z", "+00:00"))
            if when <= t:
                rows.append({"batch": m["batch"], "check": c["check"], "next_read_utc": c["next_read_utc"],
                             "state": "DUE_NOT_RUN" if when.date() < t.date() else "DUE"})
    return rows


def _paths(root, row):
    parts = row["batch"].split("/")
    if len(parts) != 2 or any(p in ("", ".", "..") for p in parts) or row["check"] not in dict(CHECKS):
        raise ValueError("invalid maintenance parent or check")
    src = os.path.join(root, *parts)
    dst = src + "." + row["check"]
    real_root = os.path.realpath(root)
    if any(os.path.commonpath((real_root, os.path.realpath(p))) != real_root for p in (src, dst)):
        raise ValueError("maintenance directory escapes root")
    return src, dst


def _read_object(path):
    if os.path.islink(path):
        raise ValueError("checkpoint file is a symlink: " + os.path.basename(path))
    with open(path, encoding="utf-8") as fh:
        value = json.load(fh)
    if not isinstance(value, dict):
        raise ValueError("expected JSON object: " + os.path.basename(path))
    return value


def _utc(value):
    parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("maintenance timestamp requires a timezone")
    return parsed.astimezone(datetime.timezone.utc)


def checkpoint(root, row, directory=None):
    """Validate existing local bytes with event.py; never sign, repair or upload them."""
    try:
        src, dst = _paths(root, row)
        directory = directory or dst
        if os.path.islink(directory):
            raise ValueError("checkpoint directory is a symlink")
        parent = _read_object(os.path.join(src, "batch.json"))
        plan_record = _read_object(os.path.join(src, "maintenance.json"))
        expected = {"batch": row["batch"], "check": row["check"], "scheduled_utc": row["next_read_utc"]}
        scheduled = (_utc(parent["as_of"]) + datetime.timedelta(days=dict(CHECKS)[row["check"]])).strftime("%Y-%m-%dT%H:%M:%SZ")
        if (plan_record.get("schema") != "csoai.evidence-maintenance/0.1"
                or plan_record.get("batch") != row["batch"]
                or plan_record.get("as_of") != parent["as_of"]
                or plan_record.get("events_sha256") != parent["events_file"]["sha256"]
                or scheduled != row["next_read_utc"]):
            raise ValueError("maintenance schedule does not bind the current parent/check/date")
        if not os.path.lexists(directory):
            return {"state": "MISSING", "errors": []}
        b = _read_object(os.path.join(directory, "batch.json"))
        if b.get("maintenance_of") != expected:
            raise ValueError("maintenance_of does not match parent/check/date")
        if _utc(b["as_of"]) < _utc(scheduled):
            raise ValueError("reread predates its scheduled check")
        if b["events_file"].get("name") != "events.jsonl":
            raise ValueError("checkpoint must reference its own events.jsonl")
        ep = os.path.join(directory, "events.jsonl")
        if os.path.islink(ep):
            raise ValueError("events.jsonl is a symlink")
        actual = E.batch_record(row["batch"].split("/")[0], ep, b["as_of"])
        for key in ("schema", "member_dir", "events_file", "state_counts", "event_ids", "event_schema", "fabric_version"):
            if E.jcs(b.get(key)) != E.jcs(actual[key]):
                raise ValueError("checkpoint does not match canonical events: " + key)
        if actual["events_file"]["n_events"] == 0:
            raise ValueError("checkpoint contains no reread events")
        outputs = {**{k: v[1] for k, v in REREADABLE.items()}, **{k: out for k, _, out in EXTRA}}
        targets = plan_record.get("rereadable_targets")
        if not isinstance(targets, list) or not targets or any(k not in outputs for k in targets):
            raise ValueError("maintenance plan has no supported reread targets")
        retained = []
        for target in targets:
            source = os.path.join(src, target)
            copied = os.path.join(directory, target)
            with open(source, "rb") as before, open(copied, "rb") as after:
                if before.read() != after.read():
                    raise ValueError("reread target differs from saved parent target: " + target)
            path = os.path.join(directory, outputs[target])
            if os.path.islink(path):
                raise ValueError("reread events are a symlink")
            for ev in E.read_jsonl(path):
                E.check_renderable(ev)
                retained.append(ev)
        retained.sort(key=lambda ev: ev["event_id"])
        if E.jcs(retained) != E.jcs(E.read_jsonl(ep)):
            raise ValueError("events.jsonl does not contain the complete retained probe outputs")
        return {"state": "LOCAL_COMPLETE", "errors": [], "events": actual["events_file"]["n_events"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return {"state": "INVALID", "errors": [str(exc)]}


def _staging_dirs(dst):
    return sorted(glob.glob(os.path.join(glob.escape(os.path.dirname(dst)), "." + glob.escape(os.path.basename(dst)) + ".pending-*")))


def due(root, today):
    rows = []
    for row in scheduled_rows(root, today):
        local = checkpoint(root, row)
        if local["state"] != "LOCAL_COMPLETE":
            rows.append({**row, "checkpoint": local})
    return rows


def pending(root, today):
    """Read-only handoff inventory. Artifact presence never proves external completion."""
    rows = []
    for row in scheduled_rows(root, today):
        _, dst = _paths(root, row)
        local = checkpoint(root, row)
        staging = [{"directory": os.path.relpath(p, root), "checkpoint": checkpoint(root, row, p)} for p in _staging_dirs(dst)]
        complete = local["state"] == "LOCAL_COMPLETE"
        interrupted = local["state"] == "INVALID" or bool(staging)
        rows.append({**row, "directory": os.path.relpath(dst, root), "checkpoint": local, "staging": staging,
                     "state": "DOWNSTREAM_RECONCILIATION_REQUIRED" if complete else ("LOCAL_REVIEW_REQUIRED" if interrupted else row["state"]),
                     "artifacts": {name: "PRESENT_UNVERIFIED" if os.path.lexists(os.path.join(dst, name)) else "ABSENT_LOCALLY" for name in DOWNSTREAM_FILES},
                     "signature_verification": "NOT_CHECKED", "upload_status": "UNVERIFIED", "recipient_acceptance": "UNMEASURED",
                     "next_action": ("Reconcile the exact batch with existing signer, verification and private destination records before any retry. Local absence does not prove an external attempt failed."
                                     if complete else "Inspect and preserve the existing output/staging bytes; resolve the listed binding or event errors before authorizing recovery. Do not overwrite or repeat external effects."
                                     if interrupted else "Run the scheduled reread using the existing maintenance command."),
                     "limits": "This inventory checks local batch integrity only. The cron does not retain a bound upload receipt; signing, verification, upload and acceptance are not established here."})
    return rows


def pending_summary(rows, limit=10):
    """Bounded log view; full inventory remains available through the same command."""
    counts = {}
    for row in rows:
        counts[row["state"]] = counts.get(row["state"], 0) + 1
    ordered = sorted(rows, key=lambda row: (row["state"] != "LOCAL_REVIEW_REQUIRED", row["directory"]))
    examples = [{"directory": row["directory"], "state": row["state"],
                 "errors": [error[:240] for error in row["checkpoint"]["errors"][:3]],
                 "staging_directories": len(row["staging"])} for row in ordered[:limit]]
    return {"counts": dict(sorted(counts.items())), "total": len(rows), "examples": examples,
            "omitted": max(0, len(rows) - limit),
            "next_action": "Inspect maintain.py pending without --summary for exact local and downstream reconciliation steps."}


def _write_json_atomic(path, value):
    fd, tmp = tempfile.mkstemp(prefix=".batch-", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(value, fh, indent=1, ensure_ascii=False, allow_nan=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _run_locked(root, today, census_dir):
    ran = []
    for r in due(root, today):
        src, dst = _paths(root, r)
        if r["checkpoint"]["state"] != "MISSING" or os.path.lexists(dst) or _staging_dirs(dst):
            ran.append({**r, "out": None, "state": "LOCAL_REVIEW_REQUIRED", "next_action": "Run maintain.py pending and reconcile retained output; no existing artifact was overwritten."})
            continue
        # The inventory includes the whole requested day; execution waits for the exact UTC instant.
        if _utc(r["next_read_utc"]) > datetime.datetime.now(datetime.timezone.utc):
            ran.append({**r, "out": None, "state": "NOT_YET_DUE",
                        "next_action": "Wait until next_read_utc before running the scheduled reread."})
            continue
        if any(os.path.exists(os.path.join(src, f)) for f, _, _ in EXTRA) and not census_dir:
            ran.append({**r, "out": None, "state": "CENSUS_DIR_REQUIRED"})
            continue
        stage = tempfile.mkdtemp(prefix="." + os.path.basename(dst) + ".pending-", dir=os.path.dirname(dst))
        for f, (probe, out) in REREADABLE.items():
            if os.path.exists(os.path.join(src, f)):
                shutil.copyfile(os.path.join(src, f), os.path.join(stage, f))
                with open(os.path.join(stage, out), "w") as fh:
                    subprocess.run([PY, os.path.join(HERE, probe), os.path.join(stage, f)], stdout=fh, check=True)
        for f, cmd, out in EXTRA:
            p = os.path.join(src, f)
            if os.path.exists(p) and census_dir:
                shutil.copyfile(p, os.path.join(stage, f))
                with open(p, encoding="utf-8") as fh:
                    arg = fh.read().strip()
                args = (["--card-url", arg, "--workdir", os.path.join(stage, "a2a")] if f == "a2a-card.txt"
                        else ["--name", arg, "--workdir", os.path.join(stage, "reg")])
                with open(os.path.join(stage, out), "w") as fh:
                    subprocess.run([PY, os.path.join(HERE, cmd), *args, "--census-dir", census_dir], stdout=fh, check=True)
        if not glob.glob(os.path.join(stage, "*.events.jsonl")):
            shutil.rmtree(stage)  # only this invocation's empty, unpublished staging directory
            ran.append({**r, "out": None, "state": "NOTHING_REREADABLE"}); continue
        member = r["batch"].split("/")[0]
        subprocess.run([PY, os.path.join(HERE, "batch.py"), stage, "--member", member,
                        "--as-of", datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")], check=True, capture_output=True)
        b = _read_object(os.path.join(stage, "batch.json"))
        b["maintenance_of"] = {"batch": r["batch"], "check": r["check"], "scheduled_utc": r["next_read_utc"]}
        _write_json_atomic(os.path.join(stage, "batch.json"), b)
        validated = checkpoint(root, r, stage)
        if validated["state"] != "LOCAL_COMPLETE":
            ran.append({**r, "out": None, "state": "LOCAL_REVIEW_REQUIRED", "checkpoint": validated,
                        "staging": os.path.relpath(stage, root), "next_action": "Inspect the retained staging checkpoint with maintain.py pending."})
            continue
        if os.path.lexists(dst):
            raise FileExistsError("maintenance output appeared during run; staging preserved: " + dst)
        os.rename(stage, dst)
        ran.append({**r, "out": os.path.relpath(dst, root), "checkpoint": validated, "state": "LOCAL_COMPLETE",
                    "events": b["events_file"]["n_events"], "states": b["state_counts"]})
    return ran


def run(root, today, census_dir):
    # One existing maintenance worker at a time; a crashed worker releases this lock.
    with open(os.path.join(root, ".maintenance.lock"), "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return [{"out": None, "state": "MAINTENANCE_ALREADY_RUNNING"}]
        return _run_locked(root, today, census_dir)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "due", "pending", "run"]); ap.add_argument("root")
    ap.add_argument("--today"); ap.add_argument("--census-dir")
    ap.add_argument("--summary", action="store_true", help="bounded read-only pending summary for the existing cron log")
    a = ap.parse_args(argv)
    if a.cmd != "plan" and not a.today:
        ap.error("--today is required for due, pending and run")
    if a.summary and a.cmd != "pending":
        ap.error("--summary is only available for pending")
    if a.cmd == "plan":
        print(json.dumps([{"batch": m["batch"], "checks": [c["next_read_utc"][:10] for c in m["checks"]], "rereadable": m["rereadable_targets"],
                           "not_rereadable": m["not_rereadable"]} for m in plan(a.root)], indent=1))
    elif a.cmd == "due":
        print(json.dumps(due(a.root, a.today), indent=1))
    elif a.cmd == "pending":
        rows = pending(a.root, a.today)
        print(json.dumps(pending_summary(rows) if a.summary else rows, indent=None if a.summary else 1))
    else:
        print(json.dumps(run(a.root, a.today, a.census_dir), indent=1))


if __name__ == "__main__":
    main()
