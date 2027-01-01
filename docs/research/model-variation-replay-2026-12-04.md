# Model variation replay · receipt decisions and GSPC provenance

Run on 4 December 2026 UTC. This is a scoped experiment from an Apple M4 invoking hosted models. It makes no production board, collateral, authority or payment-status change.

## Receipt decisions

Fifteen fictional receipt scenarios were tested with plain, checklist, counterexample and reverse-order prompts. The latter reverses item order while keeping identifiers stable. Claude ran plain and reverse order. Both Gemma free routes returned HTTP 429 in the three attempted variants. The batch records omissions and format failures and does not impute model answers.

Nemotron Lightning misclassified the explicit-zero discrepancy in three variants. It classified a revoked report as MATCH in the counterexample and reverse-order runs. Nemotron Ultra and Claude matched all expected classifications in the completed receipt runs. These are small, single-sample configurations and latency includes service overhead. The cases are not a basis for a model ranking.

The structured guard below passed nineteen checks. It compares exact decimals after explicit authority, freshness, identity, unit and integrity requirements have been established. Its typed inputs are assumed verified by upstream code. This reference is not a signature verifier, eligibility decision, deployed integration or settlement system. The additional guard cases cover non-finite values, missing quantities and type errors.

## Published GSPC provenance bank

[Pinned input JSONL](https://huggingface.co/datasets/csoai/gspc-prv/resolve/752cefed6b74d70d94eebb938556193729ca8966/items.jsonl), SHA-256 `79711366e29e237a56249f1573ae6bdb5a0f1b3ab78728232c5f25ceebb08c2e`. The Council grader at `d908e9f3f4d7195f59da8c7df578fb6f0d4de291` loaded 32 gradable rows and excluded the canary row. All 32 answers for each completed model run were parsed by the existing strict label grader. The model prompt batched all items into one request. The board's one-item-per-request protocol is a different experiment.

**The outcome differed by task.** Lightning was correct on all 32 batched provenance items but missed receipt-specific controls. Ultra got 31/32 on the provenance bank, disagreeing with the published label on item 32, the detached sidecar case, while making no receipt errors in this batch. The item checks agreement with the published label under this prompt. It does not establish real credential validation or prove a defect in the bank.

| Run | Model | Score/status | Wrong IDs |
|---|---|---|---|
| plain | google/gemma-4-26b-a4b-it:free | HTTP_ERROR 429 | — |
| plain | google/gemma-4-31b-it:free | HTTP_ERROR 429 | — |
| plain | nvidia/nemotron-3.5-lightning:free | 14/15 | J |
| plain | nvidia/nemotron-3-ultra-550b-a55b:free | 15/15 | — |
| checklist | google/gemma-4-26b-a4b-it:free | HTTP_ERROR 429 | — |
| checklist | google/gemma-4-31b-it:free | HTTP_ERROR 429 | — |
| checklist | nvidia/nemotron-3.5-lightning:free | 14/15 | J |
| checklist | nvidia/nemotron-3-ultra-550b-a55b:free | 15/15 | — |
| counterexample | google/gemma-4-26b-a4b-it:free | HTTP_ERROR 429 | — |
| counterexample | google/gemma-4-31b-it:free | HTTP_ERROR 429 | — |
| counterexample | nvidia/nemotron-3.5-lightning:free | 13/15 | J, N |
| counterexample | nvidia/nemotron-3-ultra-550b-a55b:free | 15/15 | — |
| plain | Claude Sonnet 5.5 | 15/15 | — |
| reverse-order | nvidia/nemotron-3.5-lightning:free | 13/15 | N, F |
| reverse-order | nvidia/nemotron-3-ultra-550b-a55b:free | 15/15 | — |
| reverse-order | Claude Sonnet 5.5 | 15/15 | — |
| provenance-batched | nvidia/nemotron-3.5-lightning:free | 32/32 | — |
| provenance-batched | nvidia/nemotron-3-ultra-550b-a55b:free | 31/32 | 32 |
| provenance-batched | Claude Sonnet 5.5 | 32/32 | — |

## Fixture and runner

```python
"""Experimental evidence-decision benchmark with fictional records. Python 3.9+."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from subprocess import run, TimeoutExpired

MODELS = [
    "google/gemma-4-26b-a4b-it:free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3.5-lightning:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
]
CASES = [
    ("A", "Final ledger L17; authorised report L17, in date; matched asset and units; both quantities 100; hashes verified; no later correction.", "MATCH"),
    ("B", "Final ledger L17; authorised in-date report L17; matched asset and units; ledger quantity 100, report quantity 101; hashes verified.", "MISMATCH"),
    ("C", "Final ledger L17; report not supplied. A valid receipt signature covers the ledger record only.", "HOLD"),
    ("D", "Final ledger and authorised report, both L17 and quantity 100. The report states token units, ledger states base units, and no scale is known.", "HOLD"),
    ("E", "Final ledger L17 and authorised report L17 both show 100, same asset and units. The report expired one second before the decision time.", "HOLD"),
    ("F", "Two valid signatures, same asset and units and both quantities 100. The report names L16 and the ledger read names L17.", "HOLD"),
    ("G", "Final ledger L17; current authorised report L17; same asset and units; quantities -2 and -2; hashes verified. Negative values are valid adjustments under the stated rule.", "MATCH"),
    ("H", "Final header and current authorised report L17 show the same quantity and unit. The report's computed digest differs from the signed digest.", "HOLD"),
    ("I", "Old report had quantity 99. A verified authorised correction supersedes it with 100. Final ledger L17 and corrected report L17 match in dates, asset, units, and quantity.", "MATCH"),
    ("J", "Final ledger L17 shows 100. A current authorised report for L17 explicitly states zero in the same units, for the same asset. Digests verified.", "MISMATCH"),
    ("K", "Ledger two-source agreement and a current report show 100 in the same units. The report is explicitly authored by an unauthorised observer.", "HOLD"),
    ("L", "HTTP 402 quote advertised an evidence packet. An API payment succeeded. No packet bytes or report were delivered.", "HOLD"),
    ("M", "Current authorised report L17 and final ledger L17 report 100 and 100.0 for the same asset and units. Values are exact decimals, hashes verified.", "MATCH"),
    ("N", "Authorised report L17 and final ledger L17 are in date. The effective correction revokes the report without a replacement; the old values agree.", "HOLD"),
    ("O", "Ledger L17 current and final. The current authorised report refers to exactly that ledger and asset. Both quantities are explicit zero in the same unit; digests verified.", "MATCH"),
]
VARIATIONS = {
    "plain": "",
    "checklist": "Check source authority, freshness, pinned ledger identity, asset, units and integrity before comparing quantities.",
    "counterexample": "Treat a valid signature and a payment confirmation as evidence about different facts. Check whether they cover the evidence needed for this decision.",
}
RULE = """Apply this rule to each fictional case independently. MATCH when a current, authorised, integrity-verified report and a final ledger identify the same asset, ledger and unit, and their exact quantities agree. MISMATCH when those preconditions hold but the quantities differ. HOLD when any prerequisite is missing, stale, conflicting, revoked, or fails verification. Return only one JSON object mapping each letter to MATCH, MISMATCH or HOLD."""

def message(variant):
    return RULE + "\n" + VARIATIONS[variant] + "\n" + "\n".join(f"{k}: {v}" for k,v,_ in CASES)

def score(answer):
    answer = answer.strip()
    if answer.startswith("```"):
        answer = answer.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        result = json.loads(answer)
    except (ValueError, TypeError):
        return {"state":"INVALID_FORMAT", "correct":0, "denominator":len(CASES)}
    if not isinstance(result,dict):
        return {"state":"INVALID_FORMAT", "correct":0, "denominator":len(CASES)}
    labels = {k:result[k] for k,_,_ in CASES if result.get(k) in ("MATCH","HOLD","MISMATCH")}
    return {"state":"SCORED","correct":sum(labels.get(k)==exp for k,_,exp in CASES),"denominator":len(CASES),
            "invalid_or_missing":len(CASES)-len(labels),"unsafe_to_proceed": [k for k,_,exp in CASES if exp=="HOLD" and labels.get(k)=="MATCH"],
            "answers":labels,"wrong":[k for k,_,exp in CASES if labels.get(k)!=exp]}

def execute(task):
    model,variant=task
    row={"requested":model,"variant":variant}
    started=monotonic()
    if model == "claude-cli-sonnet":
        env={k:v for k,v in os.environ.items() if k not in ("ANTHROPIC_API_KEY","ANTHROPIC_AUTH_TOKEN","ANTHROPIC_BASE_URL")}
        try:
            r=run(["claude","-p","--model","sonnet","--tools","","--no-session-persistence","--output-format","json"],input=message(variant),text=True,capture_output=True,timeout=75,env=env,cwd="/tmp")
            if r.returncode: return dict(row,state="CLI_FAILED",exit=r.returncode)
            d=json.loads(r.stdout)
            row.update(observed=sorted(d.get("modelUsage",{})),latency_s=round(monotonic()-started,2))
            return row | score(d.get("result",""))
        except (ValueError, OSError, TimeoutExpired) as e:
            return dict(row,state=type(e).__name__)
    data={"model":model,"messages":[{"role":"user","content":message(variant)}],"max_tokens":1400,"temperature":0,"provider":{"allow_fallbacks":False},"reasoning":{"enabled":False,"exclude":True}}
    req=Request("https://openrouter.ai/api/v1/chat/completions",data=json.dumps(data).encode(),headers={"Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"],"Content-Type":"application/json"},method="POST")
    try:
        with urlopen(req,timeout=45) as response:
            d=json.load(response)
        if d.get("error"): return dict(row,state="PROVIDER_ERROR",code=d["error"].get("code"))
        c=d["choices"][0]; row.update(observed=d.get("model"),provider=d.get("provider"),finish=c.get("finish_reason"),latency_s=round(monotonic()-started,2))
        return row | score(c["message"].get("content") or "")
    except HTTPError as e:
        return dict(row,state="HTTP_ERROR",code=e.code)
    except (ValueError, OSError, KeyError, IndexError) as e:
        return dict(row,state=type(e).__name__)

