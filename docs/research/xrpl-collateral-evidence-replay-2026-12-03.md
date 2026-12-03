# XRP Ledger evidence replay for collateral operations

Captured 3 December 2026 UTC. Both endpoints listed in the XRP Ledger public server documentation reported the same closed, validated ledger header at height 108730276. The endpoints reported the same network-wide XRP supply field. This control is a reproducible public header comparison. The comparison statements below are fictional and derived from the header for testing. No fund position, collateral eligibility, reserve adequacy, settlement, or human decision was assessed.

The replay evaluates one positive control and six HOLD cases: quantity mismatch, stale statement, missing statement, wrong unit, wrong ledger, and future statement. The claimed source hashes refer to the raw bytes recorded below. Publication scope is this experiment only.

Reproduce with Python 3.11 or newer. Save the following block as `replay.py` and run `python3 replay.py`. It uses the standard library and requires no network access. The reported quantity is expressed as an integer number of drops.

```python
#!/usr/bin/env python3
"""Read-only collateral evidence replay using real XRPL headers and simulated statements."""
from datetime import datetime, timedelta
from hashlib import sha256
import json

SOURCES = {
    "xrpl-a.raw": "https://xrplcluster.com/",
    "xrpl-b.raw": "https://s1.ripple.com:51234/",
}
RAW = {
    'xrpl-a.raw': b'{"result":{"ledger":{"account_hash":"DF5D2BB7C5A96259343B4A1CCFF1A61988CB2DDF688A4B4E9E9798FB9DC3B77D","close_flags":0,"close_time":849587941,"close_time_human":"2026-Dec-03 04:39:01.000000000 UTC","close_time_iso":"2026-12-03T04:39:01Z","close_time_resolution":10,"closed":true,"ledger_hash":"9AC893A6ECDFA626CDDDB95D2FDD082765BCEBD07E32DCB7F793847B7D0BE779","ledger_index":"108730276","parent_close_time":849587940,"parent_hash":"86732F35D21A25146BC6D2B3716EE3AD8F00A973D4971F0B655A4F364A087F36","total_coins":"99985528596849500","transaction_hash":"BEC466E0C3AE667C85186F33B5E8F7B006CED2DEEF9B1F70729F0CD28EC59BC9"},"ledger_hash":"9AC893A6ECDFA626CDDDB95D2FDD082765BCEBD07E32DCB7F793847B7D0BE779","ledger_index":108730276,"validated":true,"status":"success"}}',
    'xrpl-b.raw': b'{"result":{"ledger_hash":"9AC893A6ECDFA626CDDDB95D2FDD082765BCEBD07E32DCB7F793847B7D0BE779","ledger_index":108730276,"validated":true,"ledger":{"account_hash":"DF5D2BB7C5A96259343B4A1CCFF1A61988CB2DDF688A4B4E9E9798FB9DC3B77D","close_flags":0,"close_time":849587941,"close_time_human":"2026-Dec-03 04:39:01.000000000 UTC","close_time_resolution":10,"close_time_iso":"2026-12-03T04:39:01Z","ledger_hash":"9AC893A6ECDFA626CDDDB95D2FDD082765BCEBD07E32DCB7F793847B7D0BE779","parent_close_time":849587940,"parent_hash":"86732F35D21A25146BC6D2B3716EE3AD8F00A973D4971F0B655A4F364A087F36","total_coins":"99985528596849500","transaction_hash":"BEC466E0C3AE667C85186F33B5E8F7B006CED2DEEF9B1F70729F0CD28EC59BC9","ledger_index":"108730276","closed":true},"status":"success"},"warnings":[{"id":2001,"message":"This is a clio server. clio only serves validated data. If you want to talk to rippled, include \'ledger_index\':\'current\' in your request"}]}',
}

EXPECTED = ("108730276", "9AC893A6ECDFA626CDDDB95D2FDD082765BCEBD07E32DCB7F793847B7D0BE779")
REFERENCE = ("xrpl:mainnet", "XRP", "drops", "network-header-control")


def digest(bb):
    return sha256(bb).hexdigest()


def anchor(raw):
    result = json.loads(raw)["result"]
    ledger = result["ledger"]
    identity = (str(result["ledger_index"]), result["ledger_hash"])
    inner_identity = (str(ledger["ledger_index"]), ledger["ledger_hash"])
    if result["validated"] is not True or ledger["closed"] is not True:
        raise ValueError("ledger is not closed and validated")
    if identity != EXPECTED or inner_identity != identity:
        raise ValueError("ledger identity disagrees with the pinned header")
    return identity + (ledger["close_time_iso"], int(ledger["total_coins"]))


def evaluate(record, as_of, header):
    if record is None:
        return "HOLD", "STATEMENT_MISSING"
    if record["reference"] != REFERENCE or record["ledger_hash"] != header[1]:
        return "HOLD", "WRONG_SUBJECT_OR_LEDGER"
    if not as_of - timedelta(seconds=60) <= record["as_of"] <= as_of:
        return "HOLD", "OUTSIDE_FRESHNESS_WINDOW"
    if record["quantity"] != header[3]:
        return "HOLD", "QUANTITY_MISMATCH"
    return "SIMULATED_MATCH", "VALUES_AGREE_IN_TEST"


def main():
    sources = RAW
    observed = {name: anchor(raw) for name, raw in sources.items()}
    a, b = observed.values()
    if a != b:
        raise ValueError("public observations disagree")
    as_of = datetime.fromisoformat(a[2])
    statement = {"reference": REFERENCE, "ledger_hash": a[1], "as_of": as_of, "quantity": a[3]}
    cases = {
        "match": (statement, ("SIMULATED_MATCH", "VALUES_AGREE_IN_TEST")),
        "quantity_mismatch": ({**statement, "quantity": a[3] - 1}, ("HOLD", "QUANTITY_MISMATCH")),
        "stale": ({**statement, "as_of": as_of - timedelta(seconds=61)}, ("HOLD", "OUTSIDE_FRESHNESS_WINDOW")),
        "missing": (None, ("HOLD", "STATEMENT_MISSING")),
        "wrong_asset_or_unit": ({**statement, "reference": (*REFERENCE[:2], "XRP", REFERENCE[3])}, ("HOLD", "WRONG_SUBJECT_OR_LEDGER")),
        "wrong_ledger": ({**statement, "ledger_hash": "0" * 64}, ("HOLD", "WRONG_SUBJECT_OR_LEDGER")),
        "future_statement": ({**statement, "as_of": as_of + timedelta(seconds=1)}, ("HOLD", "OUTSIDE_FRESHNESS_WINDOW")),
    }
    results = {}
    for name, (record, expected) in cases.items():
        actual = evaluate(record, as_of, a)
        if actual != expected:
            raise AssertionError((name, expected, actual))
        results[name] = dict(zip(("decision", "reason"), actual))
    print(json.dumps({
        "schema": "csoai.public-ledger-replay/0.1",
        "evidence_class": "public_rpc_observation_and_simulated_statements",
        "ledger": {"network": REFERENCE[0], "index": a[0], "hash": a[1], "closed_at": a[2], "reported_total_coins_drops": str(a[3])},
        "sources": {name: {"endpoint": SOURCES[name], "sha256": digest(raw)} for name, raw in sources.items()},
        "cases": results,
        "real_collateral_status": "UNASSESSED",
        "authority": None
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
```

