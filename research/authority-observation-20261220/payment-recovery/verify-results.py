#!/usr/bin/env python3
"""Validate recorded test invariants, not blockchain finality or report authenticity."""
import json, sys, collections, re
from pathlib import Path

def check(doc):
    assert doc["payCrashes"] in (7,8)
    assert doc["refundCrashes"] == doc["reconciledRefund"] == 1
    assert doc["competingWorkers"] == 2 and doc["raceUniqueRefund"] == 1
    assert doc["duplicateSuccessfulRefunds"] == 0
    assert doc["heldUnknownOrInvalid"] == 5 and doc["noSettlement"] == 1
    assert (doc["payerBalance"],doc["recipientBalance"]) == (95,5)
    groups=collections.defaultdict(list)
    for row in doc["records"]:
        groups[row["id"]].append(row)
        for k in ("payment","refund"):
            if k in row: assert re.fullmatch("0x[0-9a-f]{64}",row[k])
    assert set(groups) == {"withdrawn","race","unknown","delivered","wrong-binding","duplicate-role","tampered","unpaid"} | ({"rollback"} if doc["payCrashes"]==8 else set())
    assert [r["result"] for r in groups["withdrawn"]] == ["REFUND_ALREADY_CONFIRMED"]*2
    assert {r["result"] for r in groups["race"]} == {"REFUND_CONFIRMED","REFUND_RACE_RECONCILED"}
    assert len(groups["race"]) == 2
    for id in ("withdrawn","race"):
        assert len({r["refund"] for r in groups[id]}) == 1
        assert len({r["payment"] for r in groups[id]}) == 1
    assert groups["withdrawn"][0]["refund"] != groups["race"][0]["refund"]
    for id in ("unknown","delivered","wrong-binding","duplicate-role","tampered"):
        assert len(groups[id])==1 and groups[id][0]["result"]=="HOLD_UNRESOLVED" and "refund" not in groups[id][0]
    assert groups["unpaid"] == [{"id":"unpaid","result":"NO_SETTLEMENT"}]
    if doc["payCrashes"]==8:
        assert doc["rollbackHold"]==doc["rpcOutageFailClosed"]==1
        assert groups["rollback"]==[{"id":"rollback","result":"HOLD_PREVIOUS_SETTLEMENT_MISSING"}]
    assert len([e for e in doc["exits"] if e["mode"]=="pay-crash" and e["exit"]==73])==doc["payCrashes"]
    assert len([e for e in doc["exits"] if e["mode"]=="refund-crash" and e["exit"]==74])==1
    assert len(doc["exits"])==doc["payCrashes"]+1

for arg in sys.argv[1:]:
    check(json.loads(Path(arg).read_text()))
    print("PASS",Path(arg).name)
assert len(sys.argv)>1
