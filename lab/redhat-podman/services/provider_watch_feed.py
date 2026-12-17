"""Turn lab watcher change records into the repo's provider-watch format.

The format is scripts/watch/provider_watch.py: a hash-only state file
(schema csoai.provider-diff.state/0.1) plus one unsigned card-v0 leaf per change
(payload kind csoai.diff.provider-terms/0.1, sig_ed25519 null). Leaves are checked
with the repo's own validator, scripts/adapters/staged_leaves.py::_check, and are
only written when it returns None. Nothing is signed, uploaded or published.

Hash-only, like provider-watch: the leaf carries hashes, times and lengths, never
the short diff summary. The summary stays in the lab's local alert log.

Lab leaves live under /data/watch/provider-diff/ and are not staged into
public/feeds/provider-diff/.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from common import DATA, log, now, write_json

CARD_SCHEMA = "https://councilof.ai/schema/card-v0.json"
SURFACE = "public.notice"
STATE_SCHEMA = "csoai.provider-diff.state/0.1"
LEAF_KIND = "csoai.diff.provider-terms/0.1"
NORMALISER = "csoai-lab-raw-v1"  # lab captures are hashed as raw bytes; provider-watch uses csoai-norm-v1
ATTESTS = "the bytes at this URL changed between the two times shown — nothing about what changed or why"
FEED = DATA / "watch" / "provider-diff"


def canonical_bytes(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _validator():
    """The repo's leaf validator when available (host runs); a faithful copy inside the container image."""
    for p in [Path(__file__).resolve().parents[3] / "scripts" / "adapters", Path("/opt/lab/vendor/adapters")]:
        if (p / "staged_leaves.py").exists():
            sys.path.insert(0, str(p))
            from staged_leaves import _check  # type: ignore
            return _check, f"scripts/adapters/staged_leaves.py::_check ({p})"
    raise RuntimeError("staged_leaves.py not found; refusing to write unvalidated leaves")


def target_meta(target: str) -> dict:
    tid = "lab-" + sha256_hex(target.encode())[:12]
    if target == "local-model":
        provider, surface = "csoai-lab", "local_model_identity"
    elif "scoreboard" in target:
        provider, surface = "csoai-lab", "lab_scoreboard"
    elif "councilof.ai/api/gspc" in target:
        provider, surface = "csoai", "gspc_board"
    else:
        provider, surface = "csoai-lab", "other"
    return {"id": tid, "provider": provider, "surface": surface, "url": target}


def public_source(target: str) -> list[str]:
    # The validator requires https source URLs. Local targets are named by an https lab reference.
    if target.startswith("https://"):
        return [target]
    return ["https://councilof.ai/lab/redhat-podman#" + target_meta(target)["id"]]


def make_leaf(rec: dict) -> dict:
    t = target_meta(rec["target"])
    payload = {
        "kind": LEAF_KIND,
        "state": "PROBED",
        "provider": t["provider"],
        "surface": t["surface"],
        "url": t["url"],
        "prev_sha256": rec["old_sha256"],
        "new_sha256": rec["new_sha256"],
        "prev_bytes_sha256": rec["old_sha256"],
        "new_bytes_sha256": rec["new_sha256"],
        "prev_fetched_at": rec["old_observed_at"],
        "fetched_at": rec["new_observed_at"],
        "http_status": 200,
        "robots": "not_applicable_lab_or_own_endpoint",
        "normaliser": NORMALISER,
        "attests": ATTESTS,
        "not_a_grade": True,
        "writes_board": False,
        "content_stored": False,
        "lab_only": True,
        "confirmation": "single capture (lab); provider-watch confirms a change over two OK captures",
    }
    subject = f"CSOAI lab watch — {t['provider']} {t['surface']}: bytes changed {rec['new_observed_at'][:10]}"
    return {
        "schema": CARD_SCHEMA,
        "surface": SURFACE,
        "subject": subject,
        "as_of": rec["new_observed_at"],
        "source_urls": public_source(rec["target"]),
        "payload": payload,
        "sha256": sha256_hex(canonical_bytes(payload)),
        "sig_ed25519": None,
        "unmeasured": [
            "what changed (content is never stored in the feed)",
            "why it changed",
            "whether the change is material to anyone",
            "second-capture confirmation",
        ],
        "tags": ["provider-diff", "lab-watch", f"provider:{t['provider']}", f"surface:{t['surface']}", "hash-only", "lab-only"],
    }


def export_change(rec: dict, feed_dir: Path | None = None) -> dict:
    """Append the change to the lab provider-diff state and write its unsigned leaf. Returns a summary."""
    fd = feed_dir or FEED
    check, via = _validator()
    state_p = fd / "state.json"
    st = json.loads(state_p.read_text()) if state_p.exists() else {
        "schema": STATE_SCHEMA, "normaliser": NORMALISER, "created_at": now(), "updated_at": now(), "targets": {}, "runs": []}
    leaf = make_leaf(rec)
    reason = check(leaf)
    t = target_meta(rec["target"])
    name = None
    if reason is None:
        name = f"card-{t['provider']}-{t['surface']}-{rec['new_observed_at'].replace('-', '').replace(':', '')}-unsigned.json"
        write_json(fd / "leaves" / name, leaf)
    entry = st["targets"].setdefault(t["id"], {"provider": t["provider"], "surface": t["surface"], "url": t["url"],
                                               "in_target_list": True, "events": []})
    entry["events"].append({"at": rec["new_observed_at"], "kind": "CHANGED", "state": "OK", "http_status": 200,
                            "bytes_sha256": rec["new_sha256"], "norm_sha256": rec["new_sha256"],
                            "prev_bytes_sha256": rec["old_sha256"], "prev_norm_sha256": rec["old_sha256"],
                            "prev_fetched_at": rec["old_observed_at"], **({"leaf": f"leaves/{name}"} if name else {})})
    entry["latest"] = {"at": rec["new_observed_at"], "bytes_sha256": rec["new_sha256"]}
    st["updated_at"] = now()
    write_json(state_p, st)
    out = {"leaf": f"leaves/{name}" if name else None, "leaf_sha256": leaf["sha256"], "validator": via,
           "validator_result": "accepted" if reason is None else f"skipped: {reason}", "target_id": t["id"]}
    log("feed", json.dumps(out, sort_keys=True))
    return out


def write_alert(rec: dict, feed: dict, watch_dir: Path | None = None) -> dict:
    """Local alert: appended to /data/watch/alerts.jsonl and kept in latest-alert.json. Never sent anywhere."""
    wd = watch_dir or (DATA / "watch")
    alert = {"alert": "LAB_WATCH_CHANGE", "target": rec["target"], "old_sha256": rec["old_sha256"],
             "new_sha256": rec["new_sha256"], "old_observed_at": rec["old_observed_at"],
             "new_observed_at": rec["new_observed_at"], "detected_at": rec["detected_at"], "summary": rec["summary"],
             "feed_leaf": feed.get("leaf"), "feed_validator_result": feed.get("validator_result"),
             "delivery": "local file and GET /alerts only; no external message or webhook"}
    wd.mkdir(parents=True, exist_ok=True)
    with open(wd / "alerts.jsonl", "a") as f:
        f.write(json.dumps(alert, sort_keys=True) + "\n")
    write_json(wd / "latest-alert.json", alert)
    log("alert", json.dumps(alert, sort_keys=True)[:300])
    return alert
