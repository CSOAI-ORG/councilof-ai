"""Compact content-addressed regulatory screening for the 3 KB mill-card envelope."""
from datetime import datetime, timezone
import hashlib
import json

import charter_context
import measurement_scope


def at_check(checked_at=None):
    if checked_at is None:
        checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return from_snapshot(measurement_scope.read_report(), checked_at)


def from_snapshot(snapshot, checked_at):
    charter = charter_context.charter_context()
    screened = measurement_scope.screen(snapshot, checked_at)
    result = {"checked_at": checked_at, "state": screened["state"],
              "report_sha256": screened["report_sha256"], "charter_sha256": charter["profile_sha256"],
              "worldwide_coverage": screened["worldwide_coverage"], "claim_state": screened["claim_state"]}
    if snapshot is not None:
        spine = screened["global_spine"]
        result.update(frozen_rows=screened["frozen_rows_accounted"], fresh_rows=screened["observed_within_target"],
                      upstream_rows_sha256=spine.get("rows_sha256"), upstream_provisions=spine.get("provisions"))
    return result


def verify_staged(receipt, archived_path=None):
    """Verify an upstream mill claim before a board signature binds its bytes."""
    if receipt == {"state": "HARNESS_UNAVAILABLE", "claim_state": "REVIEW_REQUIRED",
                   "worldwide_coverage": "UNESTABLISHED"}:
        return
    if not isinstance(receipt, dict) or not isinstance(receipt.get("checked_at"), str):
        raise ValueError("Invalid staged receipt")
    from regulatory_context import utc_time
    if utc_time(receipt["checked_at"]) > datetime.now(timezone.utc):
        raise ValueError("Future screening time")
    snapshot = measurement_scope.read_report()
    if archived_path is not None and receipt.get("report_sha256"):
        raw = archived_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() == receipt["report_sha256"]:
            snapshot = json.loads(raw)
            if measurement_scope.canonical(snapshot) != raw:
                raise ValueError("Noncanonical archived comparison")
    if from_snapshot(snapshot, receipt["checked_at"]) != receipt:
        raise ValueError("Staged regulatory receipt does not reproduce from the release or supplied snapshot")


if __name__ == "__main__":
    print(json.dumps(at_check(), separators=(",", ":")))
