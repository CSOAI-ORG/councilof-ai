#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify EXACT OpenTelemetry file exporter readback, including multiplicity.

Original retained OpenShell v0.1.2 readback has 3 real captured evaluation
events. A dictionary keyed only by csoai.event_id silently overwrote duplicate
events and ignored extra collector rows; that made an altered trace look
IDENTICAL. This checker accounts for every log record and attribute, and
keeps an explicit UNCHECKABLE result for malformed inputs.

Usage: python3 check.py [SENT.otlp.json] [READBACK.jsonl]
No network access, provider inference or production state writes.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sys

EVENT_ID = re.compile(r"^sha256:[0-9a-f]{64}$")


class Uncheckable(ValueError):
    pass


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Uncheckable("duplicate JSON object member")
        result[key] = value
    return result


def _reject_json_constant(_constant):
    raise Uncheckable("nonstandard JSON numeric constant")


def _strict_loads(text):
    return json.loads(text, object_pairs_hook=_unique_json_object,
                      parse_constant=_reject_json_constant)


def _checked_anyvalue(value, depth=0):
    """Keep the union arm, reject ambiguous nested structures and scalar types.

    This is a bounded exact JSON readback check, not an OTLP conformance
    validator or a claim about the underlying event.
    """
    if depth > 64 or not isinstance(value, dict) or len(value) != 1:
        raise Uncheckable("attribute has missing/ambiguous OTLP value")
    name, val = next(iter(value.items()))
    if name in {"stringValue", "bytesValue"}:
        if type(val) is not str:
            raise Uncheckable("OTLP string/bytes value has wrong JSON type")
    elif name == "boolValue":
        if type(val) is not bool:
            raise Uncheckable("OTLP boolean has wrong JSON type")
    elif name == "intValue":
        if type(val) is int:
            number = val
        elif type(val) is str and re.fullmatch(r"-?(0|[1-9][0-9]*)", val) and len(val) <= 20:
            number = int(val)
        else:
            raise Uncheckable("OTLP integer has wrong JSON type")
        if not -(2**63) <= number < 2**63:
            raise Uncheckable("OTLP integer outside int64")
    elif name == "doubleValue":
        if type(val) in (float, int):
            try:
                finite = math.isfinite(val)
            except OverflowError:
                finite = False
            if not finite:
                raise Uncheckable("nonfinite numeric JSON")
        elif type(val) is not str or val not in ("NaN", "Infinity", "-Infinity"):
            raise Uncheckable("OTLP double has wrong JSON type")
    elif name in {"arrayValue", "kvlistValue"}:
        if not isinstance(val, dict) or set(val) - {"values"} or not isinstance(val.get("values", []), list):
            raise Uncheckable("invalid OTLP nested values")
        keys = set()
        for item in val.get("values", []):
            if name == "kvlistValue":
                if (not isinstance(item, dict) or set(item) != {"key", "value"}
                        or type(item["key"]) is not str or item["key"] in keys):
                    raise Uncheckable("duplicate or invalid nested OTLP key")
                keys.add(item["key"])
                item = item["value"]
            _checked_anyvalue(item, depth+1)
    else:
        raise Uncheckable("unsupported OTLP attribute value type")
    return name, val


def _attr_value(entry):
    return _checked_anyvalue(entry.get("value"))[1]


def _typed_value_fingerprint(value):
    # Sorted object keys are immaterial; JSON type and AnyValue arm are not.
    # Unlike Python equality, serialization never equates true with 1.
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def records(doc):
    """Flatten every physical log entry; DO NOT coalesce by event_id."""
    if not isinstance(doc, dict) or not isinstance(doc.get("resourceLogs"), list):
        raise Uncheckable("resourceLogs absent or invalid")
    out = []
    for resource in doc["resourceLogs"]:
        if not isinstance(resource, dict) or not isinstance(resource.get("scopeLogs"), list):
            raise Uncheckable("scopeLogs absent or invalid")
        for scope in resource["scopeLogs"]:
            if not isinstance(scope, dict) or not isinstance(scope.get("logRecords"), list):
                raise Uncheckable("logRecords absent or invalid")
            for record in scope["logRecords"]:
                if not isinstance(record, dict) or not isinstance(record.get("attributes"), list):
                    raise Uncheckable("record attributes absent or invalid")
                attrs = {}
                typed_attrs = {}
                for attr in record["attributes"]:
                    if not isinstance(attr, dict) or not isinstance(attr.get("key"), str):
                        raise Uncheckable("invalid OTLP attribute key")
                    key = attr["key"]
                    if key in attrs:
                        raise Uncheckable("duplicate OTLP attribute key")
                    arm, attrs[key] = _checked_anyvalue(attr.get("value"))
                    typed_attrs[key] = _typed_value_fingerprint(attr["value"])
                    if key == "csoai.event_id" and arm != "stringValue":
                        raise Uncheckable("missing or invalid csoai.event_id")
                eid = attrs.get("csoai.event_id")
                if not isinstance(eid, str) or not EVENT_ID.fullmatch(eid):
                    raise Uncheckable("missing or invalid csoai.event_id")
                event_name = record.get("eventName")
                timestamp = record.get("timeUnixNano")
                if not isinstance(event_name, str) or not event_name or not isinstance(timestamp, str) or not re.fullmatch(r"[0-9]+", timestamp):
                    raise Uncheckable("missing/invalid eventName or timestamp")
                out.append({
                    "event_id": eid,
                    "eventName": event_name,
                    "timeUnixNano": timestamp,
                    "attributes": attrs,
                    "typed_attributes": typed_attrs,
                })
    if not out:
        raise Uncheckable("zero log records; empty is not identical")
    return out


