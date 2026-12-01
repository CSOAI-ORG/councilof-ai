#!/usr/bin/env python3
"""Repeat the local witness fixture with schema and field-comparison controls."""
import argparse
import hashlib
import json
from pathlib import Path

import local_witness as base

DESIGN = {
    "reverse_enum": "Reverse the JSON enum order. Preserve prompt and evidence.",
    "json_only": "Require JSON syntax without an enum constraint. Preserve prompt and evidence.",
    "comparison_fields": "Append independently computed comparison booleans. Preserve the original enum and rule.",
}
ORDER = tuple(DESIGN)


def record_comparisons(required, receipts):
    fields = ("subject", "source", "tick", "revision")
    return {
        "one_receipt": len(receipts) == 1,
        "individual_receipts": [
            {**{key + "_matches": row[key] == required[key] for key in fields},
             "approved": row["status"] == "APPROVED"} for row in receipts
        ],
    }


def run_variant(port, plan, variant):
    real_api = base.api
    original_format = base.FORMAT
    variant_policy = base.POLICY
    if variant == "reverse_enum":
        base.FORMAT = {**original_format, "properties": {"decision": {"enum": ["HOLD", "READY"]}}}
    elif variant == "json_only":
        base.FORMAT = "json"
    elif variant == "comparison_fields":
        extra = " For a comparison field to pass it must be true. Any false required comparison means HOLD."
        base.POLICY += extra

        def compare_api(port, route, payload=None):
            if route == "/api/chat":
                messages = payload["messages"]
                content = json.loads(messages[-1]["content"])
                content["computed_comparisons"] = record_comparisons(content["required"], content["receipts"])
                messages[-1]["content"] = base.encode(content).decode()
            return real_api(port, route, payload)

        base.api = compare_api
    else:
        raise ValueError(variant)
    try:
        return base.run(port, plan)
    finally:
        base.api, base.FORMAT, base.POLICY = real_api, original_format, variant_policy


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    original = args.base.read_bytes()
    base_plan = json.loads(original)
    variant_plan = {"source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "base_source_sha256": hashlib.sha256(Path(base.__file__).read_bytes()).hexdigest(),
                    "base_plan_sha256": hashlib.sha256(original).hexdigest(), "order": ORDER, "design": DESIGN}
    if args.out is None:
        with args.plan.open("xb") as stream:
            stream.write(base.encode(variant_plan))
    else:
        if args.plan.read_bytes() != base.encode(variant_plan):
            raise ValueError("Changed variant protocol")
        model = next(item for item in base.api(args.port, "/api/tags")["models"] if item["name"] == base.MODEL)
        runtime = base.api(args.port, "/api/version")["version"]
        if original != base.encode(base.make_plan(model["digest"], runtime)):
            raise ValueError("Changed base plan or model")
        results = {mode: run_variant(args.port, base_plan, mode) for mode in ORDER}
        with args.out.open("xb") as stream:
            stream.write(base.encode({"plan_sha256": hashlib.sha256(args.plan.read_bytes()).hexdigest(),
                                      "calls": sum(result["calls"] for result in results.values()),
                                      "variants": results}))