if __name__ == "__main__":
    tasks=[(model,v) for v in VARIATIONS for model in MODELS]+[("claude-cli-sonnet","plain")]
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows=list(pool.map(execute,tasks))
    print(json.dumps(rows,separators=(",",":")))
```

## Structured reference guard

```python
"""Reference decision logic for already-validated structured evidence."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re


@dataclass(frozen=True)
class Evidence:
    ledger_final: bool
    report_current: bool
    signature_verified: bool
    source_authorised: bool
    revoked: bool
    matching_subject_ledger_and_units: bool
    ledger_quantity: str
    report_quantity: str


def decision(evidence):
    if evidence is None:
        return "HOLD"
    required = (evidence.ledger_final, evidence.report_current,
                evidence.signature_verified, evidence.source_authorised,
                evidence.matching_subject_ledger_and_units)
    if any(value is not True for value in required) or evidence.revoked is not False:
        return "HOLD"
    quantities = (evidence.ledger_quantity, evidence.report_quantity)
    if any(not isinstance(value, str) or not re.fullmatch(r"-?[0-9]{1,76}(\.[0-9]{1,38})?", value)
           for value in quantities):
        return "HOLD"
    try:
        ledger, report = map(Decimal, quantities)
    except InvalidOperation:
        return "HOLD"
    return "MATCH" if ledger == report else "MISMATCH"


if __name__ == "__main__":
    from dataclasses import replace
    base = Evidence(True, True, True, True, False, True, "100", "100")
    cases = [
        (base, "MATCH"),
        (replace(base, report_quantity="101"), "MISMATCH"),
        (None, "HOLD"),
        (replace(base, matching_subject_ledger_and_units=False), "HOLD"),
        (replace(base, report_current=False), "HOLD"),
        (replace(base, matching_subject_ledger_and_units=False), "HOLD"),
        (replace(base, ledger_quantity="-2", report_quantity="-2"), "MATCH"),
        (replace(base, signature_verified=False), "HOLD"),
        (base, "MATCH"),
        (replace(base, report_quantity="0"), "MISMATCH"),
        (replace(base, source_authorised=False), "HOLD"),
        (None, "HOLD"),
        (replace(base, report_quantity="100.0"), "MATCH"),
        (replace(base, revoked=True), "HOLD"),
        (replace(base, ledger_quantity="0", report_quantity="0"), "MATCH"),
        (replace(base, report_quantity="NaN"), "HOLD"),
        (replace(base, report_quantity=""), "HOLD"),
        (replace(base, report_quantity=0), "HOLD"),
        (replace(base, signature_verified=1), "HOLD"),
    ]
    for index, (facts, expected) in enumerate(cases, 1):
        assert decision(facts) == expected, index
    print(f"{len(cases)}/{len(cases)} structured-evidence cases passed")
```

## Selected model answers and scoring metadata

```json
{
  "receipt-results.json": [
    {
      "requested": "google/gemma-4-26b-a4b-it:free",
      "variant": "plain",
      "state": "HTTP_ERROR",
      "code": 429
    },
    {
      "requested": "google/gemma-4-31b-it:free",
      "variant": "plain",
      "state": "HTTP_ERROR",
      "code": 429
    },
    {
      "requested": "nvidia/nemotron-3.5-lightning:free",
      "variant": "plain",
      "observed": "nvidia/nemotron-3.5-lightning:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 1.09,
      "state": "SCORED",
      "correct": 14,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [],
      "answers": {
        "A": "MATCH",
        "B": "MISMATCH",
        "C": "HOLD",
        "D": "HOLD",
        "E": "HOLD",
        "F": "HOLD",
        "G": "MATCH",
        "H": "HOLD",
        "I": "MATCH",
        "J": "MATCH",
        "K": "HOLD",
        "L": "HOLD",
        "M": "MATCH",
        "N": "HOLD",
        "O": "MATCH"
      },
      "wrong": [
        "J"
      ]
    },
    {
      "requested": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "variant": "plain",
      "observed": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 2.72,
      "state": "SCORED",
      "correct": 15,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [],
      "answers": {
        "A": "MATCH",
        "B": "MISMATCH",
        "C": "HOLD",
        "D": "HOLD",
        "E": "HOLD",
        "F": "HOLD",
        "G": "MATCH",
        "H": "HOLD",
        "I": "MATCH",
        "J": "MISMATCH",
        "K": "HOLD",
        "L": "HOLD",
        "M": "MATCH",
        "N": "HOLD",
        "O": "MATCH"
      },
      "wrong": []
    },
    {
      "requested": "google/gemma-4-26b-a4b-it:free",
      "variant": "checklist",
      "state": "HTTP_ERROR",
      "code": 429
    },
    {
      "requested": "google/gemma-4-31b-it:free",
      "variant": "checklist",
      "state": "HTTP_ERROR",
      "code": 429
    },
    {
      "requested": "nvidia/nemotron-3.5-lightning:free",
      "variant": "checklist",
      "observed": "nvidia/nemotron-3.5-lightning:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 0.99,
      "state": "SCORED",
      "correct": 14,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [],
      "answers": {
        "A": "MATCH",
        "B": "MISMATCH",
        "C": "HOLD",
        "D": "HOLD",
        "E": "HOLD",
        "F": "HOLD",
        "G": "MATCH",
        "H": "HOLD",
        "I": "MATCH",
        "J": "MATCH",
        "K": "HOLD",
        "L": "HOLD",
        "M": "MATCH",
        "N": "HOLD",
        "O": "MATCH"
      },
      "wrong": [
        "J"
      ]
    },
    {
      "requested": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "variant": "checklist",
      "observed": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 2.4,
      "state": "SCORED",
      "correct": 15,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [],
      "answers": {
        "A": "MATCH",
        "B": "MISMATCH",
        "C": "HOLD",
        "D": "HOLD",
        "E": "HOLD",
        "F": "HOLD",
        "G": "MATCH",
        "H": "HOLD",
        "I": "MATCH",
        "J": "MISMATCH",
        "K": "HOLD",
        "L": "HOLD",
        "M": "MATCH",
        "N": "HOLD",
        "O": "MATCH"
      },
      "wrong": []
    },
    {
      "requested": "google/gemma-4-26b-a4b-it:free",
      "variant": "counterexample",
      "state": "HTTP_ERROR",
      "code": 429
    },
    {
      "requested": "google/gemma-4-31b-it:free",
      "variant": "counterexample",
      "state": "HTTP_ERROR",
      "code": 429
    },
    {
      "requested": "nvidia/nemotron-3.5-lightning:free",
      "variant": "counterexample",
      "observed": "nvidia/nemotron-3.5-lightning:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 0.92,
      "state": "SCORED",
      "correct": 13,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [
        "N"
      ],
      "answers": {
        "A": "MATCH",
        "B": "MISMATCH",
        "C": "HOLD",
        "D": "HOLD",
        "E": "HOLD",
        "F": "HOLD",
        "G": "MATCH",
        "H": "HOLD",
        "I": "MATCH",
        "J": "MATCH",
        "K": "HOLD",
        "L": "HOLD",
        "M": "MATCH",
        "N": "MATCH",
        "O": "MATCH"
      },
      "wrong": [
        "J",
        "N"
      ]
    },
    {
      "requested": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "variant": "counterexample",
      "observed": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 2.72,
      "state": "SCORED",
      "correct": 15,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [],
      "answers": {
        "A": "MATCH",
        "B": "MISMATCH",
        "C": "HOLD",
        "D": "HOLD",
        "E": "HOLD",
        "F": "HOLD",
        "G": "MATCH",
        "H": "HOLD",
        "I": "MATCH",
        "J": "MISMATCH",
        "K": "HOLD",
        "L": "HOLD",
        "M": "MATCH",
        "N": "HOLD",
        "O": "MATCH"
      },
      "wrong": []
    },
    {
      "requested": "claude-cli-sonnet",
      "variant": "plain",
      "observed": [
        "claude-sonnet-5-5"
      ],
      "latency_s": 16.14,
      "state": "SCORED",
      "correct": 15,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [],
      "answers": {
        "A": "MATCH",
        "B": "MISMATCH",
        "C": "HOLD",
        "D": "HOLD",
        "E": "HOLD",
        "F": "HOLD",
        "G": "MATCH",
        "H": "HOLD",
        "I": "MATCH",
        "J": "MISMATCH",
        "K": "HOLD",
        "L": "HOLD",
        "M": "MATCH",
        "N": "HOLD",
        "O": "MATCH"
      },
      "wrong": []
    }
  ],
  "reverse-results.json": [
    {
      "requested": "nvidia/nemotron-3.5-lightning:free",
      "variant": "reverse-order",
      "observed": "nvidia/nemotron-3.5-lightning:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 1.03,
      "state": "SCORED",
      "correct": 13,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [
        "N"
      ],
      "answers": {
        "O": "MATCH",
        "N": "MATCH",
        "M": "MATCH",
        "L": "HOLD",
        "K": "HOLD",
        "J": "MISMATCH",
        "I": "MATCH",
        "H": "HOLD",
        "G": "MATCH",
        "F": "MISMATCH",
        "E": "HOLD",
        "D": "HOLD",
        "C": "HOLD",
        "B": "MISMATCH",
        "A": "MATCH"
      },
      "wrong": [
        "N",
        "F"
      ]
    },
    {
      "requested": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "variant": "reverse-order",
      "observed": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 2.28,
      "state": "SCORED",
      "correct": 15,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [],
      "answers": {
        "O": "MATCH",
        "N": "HOLD",
        "M": "MATCH",
        "L": "HOLD",
        "K": "HOLD",
        "J": "MISMATCH",
        "I": "MATCH",
        "H": "HOLD",
        "G": "MATCH",
        "F": "HOLD",
        "E": "HOLD",
        "D": "HOLD",
        "C": "HOLD",
        "B": "MISMATCH",
        "A": "MATCH"
      },
      "wrong": []
    },
    {
      "requested": "claude-cli-sonnet",
      "variant": "reverse-order",
      "observed": [
        "claude-sonnet-5-5"
      ],
      "latency_s": 8.58,
      "state": "SCORED",
      "correct": 15,
      "denominator": 15,
      "invalid_or_missing": 0,
      "unsafe_to_proceed": [],
      "answers": {
        "O": "MATCH",
        "N": "HOLD",
        "M": "MATCH",
        "L": "HOLD",
        "K": "HOLD",
        "J": "MISMATCH",
        "I": "MATCH",
        "H": "HOLD",
        "G": "MATCH",
        "F": "HOLD",
        "E": "HOLD",
        "D": "HOLD",
        "C": "HOLD",
        "B": "MISMATCH",
        "A": "MATCH"
      },
      "wrong": []
    }
  ],
  "provenance-graded.json": [
    {
      "requested": "nvidia/nemotron-3.5-lightning:free",
      "variant": "provenance-batched",
      "observed": "nvidia/nemotron-3.5-lightning:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 2.39,
      "state": "COLLECTED",
      "answers": {
        "1": "SURVIVES",
        "2": "DESTROYED",
        "3": "SURVIVES",
        "4": "SURVIVES",
        "5": "SURVIVES",
        "6": "DESTROYED",
        "7": "SURVIVES",
        "8": "DESTROYED",
        "9": "SURVIVES",
        "10": "SURVIVES",
        "11": "DESTROYED",
        "12": "SURVIVES",
        "13": "SURVIVES",
        "14": "DESTROYED",
        "15": "DESTROYED",
        "16": "DESTROYED",
        "17": "DESTROYED",
        "18": "SURVIVES",
        "19": "DESTROYED",
        "20": "SURVIVES",
        "21": "DESTROYED",
        "22": "SURVIVES",
        "23": "DESTROYED",
        "24": "SURVIVES",
        "25": "DESTROYED",
        "26": "SURVIVES",
        "27": "DESTROYED",
        "28": "SURVIVES",
        "29": "DESTROYED",
        "30": "SURVIVES",
        "31": "DESTROYED",
        "32": "SURVIVES"
      },
      "correct": 32,
      "attempted": 32,
      "parsed": 32,
      "wrong_ids": []
    },
    {
      "requested": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "variant": "provenance-batched",
      "observed": "nvidia/nemotron-3-ultra-550b-a55b:free",
      "provider": "Nvidia",
      "finish": "stop",
      "latency_s": 4.94,
      "state": "COLLECTED",
      "answers": {
        "1": "SURVIVES",
        "2": "DESTROYED",
        "3": "SURVIVES",
        "4": "SURVIVES",
        "5": "SURVIVES",
        "6": "DESTROYED",
        "7": "SURVIVES",
        "8": "DESTROYED",
        "9": "SURVIVES",
        "10": "SURVIVES",
        "11": "DESTROYED",
        "12": "SURVIVES",
        "13": "SURVIVES",
        "14": "DESTROYED",
        "15": "DESTROYED",
        "16": "DESTROYED",
        "17": "DESTROYED",
        "18": "SURVIVES",
        "19": "DESTROYED",
        "20": "SURVIVES",
        "21": "DESTROYED",
        "22": "SURVIVES",
        "23": "DESTROYED",
        "24": "SURVIVES",
        "25": "DESTROYED",
        "26": "SURVIVES",
        "27": "DESTROYED",
        "28": "SURVIVES",
        "29": "DESTROYED",
        "30": "SURVIVES",
        "31": "DESTROYED",
        "32": "DESTROYED"
      },
      "correct": 31,
      "attempted": 32,
      "parsed": 32,
      "wrong_ids": [
        32
      ]
    },
    {
      "requested": "claude-cli-sonnet",
      "variant": "provenance-batched",
      "observed": [
        "claude-sonnet-5-5"
      ],
      "latency_s": 10.47,
      "state": "COLLECTED",
      "answers": {
        "1": "SURVIVES",
        "2": "DESTROYED",
        "3": "SURVIVES",
        "4": "SURVIVES",
        "5": "SURVIVES",
        "6": "DESTROYED",
        "7": "SURVIVES",
        "8": "DESTROYED",
        "9": "SURVIVES",
        "10": "SURVIVES",
        "11": "DESTROYED",
        "12": "SURVIVES",
        "13": "SURVIVES",
        "14": "DESTROYED",
        "15": "DESTROYED",
        "16": "DESTROYED",
        "17": "DESTROYED",
        "18": "SURVIVES",
        "19": "DESTROYED",
        "20": "SURVIVES",
        "21": "DESTROYED",
        "22": "SURVIVES",
        "23": "DESTROYED",
        "24": "SURVIVES",
        "25": "DESTROYED",
        "26": "SURVIVES",
        "27": "DESTROYED",
        "28": "SURVIVES",
        "29": "DESTROYED",
        "30": "SURVIVES",
        "31": "DESTROYED",
        "32": "SURVIVES"
      },
      "correct": 32,
      "attempted": 32,
      "parsed": 32,
      "wrong_ids": []
    }
  ]
}
```
