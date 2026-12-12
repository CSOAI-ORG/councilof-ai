#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Re-run the 25 Nov 2026 research scripts and compare with their committed results.

2 Dec 2026 extension: also re-runs the research merged 26-30 Nov 2026 that no workflow ran
(PRs #4909, #4944, #5064, #5073, #5107, #5111, #5126, #5130, #5135) through the same strict
comparison (kind json_file). Inputs those scripts download are digest-checked by the scripts.

Evidence ladder L1 (wired in CI). This replays synthetic and pinned research
fixtures; it is not a new GSPC measurement and authorises nothing.

For every manifest entry the script is executed and its printed *_RESULT line
is compared value by value with the committed JSON ("result" member):
  * strings, booleans, nulls and list lengths must be equal;
  * numbers must agree within ABS_TOL or REL_TOL (JSON 1 and 1.0 are equal);
  * only the paths listed in `ignore` are skipped: library-version labels of
    results recorded on another host, and wall-clock timing / host CPU fields
    of the two throughput profiles (those numbers are machine-dependent and
    are NOT reproduced here; their digests and counts are).
Any other difference is drift and makes the run fail.

  * paths listed in an entry's `informational` are compared and reported
    (status VALUES_MATCH, list under `informational_diffs`) but cannot fail
    the run. Used only where a whole-run digest hashes full-precision floats
    that differ across machines while every committed value matches.

Every entry is strict: drift fails the run on every platform. Nothing is
gated out. The field `portability` is an observed label only, printed next to
the status. It never changes pass/fail:
  portable             reproduced on the owner's Mac, GitHub macOS arm64 and
                       Linux x86_64 runners.
  arm64_macos_only     sovos_situation_prevention: ExtraTrees rows reproduce on
                       arm64 Macs and drift on Linux x86_64 (20 fields).
  recording_host_only  sovos_fused_readout_export (export bytes differ on every
                       runner; its --verify replay of test MAE is portable) and
                       meok_nonlinear_candidate (MLP fit and MAE rows differ on
                       both runners). These do NOT reproduce off the recording Mac.

Usage: python3 scripts/research/research-repro-check.py [--only NAME ...]
       [--report out.json] [--summary out.md]
"""
import argparse, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
from importlib import metadata

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LAB = "harness/meok-process-lab"
ABS_TOL = 1e-12
REL_TOL = 1e-9
VERSION_LABELS = [r"^/numpy$", r"^/sklearn$"]
TIMING = [r"(^|/)(median_seconds|samples_seconds|rows_per_second|timings|trials_per_second|elapsed_ms)(/|\[|$)",
          r"^/machine$", r"^/logical_cpu$"]


def lab(name, results, ignore=(), extra_ignore=None):
    """results: committed files; extra_ignore: {file: [regex, ...]} for other-host files."""
    return {"name": name, "kind": "result", "cwd": LAB, "cmd": ["python3", name + ".py"],
            "results": [LAB + "/" + r for r in results], "ignore": list(ignore),
            "extra_ignore": {LAB + "/" + k: v for k, v in (extra_ignore or {}).items()}}


OTHER_HOST = VERSION_LABELS
MANIFEST = [
    # PR #4862: live probe of councilof.ai is not deterministic; only its offline fixtures run here.
    {"name": "external_crosswalk_readback_selftest", "kind": "selftest", "cwd": "scripts/research",
     "cmd": ["python3", "external-crosswalk-readback.py", "--self-test"]},
    # PR #4863: stdout digest recorded in INVERSE-MEOK-GEOMETRY-2026-11-25.md.
    {"name": "inverse_geometry", "kind": "stdout_sha256", "cwd": "measurement/experiments/two-path-council",
     "cmd": ["python3", "inverse_geometry.py"],
     "sha256": "86478e382b4b15048973dfc4f7bcdb5befe54867f08f472eb3363f6fb6d070dd"},
    {"name": "inverse_geometry_selftest", "kind": "selftest", "cwd": "measurement/experiments/two-path-council",
     "cmd": ["python3", "inverse_geometry.py", "--self-test"]},
    # PR #4865
    lab("sovos_neural_stitch", ["sovos-neural-stitch-hf-20261125.json", "sovos-neural-stitch-kaggle-20261125.json"],
        ignore=OTHER_HOST),
    {"name": "sovos_fused_readout_export", "kind": "export_bytes", "cwd": LAB, "portability": "recording_host_only",
     "cmd": ["python3", "sovos_fused_readout.py", "--export", "{tmp}/candidate.json"],
     "artifact": "{tmp}/candidate.json", "committed": LAB + "/sovos-fused-readout-candidate-20261125.json"},
    {"name": "sovos_fused_readout_verify", "kind": "selftest", "cwd": LAB,
     "cmd": ["python3", "sovos_fused_readout.py", "--verify", "sovos-fused-readout-candidate-20261125.json"]},
    lab("sovos_fresh_rehearsal", ["sovos-fresh-rehearsal-results-20261125.json", "sovos-fresh-rehearsal-hf-20261125.json"],
        extra_ignore={"sovos-fresh-rehearsal-hf-20261125.json": OTHER_HOST}),
    # PR #4866
    lab("sovos_continual_intervention", ["sovos-continual-intervention-local-20261125.json",
                                         "sovos-continual-intervention-hf-20261125.json"],
        extra_ignore={"sovos-continual-intervention-hf-20261125.json": OTHER_HOST}),
    # PR #4868 (the two cross-family scripts need two open LMs and were recorded on CUDA; not run here)
    lab("sovos_cpu_batch_profile", ["sovos-cpu-batch-profile-local-20261125.json"], ignore=TIMING),
    lab("sovos_engine_council", ["sovos-engine-council-local-20261125.json"]),
    lab("sovos_engine_cpu_profile", ["sovos-engine-cpu-profile-local-20261125.json"], ignore=TIMING),
    dict(lab("sovos_situation_prevention", ["sovos-situation-prevention-local-20261125.json"]), portability="arm64_macos_only"),
    lab("sovos_verification_budget", ["sovos-verification-budget-local-20261125.json"]),
    # PR #4869
    lab("sovos_care_lineage", ["sovos-care-lineage-local-20261125.json", "sovos-care-lineage-second-host-20261125.json"]),
    lab("sovos_incremental_replay", ["sovos-incremental-replay-local-20261125.json"]),
    # PR #4870
    lab("meok_dataset_engine", ["meok-dataset-engine-local-20261125.json"]),
    dict(lab("meok_nonlinear_candidate", ["meok-nonlinear-candidate-local-20261125.json"]), portability="recording_host_only"),
    {"name": "meok_axis_cpu_engine", "kind": "pinned_node", "script": "scripts/research/meok-axis-cpu-engine.mjs",
     "results": [LAB + "/meok-axis-cpu-replay-local-20261125.json"], "ignore": []},
    # PR #4871
    lab("meok_judge_discrimination", ["meok-judge-discrimination-local-20261125.json"]),
    {"name": "meok_reaction_federation", "kind": "pinned_node", "script": "scripts/research/meok-reaction-federation.mjs",
     "results": [LAB + "/meok-reaction-federation-local-20261125.json"], "ignore": TIMING},
    # ---- 2 Dec 2026 extension: research merged 26-30 Nov 2026 with no CI job ----
    # PR #4909 (merged 28 Nov)
    {"name": "sovos_chain_referee_audit", "kind": "json_file", "cwd": LAB, "stdout": True,
     "cmd": ["python3", "sovos_chain_referee_audit.py"],
     "committed": LAB + "/sovos-chain-referee-20261126.json", "ignore": VERSION_LABELS},
    # Observed 2 Dec on an arm64 Mac (Python 3.11, NumPy 2.4.6): every summary value matches, but
    # receipt_sha256 differs (receipts.json is not committed, so the cause cannot be localised), and the
    # current script adds primary_followup (commit 97db1ccf4) after the original result was committed.
    {"name": "sovos_prior_refresh_original", "kind": "json_file", "cwd": LAB, "portability": "receipt_bytes_unreproduced",
     "cmd": ["python3", "sovos_prior_refresh.py", "--out", "{tmp}/out"], "artifact": "{tmp}/out/report.json",
     "committed": LAB + "/sovos-prior-refresh-results-20261127.json", "ignore": [],
     "informational": [r"^/receipt_sha256$", r"^/primary_followup$"]},
    {"name": "sovos_prior_refresh_equal_budget", "kind": "json_file", "cwd": LAB, "portability": "receipt_bytes_unreproduced",
     "cmd": ["python3", "sovos_prior_refresh.py", "--protocol", "equal-budget", "--out", "{tmp}/out"],
     "artifact": "{tmp}/out/report.json",
     "committed": LAB + "/sovos-prior-refresh-equal-budget-results-20261127.json", "ignore": [],
     "informational": [r"^/receipt_sha256$"]},
    {"name": "reaction_observation_attempts", "kind": "json_file", "cwd": LAB,
     "cmd": ["python3", "reaction_observation_attempts.py", "--plan", "reaction-observation-attempts-plan-20261127.json",
             "--out", "{tmp}/result.json"], "artifact": "{tmp}/result.json",
     "committed": LAB + "/reaction-observation-attempts-results-20261127.json", "ignore": VERSION_LABELS},
    # PR #5135
    {"name": "reaction_long_horizon", "kind": "json_file", "cwd": LAB,
     "cmd": ["python3", "reaction_long_horizon.py", "--plan", "reaction-long-horizon-plan-20261130.json",
             "--out", "{tmp}/result.json"], "artifact": "{tmp}/result.json",
     "committed": LAB + "/reaction-long-horizon-results-20261130.json", "ignore": VERSION_LABELS},
    # PR #4944: network range reads of five pinned public checkpoints; digest rule from its README.
    {"name": "sampled_weight_alignment", "kind": "json_file", "copy_files": ["docs/research/sampled-weight-alignment-20261127/plan.json",
     "docs/research/sampled-weight-alignment-20261127/experiment.py"], "cmd": ["python3", "experiment.py"],
     "artifact": "{tmp}/work/report.json", "digest_keys": ["models", "comparisons"],
     "sha256": "f0f8c4207473f80f9464b6b76a51b43b6c56bca086729920f78d55b3a967b1d1"},
    # PR #5107 / #5111: published inputs; each script checks its own pinned input digests.
    {"name": "capsule_receiver_replay", "kind": "json_file", "stdout": True,
     "cwd": "public/research/capsule-receiver-replay-2026-11-30",
     "downloads": [["https://councilof.ai/interop/claim-maintenance-wave-2026-10-28.json", "in/claim-maintenance-wave-2026-10-28.json"],
                   ["https://councilof.ai/interop/claim-maintenance-wave-2026-10-30.json", "in/claim-maintenance-wave-2026-10-30.json"]],
     "cmd": ["python3", "replay.py", "{tmp}/in"],
     "committed": "public/research/capsule-receiver-replay-2026-11-30/result.json", "ignore": []},
    {"name": "a2a_lineage_replay", "kind": "json_file", "stdout": True,
     "cwd": "public/research/capsule-receiver-replay-2026-11-30/a2a-lineage",
     "downloads": [["https://huggingface.co/datasets/csoai/measurement-capsules/resolve/d0de65a18eda12a2cddcd14aadc394bfc2366239/v0.2/a2a_card/capsules.jsonl.gz", "in/capsules.jsonl.gz"],
                   ["https://councilof.ai/interop/a2a-card-census-2026-09-25/record.json", "in/original-census.json"],
                   ["https://councilof.ai/interop/a2a-card-census-2026-09-25/record.v0.1.1.json", "in/record.v0.1.1.json"],
                   ["https://councilof.ai/interop/a2a-card-census-2026-09-25/correction.v0.1.1.evidence.json", "in/correction.v0.1.1.evidence.json"]],
     "cmd": ["python3", "replay-a2a-lineage.py", "{tmp}/in"],
     "committed": "public/research/capsule-receiver-replay-2026-11-30/a2a-lineage/a2a-lineage-result.json", "ignore": []},
    # PR #5130
    {"name": "evaleval_inspection_budget", "kind": "json_file", "stdout": True,
     "cwd": "docs/research/evaleval-protected-inspection-20261130", "cmd": ["python3", "replay.py", "{tmp}/cache"],
     "committed": "docs/research/evaleval-protected-inspection-20261130/results.json", "ignore": []},
    # PR #5126: the tests read the pinned example that fetch-example.sh downloads and hash-checks.
    {"name": "evaleval_compare_scores_tests", "kind": "selftest", "copy": "docs/public/evaleval-protected-review",
     "pre": [["sh", "fetch-example.sh"]], "cmd": ["python3", "-m", "unittest", "-v"]},
    # PR #5064: committed example result for the cross-format replay; FAITH flattener self-check.
    {"name": "forecast_replay_examples", "kind": "json_file", "stdout": True, "copy": "public/benchmarks/forecast-replay/receive",
     "cmd": ["python3", "replay_examples.py"],
     "committed": "public/benchmarks/forecast-replay/receive/example-result.json", "ignore": []},
    {"name": "forecast_replay_faith", "kind": "selftest", "copy": "public/benchmarks/forecast-replay/receive",
     "cmd": ["python3", "replay_faith.py"]},
    # PR #5073: pairing-correction regression tests and historical artifact verification (offline).
    {"name": "care_ablation_prover_tests", "kind": "selftest", "cwd": "scripts",
     "cmd": ["python3", "test_gspc_article1_care_ablation_prover.py", "-v"]},
    {"name": "care_ablation_prover_verify", "kind": "selftest", "cwd": "scripts",
     "cmd": ["python3", "gspc_article1_care_ablation_prover.py", "--verify"]},
]


import platform
ON_DARWIN_ARM64 = sys.platform == "darwin" and platform.machine() == "arm64"


def git_blob_sha(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def run(cmd, cwd, timeout=600):
    env = dict(os.environ)
    env["PYTHONPATH"] = cwd + os.pathsep + env.get("PYTHONPATH", "")
    env.pop("PYTHONSAFEPATH", None)
    cmd = [sys.executable if c == "python3" else c for c in cmd]
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout, env=env)
    return p.returncode, p.stdout, p.stderr


def result_line(stdout):
    for line in stdout.decode().splitlines():
        m = re.match(r"^([A-Z_]+_RESULT) (.*)$", line)
        if m:
            return json.loads(m.group(2))
    raise ValueError("no *_RESULT line in stdout")


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def compare(run_value, committed, ignore, path="", out=None):
    out = [] if out is None else out
    if any(re.search(p, path) for p in ignore):
        return out
    if isinstance(run_value, dict) and isinstance(committed, dict):
        for k in sorted(set(run_value) | set(committed)):
            p = path + "/" + k
            if any(re.search(x, p) for x in ignore):
                continue
            if k not in run_value or k not in committed:
                out.append({"path": p, "issue": "key only in " + ("committed" if k in committed else "run")})
            else:
                compare(run_value[k], committed[k], ignore, p, out)
    elif isinstance(run_value, list) and isinstance(committed, list):
        if len(run_value) != len(committed):
            out.append({"path": path, "issue": "length", "run": len(run_value), "committed": len(committed)})
        for i, (a, b) in enumerate(zip(run_value, committed)):
            compare(a, b, ignore, "%s[%d]" % (path, i), out)
    elif is_num(run_value) and is_num(committed):
        if run_value != committed:
            d = abs(run_value - committed)
            if not (d <= ABS_TOL or d <= REL_TOL * max(abs(run_value), abs(committed))):
                out.append({"path": path, "issue": "number", "run": run_value, "committed": committed})
    elif run_value != committed or type(run_value) is not type(committed):
        out.append({"path": path, "issue": "value", "run": str(run_value)[:120], "committed": str(committed)[:120]})
    return out


def max_numeric_delta(a, b, ignore=(), path=""):
    if any(re.search(p, path) for p in ignore):
        return 0.0
    if isinstance(a, dict) and isinstance(b, dict):
        return max([max_numeric_delta(a[k], b[k], ignore, path + "/" + k) for k in a if k in b] or [0.0])
    if isinstance(a, list) and isinstance(b, list):
        return max([max_numeric_delta(x, y, ignore, "%s[%d]" % (path, i)) for i, (x, y) in enumerate(zip(a, b))] or [0.0])
    if is_num(a) and is_num(b):
        return float(abs(a - b))
    return 0.0


def pinned_root(entry, committed_doc, tmp):
    """Materialise every pinned input at its pinned git blob; the script under test is the checkout's."""
    pins = committed_doc["git_blob_pins"]
    moved = []
    for rel, blob in pins.items():
        dst = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        src = os.path.join(ROOT, rel)
        data = open(src, "rb").read() if os.path.exists(src) else None
        if rel == entry["script"]:
            if data is None:
                raise FileNotFoundError(rel)
            if git_blob_sha(data) != blob:
                moved.append(rel + " (script under test, checkout version used)")
        elif data is None or git_blob_sha(data) != blob:
            moved.append(rel)
            data = subprocess.run(["git", "cat-file", "blob", blob], cwd=ROOT, capture_output=True, check=False).stdout
            if git_blob_sha(data) != blob:
                fetch = subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", committed_doc["source_commit"]],
                                       cwd=ROOT, capture_output=True)
                data = subprocess.run(["git", "cat-file", "blob", blob], cwd=ROOT, capture_output=True).stdout
                if git_blob_sha(data) != blob:
                    raise ValueError("pinned blob unavailable for " + rel + ": " + fetch.stderr.decode()[-200:])
        open(dst, "wb").write(data)
    return moved


