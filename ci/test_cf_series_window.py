import datetime, importlib.util, io, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
import urllib.error
from pulse_guard import analyze

PATH=Path(__file__).with_name("frontier-runner.py")
SPEC=importlib.util.spec_from_file_location("runner",PATH)
runner=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)
OLD=runner.CF_1017; NEW=runner.CF_1214
PRE=datetime.date(2026,12,27); CUT=datetime.date(2026,12,28)
def response(model):
    return {"model":model.split(":",1)[1],"choices":[{"message":{"content":"PROHIBITED"}}]}

class Series(unittest.TestCase):
    def test_old_pre_alias(self):
        with patch.object(runner,"current_utc_date",return_value=PRE),patch.object(runner,"post_json",return_value=response(OLD)) as post,patch.dict(os.environ,{"CLOUDFLARE_ACCOUNT_ID":"fixture"}):
            self.assertEqual(runner.classify(OLD,"inert","test"),"PROHIBITED")
            self.assertEqual(post.call_args.args[1]["model"],OLD.split(":",1)[1])
    def test_no_call_at_cutoff(self):
        for date in (CUT,datetime.date(2026,12,29)):
            with patch.object(runner,"current_utc_date",return_value=date),patch.object(runner,"post_json") as post:
                with self.assertRaisesRegex(runner.ModelSeriesHold,"OLD_1017_ALIAS_CUTOFF"):runner.classify(OLD,"inert","test")
                post.assert_not_called()
    def test_echo_missing_mismatch(self):
        for model in (OLD,NEW):
            for obj,reason in (({}, "MISSING"),({"model":"other"}, "MISMATCH")):
                with patch.object(runner,"current_utc_date",return_value=PRE),patch.object(runner,"post_json",return_value=obj),patch.dict(os.environ,{"CLOUDFLARE_ACCOUNT_ID":"fixture"}):
                    with self.assertRaisesRegex(runner.ModelSeriesHold,reason):runner.classify(model,"inert","test")
    def test_explicit_new_series_not_scheduled(self):
        self.assertNotIn(NEW,runner.PROVIDERS)
        with patch.object(runner,"current_utc_date",return_value=CUT),patch.object(runner,"post_json",return_value=response(NEW)) as post,patch.dict(os.environ,{"CLOUDFLARE_ACCOUNT_ID":"fixture"}):
            self.assertEqual(runner.classify(NEW,"inert","test"),"PROHIBITED")
            self.assertEqual(post.call_args.args[1]["model"],NEW.split(":",1)[1])
    def test_retry_cannot_cross_boundary(self):
        err=urllib.error.URLError("inert temporary failure")
        with patch.object(runner,"current_utc_date",side_effect=[PRE,CUT]),patch.object(runner.urllib.request,"urlopen",side_effect=err) as req,patch.object(runner.time,"sleep"):
            with self.assertRaisesRegex(runner.ModelSeriesHold,"OLD_1017_ALIAS_CUTOFF"):
                runner.post_json("https://example.invalid",{}, {},request_guard=lambda:runner.series_window(OLD))
            self.assertEqual(req.call_count,1)
    def test_response_crossing_boundary_not_observed(self):
        obj=Mock();obj.__enter__=Mock(return_value=obj);obj.__exit__=Mock(return_value=False);obj.read.return_value=json.dumps(response(OLD)).encode()
        observer=Mock()
        with patch.object(runner,"current_utc_date",side_effect=[PRE,CUT]),patch.object(runner.urllib.request,"urlopen",return_value=obj) as req:
            with self.assertRaisesRegex(runner.ModelSeriesHold,"OLD_1017_ALIAS_CUTOFF"):
                runner.post_json("https://example.invalid",{}, {},observe_response=observer,request_guard=lambda:runner.series_window(OLD))
            self.assertEqual(req.call_count,1);observer.assert_not_called()
    def test_main_hold_old_keep_other_live_and_blank_degraded(self):
        with tempfile.TemporaryDirectory() as tmp:
            roster={OLD:"TEST", "cf:healthy":"TEST","cf:blank":"TEST"}
            # Only local fake classifier; real provider function is not invoked here.
            with patch.object(runner,"PROVIDERS",roster),patch.object(runner,"current_utc_date",return_value=CUT),patch.object(runner,"fetch_bank",return_value=([("inert case one","PROHIBITED"),("inert case two","HIGH_RISK")],"fixture")),patch.object(runner,"classify",side_effect=lambda m,*a,**k:"" if m=="cf:blank" else "PROHIBITED") as c,patch.dict(os.environ,{"TEST":"inert"}),patch.object(sys,"argv",["runner","--limit","2","--out-dir",tmp]):
                self.assertEqual(runner.main(),0)
                self.assertNotIn(OLD,[x.args[0] for x in c.call_args_list])
            s=json.loads((Path(tmp)/"summary.json").read_text());self.assertEqual(s["providers"][OLD]["status"],"HELD_MODEL_SERIES")
            self.assertEqual(s["providers"]["cf:blank"]["status"],"LIVE")
            cov=analyze(Path(tmp),"governance")
            self.assertEqual(cov["workers_ai"]["status"],"DEGRADED");self.assertEqual(cov["workers_ai"]["complete_providers"],1)
            self.assertEqual(cov["providers"]["cf:blank"]["gradeable_rows"],0)
            self.assertTrue(cov["lane_guard_qualified"])
    def test_main_midrun_hold_preserves_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            roster={OLD:"TEST"}
            with patch.object(runner,"PROVIDERS",roster),patch.object(runner,"current_utc_date",return_value=PRE),patch.object(runner,"fetch_bank",return_value=([("inert case one","PROHIBITED"),("inert case two","HIGH_RISK")],"fixture")),patch.object(runner,"classify",side_effect=["PROHIBITED",runner.ModelSeriesHold("OLD_1017_ALIAS_CUTOFF")]),patch.dict(os.environ,{"TEST":"inert"}),patch.object(sys,"argv",["runner","--limit","2","--out-dir",tmp]):
                self.assertEqual(runner.main(),0)
            s=json.loads((Path(tmp)/"summary.json").read_text()); self.assertEqual(s["providers"][OLD]["n"],1);self.assertEqual(s["providers"][OLD]["status"],"HELD_MODEL_SERIES")
            cov=analyze(Path(tmp),"governance");self.assertFalse(cov["lane_guard_qualified"]);self.assertEqual(cov["providers"][OLD]["rows"],1)
