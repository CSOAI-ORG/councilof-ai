# SPDX-License-Identifier: Apache-2.0
"""Correction links survive as typed OTLP fields without changing ordinary records."""
from copy import deepcopy
from pathlib import Path
import unittest

import event as E
from render import otel


class CorrectionLink(unittest.TestCase):
    def test_otel_transports_only_a_declared_canonical_predecessor(self):
        original = E.read_jsonl(Path(__file__).parent / "fixtures/events.jsonl")[0]
        correction = deepcopy(original)
        correction["supersedes"] = {"event_id": original["event_id"]}
        correction["event_id"] = E.compute_event_id(correction)
        records = otel.render_batch([original, correction])["resourceLogs"][0]["scopeLogs"][0]["logRecords"]
        attrs = [{x["key"]: x["value"] for x in record["attributes"]} for record in records]
        assert "csoai.supersedes.event_id" not in attrs[0]
        assert attrs[1]["csoai.supersedes.event_id"] == {"stringValue": original["event_id"]}
        assert attrs[1]["csoai.event_id"] == {"stringValue": correction["event_id"]}
        assert correction["event_id"] != original["event_id"]
        legacy = deepcopy(correction)
        legacy["supersedes"] = original["event_id"]
        legacy["event_id"] = E.compute_event_id(legacy)
        assert "csoai.supersedes.event_id" not in otel.attributes(legacy)
        for malformed in ("not-an-event-id", {"event_id": "not-an-event-id"}):
            bad = deepcopy(correction)
            bad["supersedes"] = malformed
            bad["event_id"] = E.compute_event_id(bad)
            with self.assertRaisesRegex(E.DoctrineError, "supersedes"):
                otel.log_record(bad)
