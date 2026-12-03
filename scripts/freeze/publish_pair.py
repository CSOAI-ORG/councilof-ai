#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Publish a verified batch *before* advancing its comparison baseline.

The baseline is the only discovery pointer for the next FLUID run. If a batch
upload fails, the previous baseline must remain selected; otherwise changed
records could be silently lost. A batch whose baseline upload later fails is
an orphan requiring owner reconciliation, not evidence that the run finished.

No retry, signing, payment, bypass or publication is performed by importing
this module. The workflow invokes main only behind its existing gates.
"""
from __future__ import annotations

import argparse
from datetime import date
import os
from pathlib import Path

KINDS = {
    "manifest": "manifests",
    "snapshot": "snapshots",
}
MODES = {"FROZEN", "FLUID"}


def publish_pair(api, *, repo_id, workdir, day, kind, mode, have_batch):
    """Publisher-custody method with an injectable API for offline failure tests."""
    if kind not in KINDS or mode not in MODES or not isinstance(have_batch, bool):
        raise ValueError("invalid publication kind, mode or batch state")
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("invalid UTC publication date")
    w = Path(workdir)
    today, batch = w / "today", w / "batch"
    for suffix in (f"{kind}.jsonl.gz", f"{kind}.meta.json"):
        if not (today / suffix).is_file():
            raise ValueError(f"missing frozen source artifact: {suffix}")
    if have_batch and not (batch / "record.json").is_file():
        raise ValueError("batch was marked present but record.json is missing")
    if mode == "FROZEN" and not have_batch:
        raise ValueError("refusing to publish a frozen baseline without its batch")

    api.create_repo(repo_id, repo_type="dataset", exist_ok=True)
    if have_batch:
        # Publish first: a failed upload leaves the previous baseline intact.
        api.upload_folder(
            repo_id=repo_id, repo_type="dataset", folder_path=str(batch),
            path_in_repo=f"batches/{day}-{mode.lower()}",
            commit_message=f"{mode.lower()} capsule batch {day}",
        )
    # Never run when the batch upload has failed. The next daily comparison
    # is allowed to discover only baselines whose batch already published.
    api.upload_folder(
        repo_id=repo_id, repo_type="dataset", folder_path=str(today),
        path_in_repo=f"{KINDS[kind]}/{day}",
        commit_message=f"{kind} {day}",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--repo", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--kind", choices=tuple(KINDS), required=True)
    p.add_argument("--mode", choices=tuple(sorted(MODES)), required=True)
    p.add_argument("--have-batch", choices=("true", "false"), required=True)
    args = p.parse_args()
    from huggingface_hub import HfApi
    token = os.environ["HF_TOKEN"]
    if not token:
        raise ValueError("HF_TOKEN required by existing publisher")
    publish_pair(
        HfApi(token=token), repo_id=args.repo, workdir=args.work,
        day=args.date, kind=args.kind, mode=args.mode,
        have_batch=args.have_batch == "true",
    )


if __name__ == "__main__":
    main()