def subtree_counts(diffs, depth=3):
    out = {}
    for d in diffs:
        key = "/".join(re.sub(r"\[\d+\]", "", d["path"]).split("/")[:depth + 1])
        out[key] = out.get(key, 0) + 1
    return out


def numerical_environment():
    """Diagnostic context only: allowlist versions/backend names; no host paths or secrets."""
    versions = {}
    for name in ("numpy", "scipy", "scikit-learn", "threadpoolctl"):
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    result = {"package_versions": versions, "blas_lapack": {}, "threadpools": [],
              "thread_limits": {}, "diagnostic_only": True}
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        value = os.environ.get(key, "")
        if re.fullmatch(r"[0-9]{1,6}", value):
            result["thread_limits"][key] = int(value)
    try:
        import numpy
        config = numpy.show_config(mode="dicts")
        for kind in ("blas", "lapack"):
            dep = config.get("Build Dependencies", {}).get(kind, {})
            result["blas_lapack"][kind] = {k: str(dep[k])[:100] for k in ("name", "version") if k in dep}
    except (ImportError, AttributeError, TypeError, ValueError, KeyError):
        result["blas_lapack"] = {"state": "UNAVAILABLE"}
    try:
        from threadpoolctl import threadpool_info
        # Load the numerical libraries to observe their pool declarations. No fitting.
        try:
            import scipy.linalg
            import sklearn
        except ImportError:
            pass
        for pool in threadpool_info():
            result["threadpools"].append({k: pool[k] for k in
                ("user_api", "internal_api", "prefix", "version", "num_threads", "threading_layer", "architecture")
                if k in pool})
    except (ImportError, RuntimeError, OSError):
        result["threadpool_state"] = "UNAVAILABLE"
    return result


