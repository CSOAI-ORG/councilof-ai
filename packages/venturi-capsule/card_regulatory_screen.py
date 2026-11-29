"""Compact content-addressed regulatory screening for the 3 KB mill-card envelope."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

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


def archive_name(digest):
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid regulatory observation digest")
    return f"regulatory-{digest}.json"


def new_observation(evidence_dir=None):
    """A new run acquires official sources and preserves the exact replay bytes."""
    import batch_source_refresh
    snapshot, acquisition = batch_source_refresh.for_new_batch()
    receipt = from_snapshot(snapshot, acquisition["completed_at"])
    if evidence_dir is None:
        return {**receipt, "source_acquisition": acquisition, "snapshot": snapshot}
    if snapshot is not None:
        raw = measurement_scope.canonical(snapshot)
        path = Path(evidence_dir) / archive_name(receipt["report_sha256"])
        if path.is_symlink():
            raise ValueError("Unsafe regulatory snapshot path")
        try:
            with path.open("xb") as stream:
                stream.write(raw)
        except FileExistsError:
            if path.read_bytes() != raw:
                raise ValueError("Conflicting regulatory observation bytes")
    return {**receipt, "source_acquisition": acquisition}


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
        if archived_path.is_symlink() or archived_path.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("Unsafe or oversized archived regulatory observation")
        raw = archived_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != receipt["report_sha256"]:
            raise ValueError("Archived regulatory observation digest differs")
        snapshot = json.loads(raw)
        if measurement_scope.canonical(snapshot) != raw:
            raise ValueError("Noncanonical archived comparison")
    expected = from_snapshot(snapshot, receipt["checked_at"])
    if "source_acquisition" in receipt:
        acquisition = receipt["source_acquisition"]
        if not isinstance(acquisition, dict) or acquisition.get("completed_at") != receipt["checked_at"]:
            raise ValueError("Invalid mill acquisition completion")
        measurement_scope.validate_acquisition(acquisition, snapshot, receipt["checked_at"])
        expected["source_acquisition"] = acquisition
    if expected != receipt:
        raise ValueError("Staged regulatory receipt does not reproduce from the release or supplied snapshot")


if __name__ == "__main__":
    receipt = new_observation() if sys.argv[1:] == ["--new-artifact"] else at_check()
    print(json.dumps(receipt, separators=(",", ":")))
