import unittest
from qualification import transport_parse_qualification as q
class Qualification(unittest.TestCase):
    def test_complete(self): self.assertEqual(q(3,0,0,2,3)["qualification"],"PARSE_COMPLETE")
    def test_mixed(self): self.assertEqual(q(3,2,1,1,3)["unparsed_nontransport_rows"],1)
    def test_no_rows(self): self.assertEqual(q(0,0,0,0,3)["qualification"],"NO_ROWS")
    def test_missing(self): self.assertEqual(q(2,0,0,2,3)["missing_panel_rows"],1)
    def test_impossible_transport(self): self.assertRaises(ValueError,q,2,1,2,0,3)
    def test_impossible_correct(self): self.assertRaises(ValueError,q,2,1,0,2,3)
    def test_excess_rows(self): self.assertRaises(ValueError,q,4,0,0,0,3)

import unittest
from gspc_daily_freshness import *
class Daily(unittest.TestCase):
 def test_yesterday(self):self.assertEqual(daily_due("2026-12-31","EXACT","2027-01-01",True)["due"],"DUE_OLDER_DATE")
 def test_today_unverified(self):self.assertEqual(daily_due("2027-01-01","EXACT","2027-01-01")["due"],"DUE_UNVERIFIED_TODAY")
 def test_today_verified(self):self.assertEqual(daily_due("2027-01-01","EXACT","2027-01-01",True)["due"],"VERIFIED_TODAY")
 def test_not_after(self):self.assertEqual(daily_due("2027-01-01","NOT_AFTER","2027-01-01",True)["due"],"DUE_MINIMUM_AGE_ONLY")
 def test_future(self):self.assertEqual(daily_due("2027-01-02","DAY","2027-01-01")["due"],"HOLD_FUTURE_DATE")
 def test_missing_date(self):self.assertEqual(daily_due(None,"DAY","2027-01-01")["due"],"DUE_NO_DATE")
 def test_bad_date(self):self.assertEqual(daily_due("invalid","DAY","2027-01-01")["due"],"HOLD_BAD_DATE")
 def test_strict_inputs(self):self.assertEqual(review_eligibility(True,False,True,True),"HOLD_NO_QUALIFIED_EXECUTION")
 def test_eligible_not_dispatch(self):self.assertEqual(review_eligibility(True,True,True,True),"REVIEW_ELIGIBLE_NOT_DISPATCHED")
 def test_missing_roster(self):self.assertRaises(ValueError,report,{"axes":[]},{})
 def test_routes(self):self.assertIn("HELD",route("care"));self.assertIn("SEPARATE",route("jail"));self.assertIn("RETIRED",route("swarm"))


class ExistingRunnerIntegration(unittest.TestCase):
    def test_dynamic_load_and_governance_legacy_denominator(self):
        import importlib.util, json, os, sys, tempfile
        from pathlib import Path
        from unittest import mock
        ci = Path(__file__).resolve().parent
        spec = importlib.util.spec_from_file_location("_groq_dynamic_fixture", ci/"groq-pulse.py")
        groq = importlib.util.module_from_spec(spec)
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network forbidden")), \
             mock.patch("socket.create_connection", side_effect=AssertionError("network forbidden")):
            spec.loader.exec_module(groq)
            runner = groq.load_runner()
            runner.PROVIDERS = {"test:fixture":"GSPC_CANDIDATE_TEST_ONLY", "test:held":"GSPC_CANDIDATE_MISSING_TEST_ONLY"}
            runner.series_window = lambda _: None
            runner.fetch_bank = lambda: ([("one","PROHIBITED"),("two","HIGH_RISK"),("three","LIMITED_RISK")], "synthetic")
            def classify(model,scenario,cred,**kwargs):
                if scenario == "one": return "PROHIBITED"
                if scenario == "two": return "no valid label"
                raise runner.Unreachable("synthetic transport")
            runner.classify = classify
            with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"GSPC_CANDIDATE_TEST_ONLY":"INERT"}, clear=True), \
                 mock.patch.object(sys,"argv",["frontier-runner.py","--limit","3","--run-id","synthetic","--out-dir",t]):
                self.assertEqual(runner.main(),0)
                d=json.loads((Path(t)/"summary.json").read_text())
                from qualification import qualify_artifact
                before = (Path(t)/"summary.json").read_bytes(), (Path(t)/"rows.jsonl").read_bytes()
                report = qualify_artifact(Path(t), "governance")
                raw = json.dumps(report)
                self.assertNotIn("synthetic transport", raw)
                self.assertNotIn("no valid label", raw)
                self.assertTrue(report["no_dispatch"])
                self.assertEqual(before, ((Path(t)/"summary.json").read_bytes(), (Path(t)/"rows.jsonl").read_bytes()))
                from qualification import main
                import contextlib, io
                buffer = io.StringIO()
                with contextlib.redirect_stdout(buffer):
                    self.assertEqual(main([t, "--lane", "governance"]), 0)
                self.assertEqual(json.loads(buffer.getvalue()), report)
                from gspc_daily_freshness import aggregate_artifacts
                aggregate = aggregate_artifacts(["governance="+t])
                self.assertEqual(aggregate["governance"][0]["legacy_n_graded"],3)
                self.assertEqual(aggregate["governance"][0]["missing_panel_rows"],3)
                self.assertEqual(aggregate["governance"][0]["source_sha256"],report["source_sha256"])
                self.assertRaises(ValueError,aggregate_artifacts,["governance="+t,"governance="+t])
                # Independently test mismatch refusal without changing the runner.
                d["providers"]["test:fixture"]["n_graded"] = 1
                (Path(t)/"summary.json").write_text(json.dumps(d))
                self.assertRaises(ValueError, qualify_artifact, Path(t), "governance")
                (Path(t)/"summary.json").write_bytes(before[0])
                d=json.loads(before[0])
            actual=d["providers"]["test:fixture"]; held=d["providers"]["test:held"]
            self.assertEqual(actual["n_graded"],3)  # governance denominator deliberately unchanged
            self.assertEqual(actual["correct"],1)
            self.assertFalse(d["comparable_to_board"])
            self.assertEqual(report["providers"]["test:fixture"]["parsed_label_rows"],1)
            self.assertEqual(report["providers"]["test:fixture"]["transport_error_rows"],1)
            self.assertEqual(report["providers"]["test:fixture"]["unparsed_nontransport_rows"],1)
            self.assertEqual(report["providers"]["test:held"]["qualification"],"NO_ROWS")
            self.assertEqual(report["providers"]["test:held"]["missing_panel_rows"],3)