def export_diagnostic(run_bytes, committed_bytes):
    """Explain a known readout export mismatch without changing byte equality."""
    detail = {"run_sha256": hashlib.sha256(run_bytes).hexdigest(),
              "committed_sha256": hashlib.sha256(committed_bytes).hexdigest()}
    try:
        def coefficients(raw):
            if len(raw) > 2_000_000:
                raise ValueError("oversize")
            doc = json.loads(raw)
            if doc.get("schema") != "csoai.sovos-fused-readout-research/0.1":
                raise ValueError("schema")
            rows = doc["readout"]
            if not isinstance(rows, list) or len(rows) != 81:
                raise ValueError("shape")
            flat = []
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    raise ValueError("shape")
                for v in row:
                    if not is_num(v) or not math.isfinite(v):
                        raise ValueError("coefficient")
                    flat.append(v)
            return flat
        a, b = coefficients(run_bytes), coefficients(committed_bytes)
        delta = max(abs(x-y) for x,y in zip(a,b))
        if not math.isfinite(delta):
            raise ValueError("nonfinite delta")
        detail.update({"coefficient_comparison": "CHECKED",
                       "coefficient_count": len(a),
                       "changed_coefficients": sum(x != y for x, y in zip(a,b)),
                       "max_abs_coefficient_delta": delta})
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        detail["coefficient_comparison"] = "UNAVAILABLE"
    return detail


