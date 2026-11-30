"""Offline response-shape controls for the aggregate counter workflow; no real KV access."""
import contextlib
import datetime
import io
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs,unquote

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/loops-verify-count.yml"
SCRIPT = re.search(r"(?ms)^          python3 - <<'PY'\n(.*?)^          PY$", WORKFLOW.read_text()).group(1)
CODE = compile("\n".join(line[10:] if line.startswith("          ") else line for line in SCRIPT.splitlines()), str(WORKFLOW), "exec")
NS = "a"*32
YESTERDAY = (datetime.datetime.now(datetime.timezone.utc).date()-datetime.timedelta(days=1)).isoformat()
TODAY = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
K1 = "verify-exec:"+YESTERDAY
K2 = "verify-exec:"+TODAY

def env(result,cursor=None):
    body = {"success": True, "result": result}
    if cursor is not None: body["result_info"]={"cursor":cursor}
    return json.dumps(body).encode()

class Collector(unittest.TestCase):
    def run_collector(self, keys=None, vals=None, config=True, namespace=True, expected="measured"):
        keys = keys if keys is not None else [env([{"name":K1}],"next"),env([{"name":K2}],"")]
        vals = vals if vals is not None else {K1:b"42",K2:b"7"}
        calls=[]; listing=iter(keys)
        def fake(req,timeout):
            parts=urlsplit(req.full_url); assert parts.netloc=="api.cloudflare.com"
            calls.append(parts.path)
            if parts.path.endswith("/namespaces"):
                return io.BytesIO(env([{"title":"WORKER_STATE_KV","id":NS}] if namespace else []))
            if parts.path.endswith("/keys"):
                q=parse_qs(parts.query);assert q.get("prefix")==["verify-exec:"] and q.get("limit")==["1000"]
                return io.BytesIO(next(listing))
            if "/values/" in parts.path:return io.BytesIO(vals[unquote(parts.path.rsplit("/",1)[-1])])
            raise AssertionError(parts.path)
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ,{"CLOUDFLARE_API_TOKEN":"synthetic" if config else "","CLOUDFLARE_ACCOUNT_ID":"synthetic","RETENTION_DAYS":"120","STALE_AFTER_HOURS":"48"},clear=True),patch("urllib.request.urlopen",side_effect=fake),contextlib.redirect_stdout(io.StringIO()):
            prior=os.getcwd();os.chdir(t)
            try:
                if expected=="HALT":
                    with self.assertRaises(SystemExit):exec(CODE,{})
                    self.assertFalse(Path("public/interop/verify-executions-latest.json").exists())
                    return calls,None
                exec(CODE,{})
                data=json.loads(Path("public/interop/verify-executions-latest.json").read_text())
                self.assertEqual(data["status"],expected)
                return calls,data
            finally:os.chdir(prior)
    def test_paginated_array_and_raw_values(self):
        calls,data=self.run_collector()
        self.assertEqual(data["days"],[{"date":YESTERDAY,"executions":42},{"date":TODAY,"executions":7}])
        self.assertEqual(sum(x["executions"] for x in data["days"]),49)
        self.assertEqual(sum(p.endswith("/keys") for p in calls),2)
    def test_real_empty_list(self):
        _,data=self.run_collector(keys=[env([],"")],expected="no buckets")
        self.assertEqual(data["days"],[])
    def test_missing_config_holds(self):self.run_collector(config=False,expected="HALT")
    def test_missing_namespace_holds(self):self.run_collector(namespace=False,expected="HALT")
    def test_bad_shape_holds(self):self.run_collector(keys=[json.dumps({"success":True,"result":{"keys":[]}}).encode()],expected="HALT")
    def test_cursor_loop_holds(self):self.run_collector(keys=[env([],"next"),env([],"next")],expected="HALT")
    def test_duplicate_key_holds(self):self.run_collector(keys=[env([{"name":K1},{"name":K1}],"")],expected="HALT")
    def test_bad_value_holds(self):
        for raw in (b'"42"',b'-1',b'1.5',b'9007199254740992',b'true',b''):
            with self.subTest(raw=raw):self.run_collector(keys=[env([{"name":K1}],"")],vals={K1:raw},expected="HALT")
    def test_noncanonical_date_holds(self):
        self.run_collector(keys=[env([{"name":"verify-exec:2026-02-30"}],"")],expected="HALT")
    def test_beacon_omits_referrer_and_credentials(self):
        src=(ROOT/"client/src/components/gspc/RecordVerifyForm.tsx").read_text()
        beacon=next(line for line in src.splitlines() if 'fetch("/api/verify-count"' in line)
        self.assertIn('referrerPolicy: "no-referrer"',beacon)
        self.assertIn('credentials: "omit"',beacon)
        self.assertNotIn("body:",beacon)
if __name__=="__main__":unittest.main()
