#!/usr/bin/env python3
"""Read the HF Jobs namespace before a workflow submits another mill round.

Only a completed inventory containing known job stages can report zero active
jobs. Missing access, failed iteration and unknown stages block the workflow.
The official JobStage reference includes SCHEDULING, not only RUNNING:
https://huggingface.co/docs/huggingface_hub/en/package_reference/jobs#huggingface_hub.JobStage

This is a read-only point-in-time capacity check, not a namespace reservation,
spend authorization or model-coverage measurement. External launchers can race
it. No job identifiers, arguments, environment, secrets or server messages are
included in its diagnostic output.
"""
from __future__ import annotations

import argparse
from collections.abc import Mapping
import json
import os
from pathlib import Path
import re
import sys
from typing import Callable


# PENDING is retained conservatively for older responses; the documented active
# stages are SCHEDULING and RUNNING. A new stage must never silently become idle.
ACTIVE_STAGES = frozenset({"SCHEDULING", "RUNNING", "PENDING"})
TERMINAL_STAGES = frozenset({"COMPLETED", "CANCELED", "ERROR", "DELETED"})
MAX_JOB_RECORDS = 10_000


class InventoryUnavailable(Exception):
    """A fixed, non-sensitive reason why zero active jobs was not established."""


def _field(value: object, name: str) -> object:
    return value.get(name) if isinstance(value, Mapping) else getattr(value, name, None)


def inspect_jobs(list_jobs: Callable, namespace: str) -> dict[str, int]:
    """Consume the whole returned inventory or refuse; do not return a subtotal."""
    try:
        jobs = list_jobs(namespace=namespace)
        if jobs is None or isinstance(jobs, (str, bytes, Mapping)):
            raise InventoryUnavailable("MALFORMED_INVENTORY")
        total = active = 0
        for job in jobs:
            if total >= MAX_JOB_RECORDS:
                raise InventoryUnavailable("INVENTORY_LIMIT_EXCEEDED")
            status = _field(job, "status")
            stage = status if isinstance(status, str) else _field(status, "stage")
            if not isinstance(stage, str) or not stage:
                raise InventoryUnavailable("MISSING_JOB_STAGE")
            if stage in ACTIVE_STAGES:
                active += 1
            elif stage not in TERMINAL_STAGES:
                raise InventoryUnavailable("UNKNOWN_JOB_STAGE")
            total += 1
        return {"listed_jobs": total, "active_jobs": active, "terminal_jobs": total - active}
    except InventoryUnavailable:
        raise
    except Exception:
        # SDK/HTTP exception text may contain request context or supplied values.
        raise InventoryUnavailable("LIST_JOBS_FAILED") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--namespace", default="csoai")
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args(argv)
    result: dict = {
        "inventory": "unknown",
        "listed_jobs": None,
        "active_jobs": None,
        "terminal_jobs": None,
        "reason": "INVENTORY_UNAVAILABLE",
    }
    code = 2
    try:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", args.namespace):
            raise InventoryUnavailable("INVALID_NAMESPACE")
        token = os.environ.get("HF_TOKEN", "").strip()
        if not token:
            raise InventoryUnavailable("HF_TOKEN_ABSENT")
        try:
            from huggingface_hub import HfApi

            api = HfApi(token=token)
        except Exception:
            raise InventoryUnavailable("SDK_UNAVAILABLE") from None
        result.update(inspect_jobs(api.list_jobs, args.namespace))
        result.update(inventory="known", reason="ACTIVE_JOBS" if result["active_jobs"] else "IDLE")
        code = 0
    except InventoryUnavailable as exc:
        result["reason"] = str(exc)
    if args.github_output:
        # Unknown is deliberately nonnumeric. The workflow also requires this
        # step to succeed and inventory=known before reading running=0 as idle.
        running = result["active_jobs"] if result["inventory"] == "known" else "unknown"
        try:
            with args.github_output.open("a", encoding="utf-8") as stream:
                stream.write(f"inventory={result['inventory']}\nrunning={running}\n")
        except OSError:
            print("job inventory output unavailable; launch blocked", file=sys.stderr)
            return 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