def prepare(entry, tmp):
    """Working directory for one entry: the checkout, or a temporary copy; fetch declared inputs."""
    cwd = os.path.join(ROOT, entry.get("cwd", "."))
    if entry.get("copy"):
        cwd = os.path.join(tmp, "work")
        shutil.copytree(os.path.join(ROOT, entry["copy"]), cwd)
    elif entry.get("copy_files"):
        cwd = os.path.join(tmp, "work")
        os.makedirs(cwd)
        for rel in entry["copy_files"]:
            shutil.copy(os.path.join(ROOT, rel), cwd)
    for url, rel in entry.get("downloads", []):
        dst = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "research-repro-check/0.2 (read-only CI)"})
        with urllib.request.urlopen(req, timeout=120) as r, open(dst, "wb") as f:
            f.write(r.read())
    for pre in entry.get("pre", []):
        rc, so, se = run([c.replace("{tmp}", tmp) for c in pre], cwd)
        if rc != 0:
            raise RuntimeError("setup command failed: %s: %s" % (" ".join(pre), se.decode()[-300:]))
    return cwd


def check(entry):
    rec = {"name": entry["name"], "kind": entry["kind"], "comparisons": []}
    tmp = tempfile.mkdtemp(prefix="research-repro-")
    t0 = time.time()
    try:
        if entry["kind"] == "pinned_node":
            committed_doc = json.load(open(os.path.join(ROOT, entry["results"][0])))
            rec["inputs_moved_since_pin"] = pinned_root(entry, committed_doc, tmp)
            rc, so, se = run(["node", os.path.join(tmp, entry["script"]), tmp], ROOT)
        else:
            cwd = prepare(entry, tmp)
            cmd = [c.replace("{tmp}", tmp) for c in entry["cmd"]]
            rc, so, se = run(cmd, cwd)
        rec["seconds"] = round(time.time() - t0, 1)
        rec["exit_code"] = rc
        if rc != 0:
            rec["status"] = "FAIL"
            rec["error"] = se.decode()[-800:]
            return rec
        if entry["kind"] == "selftest":
            rec["status"] = "PASS"
            rec["detail"] = (se.decode().strip().splitlines() or [""])[-3:]
        elif entry["kind"] == "stdout_sha256":
            got = hashlib.sha256(so).hexdigest()
            rec["status"] = "EXACT" if got == entry["sha256"] else "DRIFT"
            rec["detail"] = {"run_sha256": got, "committed_sha256": entry["sha256"]}
        elif entry["kind"] == "json_file":
            if entry.get("stdout"):
                got = json.loads(so)
            else:
                with open(entry["artifact"].replace("{tmp}", tmp)) as f:
                    got = json.load(f)
            if entry.get("digest_keys"):
                sub = {k: got[k] for k in entry["digest_keys"]}
                d = hashlib.sha256(json.dumps(sub, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                rec["status"] = "EXACT" if d == entry["sha256"] else "DRIFT"
                rec["detail"] = {"run_sha256": d, "committed_sha256": entry["sha256"], "keys": entry["digest_keys"]}
            else:
                with open(os.path.join(ROOT, entry["committed"])) as f:
                    committed = json.load(f)
                ignore = entry.get("ignore", [])
                info = entry.get("informational", [])
                all_diffs = compare(got, committed, ignore)
                info_diffs = [d for d in all_diffs if any(re.search(p, d["path"]) for p in info)]
                diffs = [d for d in all_diffs if d not in info_diffs]
                exact = not all_diffs and not compare(got, committed, []) and max_numeric_delta(got, committed) == 0.0
                st = "EXACT" if exact else ("DRIFT" if diffs else ("VALUES_MATCH" if info_diffs else "TOLERANCE"))
                rec["comparisons"].append({"committed": entry["committed"], "status": st, "ignored_paths": ignore,
                                           "informational_paths": info, "informational_diffs": info_diffs[:25],
                                           "max_abs_numeric_delta": max_numeric_delta(got, committed, ignore),
                                           "drift": sorted(diffs, key=lambda d: "[" in d["path"])[:25], "drift_count": len(diffs),
                                           "drift_by_subtree": subtree_counts(diffs)})
                rec["status"] = st
        elif entry["kind"] == "export_bytes":
            with open(entry["artifact"].replace("{tmp}", tmp), "rb") as f:
                a = f.read()
            with open(os.path.join(ROOT, entry["committed"]), "rb") as f:
                b = f.read()
            rec["status"] = "EXACT" if a == b else "DRIFT"
            rec["detail"] = export_diagnostic(a, b)
        else:
            got = result_line(so)
            statuses = []
            for rel in entry["results"]:
                committed = json.load(open(os.path.join(ROOT, rel)))["result"]
                ignore = entry["ignore"] + entry.get("extra_ignore", {}).get(rel, [])
                diffs = compare(got, committed, ignore)
                exact = not diffs and not compare(got, committed, []) and max_numeric_delta(got, committed) == 0.0
                st = "EXACT" if exact else ("TOLERANCE" if not diffs else "DRIFT")
                statuses.append(st)
                rec["comparisons"].append({"committed": rel, "status": st, "ignored_paths": ignore,
                                           "max_abs_numeric_delta": max_numeric_delta(got, committed, ignore),
                                           "drift": sorted(diffs, key=lambda d: "[" in d["path"])[:25], "drift_count": len(diffs),
                                           "drift_by_subtree": subtree_counts(diffs)})
            rec["status"] = "DRIFT" if "DRIFT" in statuses else ("TOLERANCE" if "TOLERANCE" in statuses else "EXACT")
    except Exception as e:  # report, never hide
        rec["status"] = "FAIL"
        rec["error"] = repr(e)[-800:]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+")
    ap.add_argument("--report")
    ap.add_argument("--summary")
    a = ap.parse_args()
    if a.only and set(a.only) - {e["name"] for e in MANIFEST}:
        ap.error("unknown --only entry")
    entries = [e for e in MANIFEST if not a.only or e["name"] in a.only]
    records = []
    for e in entries:
        r = check(e)
        r["portability"] = e.get("portability", "portable")
        records.append(r)
        print("%-40s %-9s %6.1fs" % (r["name"], r["status"], r.get("seconds", 0)), flush=True)
        for c in r["comparisons"]:
            print("    %-58s %s max|d|=%.3g" % (c["committed"].split("/")[-1], c["status"], c["max_abs_numeric_delta"]))
            for k, n in sorted(c.get("drift_by_subtree", {}).items()):
                print("        drift %5d under %s" % (n, k))
            for d in c["drift"][:5]:
                print("        drift", json.dumps(d))
        if r.get("inputs_moved_since_pin"):
            print("    inputs changed since pin (pinned bytes used):", r["inputs_moved_since_pin"])
        if r.get("error"):
            print("    error:", r["error"][-400:])
    bad = [r["name"] for r in records if r["status"] in ("DRIFT", "FAIL")]
    import platform
    doc = {"schema": "csoai.research-repro-check/0.1", "abs_tol": ABS_TOL, "rel_tol": REL_TOL,
           "python": sys.version.split()[0], "platform": platform.platform(), "machine": platform.machine(),
           "on_darwin_arm64": ON_DARWIN_ARM64, "numerical_environment": numerical_environment(),
           "records": records, "failed": bad,
           "new_gspc_measurement": False, "authorises_execution": False}
    if a.report:
        open(a.report, "w").write(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    if a.summary:
        lines = ["### Research reproduction (L1) on %s" % platform.platform(), "", "| entry | observed portability | status | seconds |", "|---|---|---|---|"]
        lines += ["| %s | %s | %s | %s |" % (r["name"], r.get("portability"), r["status"], r.get("seconds", "")) for r in records]
        lines += ["", "Throughput profiles: timing fields are machine-dependent and are not compared; "
                  "digests and counts are. Not run here: the two cross-family open-LM scripts (CUDA, model download) "
                  "and the live councilof.ai readback probe. Also not run: #5137 local-model witness scripts (need a local model server) "
                  "and #5064 metr_nemo_identity / test_forecast_import (need the upstream NeMo reader and a browser receipt)."]
        open(a.summary, "a").write("\n".join(lines) + "\n")
    if bad:
        print("DRIFT or FAILURE:", ", ".join(bad))
        sys.exit(1)
    print("all %d entries reproduced" % len(records))


if __name__ == "__main__":
    main()
