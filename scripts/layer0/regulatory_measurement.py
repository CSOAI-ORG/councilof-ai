#!/usr/bin/env python3
"""Inspect the regulatory comparison for an exact Venturi measurement."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "venturi-capsule"))
import venturi_capsule as venturi


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch_dir", type=Path)
    parser.add_argument("capsule_id")
    opts = parser.parse_args()
    verification, record, _ = venturi.verify_batch(opts.batch_dir)
    for raw in venturi.iter_capsule_lines(opts.batch_dir, record):
        capsule = json.loads(raw)
        if capsule["capsule_id"] != opts.capsule_id:
            continue
        context = record.get("regulatory_context")
        result = {"capsule_id": opts.capsule_id, "record_sha256": verification["record_sha256"],
                  "signature": verification["signature"],
                  "regulatory_context": verification["regulatory_context"],
                  "current_law_claim_state": "REVIEW_REQUIRED", "comparisons": []}
        result['regulatory_screen'] = record.get('regulatory_screen', {'state': verification['regulatory_screen']})
        result['capsule_observed_at'] = capsule.get('observed_at')
        result['charter_context'] = record.get('charter_context')
        result['source_acquisition'] = record.get('source_acquisition')
        if context:
            for provision in capsule.get("provisions", []):
                key = provision["provision_id"]
                result["comparisons"].append({"provision_id": key, "relation": provision["relation"],
                                              **context["by_provision"][key]})
            if not result["comparisons"]:
                result["comparison_state"] = context["unmapped_state"]
        print(json.dumps(result, indent=2))
        return
    parser.error("Capsule not found in the verified batch")


if __name__ == "__main__":
    main()
