#!/usr/bin/env python3
"""Run the same evidence gate with a second, larger checkpoint in the Qwen family."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import local_witness as base
from witness_variants import run_variant

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--port", type=int, required=True)
parser.add_argument("--base", type=Path, required=True)
parser.add_argument("--plan", type=Path, required=True)
parser.add_argument("--out", type=Path)
arguments = parser.parse_args()

first_plan = json.loads(arguments.base.read_bytes())
base.MODEL = "qwen2.5:1.5b-instruct"
model = next(row for row in base.api(arguments.port, "/api/tags")["models"] if row["name"] == base.MODEL)
runtime = base.api(arguments.port, "/api/version")["version"]
plan = base.make_plan(model["digest"], runtime)
assert {k: v for k, v in plan.items() if k not in ("model", "model_digest")} == {
    k: v for k, v in first_plan.items() if k not in ("model", "model_digest")
}
design = {"base_plan_sha256":sha256(arguments.base.read_bytes()).hexdigest(),
          "source_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
          "scope":"Exploratory checkpoint comparison within one model family",
          "configuration":["original","comparison_fields"],"fixture_plan":plan}
encoded = base.encode(design)
if arguments.out is None:
    with arguments.plan.open("xb") as stream:
        stream.write(encoded)
else:
    if arguments.plan.read_bytes() != encoded:
        raise ValueError("Changed checkpoint comparison plan")
    original = base.run(arguments.port, plan)
    comparison = run_variant(arguments.port, plan, "comparison_fields")
    result = {"plan_sha256":sha256(encoded).hexdigest(),"calls":original["calls"]+comparison["calls"],
              "original":original, "comparison_fields":comparison}
    with arguments.out.open("xb") as stream:
        stream.write(base.encode(result))
