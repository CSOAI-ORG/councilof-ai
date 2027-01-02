import json
import unittest
from datetime import date, timedelta
from audit import parse, audit

DAY = date(2026, 12, 20)


def sample():
    rows = [{"axis": str(n), "age_days": n, "precision": "DAY", "age_is_minimum": False,
             "evidence_date": str(DAY - timedelta(days=n))} for n in (30, 31, 90, 91)]
    return {"state": "LIVE", "kind": "live-board-totals", "detail": "full",
            "reachable": True, "source": "https://councilof.ai/api/gspc",
            "not_a_certification": True, "as_of": {"fetched_at": str(DAY)+"T01:00:00Z"},
            "counts": [{"name": k, "value": n} for k, n in
                       [("axis_slots", 4), ("measured", 4), ("unmeasured", 0)]],
            "measurement_age": {"age_as_of_day": str(DAY), "no_evidence_date": 0,
                                "oldest": rows[-1]["evidence_date"], "newest": rows[0]["evidence_date"],
                                "per_axis": rows, "axes_by_age_days": {"0-30": 1, "31-90": 2, "91+": 1}}}


class TestAge(unittest.TestCase):
    def test_boundaries(self):
        b = sample()
        self.assertEqual([r["over_90"] for r in audit(b, DAY)["review"]], [True, False])
        b["measurement_age"]["per_axis"][2].update(precision="NOT_AFTER", age_is_minimum=True)
        self.assertIsNone(audit(b, DAY)["review"][1]["over_90"])

    def test_mutations(self):
        for change in (lambda a, r: r[0].update(axis="31"),
                       lambda a, r: r[0].update(age_days=29),
                       lambda a, r: r[1].update(evidence_date="2026-12-21", age_days=-1),
                       lambda a, r: r[1].update(precision="NOT_AFTER"),
                       lambda a, r: r.pop(),
                       lambda a, r: a.update(oldest=str(DAY)),
                       lambda a, r: a.update(age_as_of_day="2026-12-19"),
                       lambda a, r: a["axes_by_age_days"].update({"0-30": 2, "31-90": 1})):
            b = sample()
            a = b["measurement_age"]
            change(a, a["per_axis"])
            with self.assertRaises(ValueError):
                audit(b, DAY)

    def test_capture(self):
        msg = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {
            "isError": False, "structuredContent": sample()}})
        self.assertEqual(parse(msg), parse("event: message\ndata: "+msg))
        for raw in ("data: "+msg+"\ndata: "+msg, '{"id":1,'+msg[1:]):
            with self.assertRaises(ValueError):
                parse(raw)
        with self.assertRaises(ValueError):
            audit(parse(msg), DAY + timedelta(days=1))


if __name__ == "__main__":
    unittest.main()