## Machine-readable results

```json
{
  "authority": null,
  "cases": {
    "future_statement": {
      "decision": "HOLD",
      "reason": "OUTSIDE_FRESHNESS_WINDOW"
    },
    "match": {
      "decision": "SIMULATED_MATCH",
      "reason": "VALUES_AGREE_IN_TEST"
    },
    "missing": {
      "decision": "HOLD",
      "reason": "STATEMENT_MISSING"
    },
    "quantity_mismatch": {
      "decision": "HOLD",
      "reason": "QUANTITY_MISMATCH"
    },
    "stale": {
      "decision": "HOLD",
      "reason": "OUTSIDE_FRESHNESS_WINDOW"
    },
    "wrong_asset_or_unit": {
      "decision": "HOLD",
      "reason": "WRONG_SUBJECT_OR_LEDGER"
    },
    "wrong_ledger": {
      "decision": "HOLD",
      "reason": "WRONG_SUBJECT_OR_LEDGER"
    }
  },
  "evidence_class": "public_rpc_observation_and_simulated_statements",
  "ledger": {
    "closed_at": "2026-12-03T04:39:01Z",
    "hash": "9AC893A6ECDFA626CDDDB95D2FDD082765BCEBD07E32DCB7F793847B7D0BE779",
    "index": "108730276",
    "network": "xrpl:mainnet",
    "reported_total_coins_drops": "99985528596849500"
  },
  "real_collateral_status": "UNASSESSED",
  "schema": "csoai.public-ledger-replay/0.1",
  "sources": {
    "xrpl-a.raw": {
      "endpoint": "https://xrplcluster.com/",
      "sha256": "38cc9cc41ef863166de263fadd04156b39cd40d0f09cec7298c8130a35437c6f"
    },
    "xrpl-b.raw": {
      "endpoint": "https://s1.ripple.com:51234/",
      "sha256": "0d4f91cdadaedb1592c40f762a7051b1c96a8c9a6ce811bfc240520ba6642f01"
    }
  }
}
```
