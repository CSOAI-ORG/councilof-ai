#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fetch the previous report and signature at a single public Hub revision."""

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from check_report import report_name
from publish import REPO_ID

DATASET = f"https://huggingface.co/datasets/{REPO_ID}"
DATASET_API = f"https://huggingface.co/api/datasets/{REPO_ID}"
REPORT_DIR = re.compile(r"reports/(\d{4}-\d{2}-\d{2})")


def read(url):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 csoai-daily-report/0.1"})
    with urlopen(request, timeout=30) as response:
        return response.read()


def fetch_previous_report(out, today):
    revision = json.loads(read(DATASET_API))["sha"]
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("invalid Hub revision")
    entries = json.loads(read(f"{DATASET_API}/tree/{revision}/reports"))
    dates = (
        match[1] for entry in entries if entry.get("type") == "directory"
        if (match := REPORT_DIR.fullmatch(entry["path"])) and match[1] < today
    )
    previous = max(dates, default=None)
    if previous is None:
        return None

    name = report_name(previous)
    signature_name = Path(name).with_suffix(".sig").name
    base = f"{DATASET}/resolve/{revision}/reports/{previous}"
    raw = read(f"{base}/{name}")
    signature = read(f"{base}/{signature_name}")
    archive = out / "archive" / previous
    archive.mkdir(parents=True, exist_ok=True)
    (archive / signature_name).write_bytes(signature)
    (archive / name).write_bytes(raw)
    return previous, revision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, required=True)
    out = parser.parse_args().dir
    today = datetime.now(timezone.utc).date().isoformat()
    try:
        fetched = fetch_previous_report(out, today)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"Previous report unavailable ({type(error).__name__})")
        return
    if fetched is None:
        print("Previous report unavailable (no older report)")
        return
    previous, revision = fetched
    print(f"Fetched previous report {previous} at {revision} for signature verification")


if __name__ == "__main__":
    main()