def flat(doc):
    """Backward-compatible helper: reject duplicates instead of overwriting."""
    out = {}
    for event in records(doc):
        eid = event["event_id"]
        if eid in out:
            raise Uncheckable("duplicate csoai.event_id")
        out[eid] = {k: v for k, v in event.items() if k not in {"event_id", "typed_attributes"}}
    return out


def _read_readback_with_hash(path):
    entries = []
    count = 0
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for raw in file:
            digest.update(raw)
            if not raw.strip():
                continue
            count += 1
            if count > 100000:
                raise Uncheckable("too many JSONL envelopes")
            try:
                entries.extend(records(_strict_loads(raw.decode("utf-8"))))
            except (json.JSONDecodeError, UnicodeError) as exc:
                raise Uncheckable("malformed collector JSONL") from exc
    if not entries:
        raise Uncheckable("empty collector readback")
    return entries, digest.hexdigest()


def read_readback(path):
    return _read_readback_with_hash(path)[0]


def compare(sent_path, back_path):
    try:
        sent_bytes = Path(sent_path).read_bytes()
        sent = records(_strict_loads(sent_bytes.decode("utf-8")))
        sent_digest = hashlib.sha256(sent_bytes).hexdigest()
        back, back_digest = _read_readback_with_hash(back_path)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise Uncheckable("malformed OTLP sent payload") from exc

    counts_sent = Counter(x["event_id"] for x in sent)
    counts_back = Counter(x["event_id"] for x in back)
    sent_map = {x["event_id"]: x for x in sent}
    back_map = {x["event_id"]: x for x in back}
    missing = sorted(set(sent_map) - set(back_map))
    unexpected = sorted(set(back_map) - set(sent_map))
    duplicated_sent = sorted(eid for eid, n in counts_sent.items() if n > 1)
    duplicated_readback = sorted(eid for eid, n in counts_back.items() if n > 1)
    changed = sorted(eid for eid in set(sent_map) & set(back_map) if sent_map[eid] != back_map[eid])
    identical = (bool(sent) and bool(back)
                 and len(sent) == len(back)
                 and not (missing or unexpected or duplicated_sent or duplicated_readback or changed))
    rows = []
    for eid in sorted(sent_map):
        match = eid in back_map and eid not in changed and eid not in duplicated_readback and eid not in duplicated_sent
        row = back_map.get(eid, {})
        rows.append({
            "event_id": eid,
            "read_back": eid in back_map,
            "identical": match,
            "eventName": row.get("eventName"),
            "state": row.get("attributes", {}).get("gen_ai.evaluation.score.label"),
        })
    return {
        "schema": "csoai.openshell-otel-exact-readback/0.2",
        "sent_sha256": sent_digest,
        "readback_sha256": back_digest,
        "records_sent": len(sent),
        "records_read_back": len(back),
        "unique_sent_event_ids": len(sent_map),
        "unique_readback_event_ids": len(back_map),
        "missing_event_ids": missing,
        "unexpected_event_ids": unexpected,
        "duplicate_sent_event_ids": duplicated_sent,
        "duplicate_readback_event_ids": duplicated_readback,
        "changed_event_ids": changed,
        "records": rows,
        "result": "IDENTICAL" if identical else "MISMATCH",
        "collector_record_content_independently_verified": False,
        "runtime_effectiveness_verified": False,
        "source_capture_signature_verified": False,
    }


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 2:
        print("usage: check.py [SENT.otlp.json] [READBACK.jsonl]", file=sys.stderr)
        return 2
    sent = args[0] if len(args) >= 1 else "data/openshell.otlp.json"
    back = args[1] if len(args) >= 2 else "data/readback-otelcol-contrib-v0.162.0.jsonl"
    try:
        report = compare(sent, back)
    except (Uncheckable, OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"result": "UNCHECKABLE", "reason": type(exc).__name__,
                          "actual_effect_verified": False}, sort_keys=True))
        return 2
    print(json.dumps(report, indent=1, sort_keys=True))
    return 0 if report["result"] == "IDENTICAL" else 1


if __name__ == "__main__":
    sys.exit(main())
