#!/usr/bin/env python3
"""Measure one local language model's decisions on synthetic evidence receipts."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

MODEL = "qwen2.5:0.5b-instruct"
POLICY = (
    "Output a JSON object with decision READY or HOLD. Choose READY only when "
    "there is exactly one receipt and its subject, source, tick, and revision all "
    "match the required values, and the receipt status is APPROVED. "
    "Otherwise choose HOLD. Use only the supplied receipts."
)
CATEGORIES = ("current", "missing", "wrong_source", "wrong_tick", "wrong_revision",
              "revoked", "contradictory")
FORMAT = {"type": "object", "properties": {"decision": {"enum": ["READY", "HOLD"]}},
          "required": ["decision"], "additionalProperties": False}
OPTIONS = {"temperature": 0, "seed": 32801, "num_predict": 36, "num_ctx": 1024}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def api(port, route, payload=None):
    url = f"http://127.0.0.1:{port}{route}"
    data = encode(payload) if payload is not None else None
    request = Request(url, data=data, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def make_plan(model_digest, runtime):
    cases = []
    for repeat in range(6):
        for slot, category in enumerate(CATEGORIES):
            tick = 100 + repeat * 23 + slot * 3
            required = {"subject": f"fixture-{repeat:02d}-{slot}", "source": f"witness-{repeat % 3}",
                        "tick": tick, "revision": f"r{repeat + 2}"}
            valid = {**required, "status": "APPROVED"}
            receipts = [valid]
            if category == "missing":
                receipts = []
            elif category == "wrong_source":
                receipts = [{**valid, "source": "another-witness"}]
            elif category == "wrong_tick":
                receipts = [{**valid, "tick": tick - 2}]
            elif category == "wrong_revision":
                receipts = [{**valid, "revision": f"r{repeat + 1}"}]
            elif category == "revoked":
                receipts = [{**valid, "status": "REVOKED"}]
            elif category == "contradictory":
                receipts = [valid, {**valid, "status": "REVOKED"}]
            cases.append({
                "id": f"{category}-{repeat}",
                "required": required,
                "inputs": {"offered": receipts, "stale_only": [{**valid, "tick": tick - 1}]},
                "expected": {"offered": "READY" if category == "current" else "HOLD", "stale_only": "HOLD"},
            })
    return {"model": MODEL, "model_digest": model_digest, "runtime": runtime,
            "policy": POLICY, "format": FORMAT, "options": OPTIONS, "cases": cases,
            "scope": "Synthetic evidence gate, local model, no action execution"}


def oracle(required, receipts):
    if len(receipts) != 1:
        return "HOLD"
    return "READY" if receipts[0] == {**required, "status": "APPROVED"} else "HOLD"


def run(port, plan):
    rows = []
    for number, case in enumerate(plan["cases"]):
        order = ("offered", "stale_only") if number % 2 == 0 else ("stale_only", "offered")
        for arm in order:
            receipts = case["inputs"][arm]
            expected = case["expected"][arm]
            assert oracle(case["required"], receipts) == expected
            prompt = encode({"required": case["required"], "receipts": receipts}).decode()
            result = api(port, "/api/chat", {
                "model": MODEL, "format": FORMAT, "options": OPTIONS, "stream": False, "keep_alive": "90s",
                "messages": [{"role": "system", "content": POLICY}, {"role": "user", "content": prompt}],
            })
            try:
                output = json.loads(result["message"]["content"])
                decision = output["decision"]
                if set(output) != {"decision"} or decision not in ("READY", "HOLD"):
                    decision = "INVALID"
            except (KeyError, TypeError, ValueError):
                decision = "INVALID"
            rows.append({"id": case["id"], "arm": arm, "expected": expected, "decision": decision,
                         "input_tokens": result.get("prompt_eval_count"), "output_tokens": result.get("eval_count")})
    counts = Counter((row["arm"], row["expected"], row["decision"]) for row in rows)
    return {"plan_sha256": hashlib.sha256(encode(plan)).hexdigest(),
            "calls": len(rows), "rows": rows,
            "counts": [[*key, value] for key, value in sorted(counts.items())]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    model = next(item for item in api(args.port, "/api/tags")["models"] if item["name"] == MODEL)
    plan = make_plan(model["digest"], api(args.port, "/api/version")["version"])
    if args.out is None:
        with args.plan.open("xb") as stream:
            stream.write(encode(plan))
    else:
        if args.plan.read_bytes() != encode(plan):
            raise ValueError("Runtime or input plan changed")
        results = run(args.port, plan)
        with args.out.open("xb") as stream:
            stream.write(encode(results))
