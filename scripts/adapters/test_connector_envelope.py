"""Connector envelope validator: the passing shape, and the controls that must fail.

Run: python3 -m pytest scripts/adapters/test_connector_envelope.py -q
 or: python3 -m unittest discover -s scripts/adapters -p test_connector_envelope.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))

from adapters import connector_envelope as ce  # noqa: E402

SHA = "d" * 64


def measured(**over):
    source = {"connector": "unit-test", "url": "https://example.org/api"}
    subject = {"kind": "model", "id": "unit:model", "revision": None}
    env = {
        "schema": ce.SCHEMA,
        "source": source,
        "subject": subject,
        "measurement_kind": "model-comparison",
        "artifact": {"sha256": SHA, "bytes": 10, "path": "x/card.json"},
        "observed_at": "2026-09-14T00:00:00Z",
        "license": "UNCHECKABLE",
        "provenance": {"producer": "scripts/adapters/test_connector_envelope.py", "producer_revision": "UNCHECKABLE"},
        "lifecycle_state": "MEASURED",
        "measurement": {"value": 0.5, "n": 30},
        "error": None,
        "idempotency_key": ce.idempotency_key(source, subject, "model-comparison", SHA),
        "writes_board": False,
    }
    env.update(over)
    return env


def rekey(env):
    env["idempotency_key"] = ce.idempotency_key(
        env["source"], env["subject"], env["measurement_kind"], env["artifact"].get("sha256")
    )
    return env


class PassingShapes(unittest.TestCase):
    def test_measured_envelope_passes(self):
        self.assertEqual(ce.validate(measured()), [])

    def test_indexed_envelope_passes(self):
        self.assertEqual(ce.validate(measured(lifecycle_state="INDEXED", measurement=None)), [])

    def test_error_envelope_without_bytes_passes(self):
        env = measured(lifecycle_state="UNCHECKABLE", measurement=None,
                       error={"code": "SOURCE_DOWN", "detail": "503"})
        env["artifact"] = {"sha256": None, "bytes": None, "url": "https://example.org/api"}
        self.assertEqual(ce.validate(rekey(env)), [])

    def test_key_is_order_independent_and_ignores_provenance_and_time(self):
        a = measured()
        b = measured(observed_at="2027-01-01T00:00:00Z",
                     provenance={"producer": "other", "producer_revision": "UNCHECKABLE"})
        b["source"] = {"url": a["source"]["url"], "connector": a["source"]["connector"]}
        self.assertEqual(ce.validate(b), [])
        self.assertEqual(a["idempotency_key"], b["idempotency_key"])


class FailingControls(unittest.TestCase):
    """Each control must fail, and fail for its own reason: a validator that passes these is broken."""

    def assertFailsWith(self, env, fragment):
        errs = ce.validate(env)
        self.assertTrue(errs, "control unexpectedly passed")
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} not in {errs}")

    def test_measured_without_artifact_hash(self):
        env = measured()
        env["artifact"]["sha256"] = None
        self.assertFailsWith(rekey(env), "MEASURED requires an artifact hash")

    def test_missing_artifact_hash_field(self):
        env = measured()
        del env["artifact"]["sha256"]
        self.assertFailsWith(env, "artifact.sha256: required")

    def test_measured_with_error(self):
        self.assertFailsWith(measured(error={"code": "TIMEOUT", "detail": "x"}), "error envelope carries a measurement value")

    def test_error_envelope_with_measurement_in_error_state(self):
        env = measured(lifecycle_state="QUARANTINED", error={"code": "TIMEOUT", "detail": "x"})
        self.assertFailsWith(env, "error envelope carries a measurement value")

    def test_bad_idempotency_key(self):
        self.assertFailsWith(measured(idempotency_key="sha256:" + "0" * 64), "idempotency_key: does not match")

    def test_key_changes_when_artifact_changes(self):
        env = measured()
        env["artifact"]["sha256"] = "e" * 64
        self.assertFailsWith(env, "idempotency_key: does not match")

    def test_malformed_idempotency_key(self):
        self.assertFailsWith(measured(idempotency_key=SHA), "idempotency_key: must be sha256:")

    def test_unknown_lifecycle_state(self):
        self.assertFailsWith(measured(lifecycle_state="CERTIFIED"), "lifecycle_state: unknown")

    def test_unknown_measurement_kind(self):
        self.assertFailsWith(rekey(measured(measurement_kind="vibes")), "measurement_kind: unknown")

    def test_indexed_carrying_a_value(self):
        self.assertFailsWith(measured(lifecycle_state="INDEXED"), "INDEXED must not carry a measurement value")

    def test_measured_without_value(self):
        self.assertFailsWith(measured(measurement=None), "MEASURED requires a measurement value")

    def test_error_in_a_non_error_state(self):
        self.assertFailsWith(measured(lifecycle_state="INDEXED", measurement=None,
                                      error={"code": "X_Y", "detail": ""}), "cannot be INDEXED")

    def test_writes_board_true(self):
        self.assertFailsWith(measured(writes_board=True), "writes_board")

    def test_local_time_rejected(self):
        self.assertFailsWith(measured(observed_at="2026-09-14T00:00:00+01:00"), "observed_at")

    def test_unknown_field_rejected(self):
        self.assertFailsWith(measured(score=1), "unknown field 'score'")

    def test_not_an_object(self):
        self.assertEqual(ce.validate([]), ["envelope: not a JSON object"])


class SchemaAndValidatorAgree(unittest.TestCase):
    """The schema file and the reference validator must name the same vocabulary."""

    def setUp(self):
        self.schema = json.loads((ROOT / ce.SCHEMA_PATH).read_text())

    def test_required_fields(self):
        self.assertEqual(set(self.schema["required"]), set(ce.REQUIRED))

    def test_lifecycle_states(self):
        self.assertEqual(set(self.schema["properties"]["lifecycle_state"]["enum"]), ce.LIFECYCLE_STATES)

    def test_measurement_kinds_match_gspc_types(self):
        self.assertEqual(set(self.schema["properties"]["measurement_kind"]["enum"]), ce.MEASUREMENT_KINDS)
        types_ts = (ROOT / "functions/api/_gspc_types.ts").read_text()
        for kind in ce.MEASUREMENT_KINDS:
            self.assertIn(f'"{kind}"', types_ts)

    def test_schema_const(self):
        self.assertEqual(self.schema["properties"]["schema"]["const"], ce.SCHEMA)
        self.assertEqual(self.schema["$id"], "https://councilof.ai/schema/connector-envelope-v0.json")


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(HERE / "connector_envelope.py"), *args],
                              capture_output=True, text=True)

    def test_cli_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            good = Path(d) / "good.json"
            bad = Path(d) / "bad.jsonl"
            empty = Path(d) / "empty.jsonl"
            good.write_text(json.dumps(measured()))
            bad.write_text(json.dumps(measured()) + "\n" + json.dumps(measured(lifecycle_state="NOPE")) + "\n")
            empty.write_text("")
            self.assertEqual(self.run_cli(str(good)).returncode, 0)
            self.assertEqual(self.run_cli(str(bad)).returncode, 1)
            self.assertEqual(self.run_cli(str(empty)).returncode, 2)
            self.assertEqual(self.run_cli().returncode, 2)




class FiniteMeasurementControls(unittest.TestCase):
    """Non-finite Python floats are not JSON numeric measurement values."""

    def test_nonfinite_numeric_values_fail_in_each_measured_state(self):
        for state in ("MEASURED", "SIGNED", "ROOTED"):
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(state=state, value=repr(value)):
                    errors = ce.validate(measured(
                        lifecycle_state=state, measurement={"value": value, "n": 30}
                    ))
                    self.assertTrue(any("measurement.value" in e for e in errors), errors)

    def test_finite_numeric_extremes_and_existing_scalar_types_stay_valid(self):
        for value in (0, -1, 0.5, 1e308, -1e308, True, False, "NaN", "Infinity"):
            with self.subTest(value=value):
                self.assertEqual(ce.validate(measured(measurement={"value": value, "n": 30})), [])

    def test_nonfinite_cli_inputs_are_invalid_and_never_counted_as_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            for index, value in enumerate((float("nan"), float("inf"), float("-inf"))):
                for suffix in (".json", ".jsonl"):
                    with self.subTest(value=repr(value), suffix=suffix):
                        path = Path(tmp) / (str(index) + suffix)
                        path.write_text(json.dumps(measured(
                            measurement={"value": value, "n": 30}
                        )) + "\n", encoding="utf-8")
                        result = subprocess.run(
                            [sys.executable, str(HERE / "connector_envelope.py"), str(path)],
                            capture_output=True, text=True, check=False,
                        )
                        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                        self.assertIn("measurement.value", result.stdout)
                        self.assertIn("0/1 envelopes valid", result.stdout)
                        self.assertNotIn("Traceback", result.stderr)

    def test_invalid_member_of_a_batch_cannot_produce_a_success_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mixed.jsonl"
            path.write_text(
                json.dumps(measured()) + "\n" +
                json.dumps(measured(measurement={"value": float("nan"), "n": 30})) + "\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(HERE / "connector_envelope.py"), str(path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("1/2 envelopes valid", result.stdout)




class EconomicComponentControls(unittest.TestCase):
    def setUp(self):
        from adapters import economic_components as e
        self.e = e
        self.anthropic = {"jsonrpc":"2.0","id":3,"result":{"structuredContent":{"result":{"period":"2026-05-01","regions":[
            {"region_code":c,"anthropic_usage_index":1.5,"augmentation_pct":51,"automation_pct":49}
            for c in e.COUNTRIES]}}}}
        self.wb = [{"pages":1,"total":36}, [
            {"countryiso3code":c,"date":year,"indicator":{"id":"IT.NET.USER.ZS"},"value":95}
            for c in e.COUNTRIES for year in e.YEARS]]

    def test_anthropic_separate_components(self):
        rows = self.e.parse_anthropic(json.dumps(self.anthropic).encode())
        self.assertEqual(len(rows),18)
        self.assertEqual({r["period"] for r in rows},{"2026-05-01"})

    def test_anthropic_missing_is_not_zero(self):
        del self.anthropic["result"]["structuredContent"]["result"]["regions"][0]["automation_pct"]
        rows = self.e.parse_anthropic(json.dumps(self.anthropic).encode())
        self.assertIsNone(rows[2]["value"])

    def test_anthropic_duplicate_country_refused(self):
        rows = self.anthropic["result"]["structuredContent"]["result"]["regions"]
        rows.append(rows[0])
        with self.assertRaises(ValueError):
            self.e.parse_anthropic(json.dumps(self.anthropic).encode())

    def test_worldbank_identity_and_null(self):
        self.wb[1][0]["value"] = None
        rows = self.e.parse_worldbank(json.dumps(self.wb).encode(),"IT.NET.USER.ZS")
        self.assertEqual(len(rows),36)
        self.assertIsNone(rows[0]["value"])
        self.wb[1][0]["indicator"]["id"] = "SL.UEM.TOTL.ZS"
        with self.assertRaises(ValueError):
            self.e.parse_worldbank(json.dumps(self.wb).encode(),"IT.NET.USER.ZS")

    def test_worldbank_duplicate_or_incomplete_refused(self):
        self.wb[0]["pages"] = 2
        with self.assertRaises(ValueError):
            self.e.parse_worldbank(json.dumps(self.wb).encode(),"IT.NET.USER.ZS")
        self.wb[0]["pages"] = 1
        self.wb[1][1] = self.wb[1][0]
        with self.assertRaises(ValueError):
            self.e.parse_worldbank(json.dumps(self.wb).encode(),"IT.NET.USER.ZS")

    def test_bad_numbers_and_duplicate_json_refused(self):
        for value in (True,-1,101,float("inf")):
            self.wb[1][0]["value"] = value
            with self.assertRaises(ValueError):
                self.e.parse_worldbank(json.dumps(self.wb).encode(),"IT.NET.USER.ZS")
        with self.assertRaises(ValueError):
            self.e.decode(b'{"value":1,"value":2}')

    def test_envelope_capture_binding_and_replay(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            sources = []
            def add(kind,key,doc,url):
                name = "anthropic.json" if kind=="anthropic" else key+".json"
                raw = json.dumps(doc).encode()
                (folder/name).write_bytes(raw)
                sources.append({"kind":kind,"indicator":key,"file":name,"url":url,
                    "sha256":hashlib.sha256(raw).hexdigest(),"observed_at":"2026-11-27T00:00:00Z",
                    **({"request":self.e.ANTHROPIC_REQUEST} if kind=="anthropic" else {})})
            add("anthropic","anthropic",self.anthropic,self.e.ANTHROPIC_URL)
            for key in self.e.INDICATORS:
                doc = json.loads(json.dumps(self.wb))
                for row in doc[1]:
                    row["indicator"]["id"] = key
                add("worldbank",key,doc,self.e.WB_ROOT+key+"?format=json&date=2020:2025&per_page=100")
            (folder/"manifest.json").write_text(json.dumps({"sources":sources}))
            result = self.e.qualify(folder)
            self.assertEqual(result,self.e.qualify(folder))
            self.assertEqual(len(result["envelopes"]),3)
            self.assertEqual(len(result["component_candidates"]),90)
            self.assertFalse(result["writes_board"])
            for env in result["envelopes"]:
                self.assertEqual(ce.validate(env),[])
                self.assertEqual(env["lifecycle_state"],"PROBED")
                self.assertIsNone(env["measurement"])
            (folder/"anthropic.json").write_bytes(b'{}')
            with self.assertRaises(ValueError):
                self.e.qualify(folder)


    def test_incomplete_worldbank_grid_even_with_matching_total(self):
        self.wb[1].pop()
        self.wb[0]["total"] -= 1
        with self.assertRaisesRegex(ValueError, "incomplete country-period grid"):
            self.e.parse_worldbank(json.dumps(self.wb).encode(), "IT.NET.USER.ZS")

    def test_mcp_response_id_must_match(self):
        self.anthropic["id"] = 4
        with self.assertRaises(ValueError):
            self.e.parse_anthropic(json.dumps(self.anthropic).encode())

    def test_capture_pipeline_and_failure(self):
        calls = []
        def fetch(url, request):
            calls.append((url, request))
            if request is not None:
                return json.dumps(self.anthropic).encode()
            doc = json.loads(json.dumps(self.wb))
            indicator = url.split("/indicator/")[1].split("?")[0]
            for row in doc[1]:
                row["indicator"]["id"] = indicator
            return json.dumps(doc).encode()
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "ok"
            self.e.capture(target, fetch=fetch, clock=lambda:"2026-11-27T00:00:00Z")
            self.assertEqual(len(calls),3)
            self.assertEqual(len(self.e.qualify(target)["component_candidates"]),90)
            with self.assertRaises(FileExistsError):
                self.e.capture(target, fetch=fetch)
            manifest = json.loads((target/"manifest.json").read_bytes())
            manifest["sources"][0]["request"]["params"]["arguments"]["region_codes"] = ["GBR","USA"]
            (target/"manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,"MCP request scope mismatch"):
                self.e.qualify(target)
            failed = Path(temp) / "failed"
            with self.assertRaises(ValueError):
                self.e.capture(failed, fetch=lambda *_:b"{}")
            self.assertFalse((failed/"manifest.json").exists())
            self.assertTrue((failed/"capture-failed.json").exists())

    def test_arbitrary_source_request_refused(self):
        with self.assertRaisesRegex(ValueError, "not allowlisted"):
            self.e.fetch_capture("https://example.test/")


    def test_existing_daily_workflow_does_not_publish_raw_capture(self):
        workflow = (ROOT/".github/workflows/reg-watch.yml").read_text()
        start = workflow.index("      - name: Economic source qualification")
        end = workflow.index("      - name: Retain economic qualification metadata receipt only", start)
        step = workflow[start:end]
        for value in ("--capture", "timeout-minutes: 3", "continue-on-error: true", "UNCHECKABLE", "UNMEASURED", "mktemp -d"):
            self.assertIn(value, step)
        for forbidden in ("git add", "upload-artifact", "gh pr", "signing_key", "curl --retry"):
            self.assertNotIn(forbidden,step)
        self.assertEqual(workflow.count("      - name: Economic source qualification"),1)
        artifact=workflow[end:workflow.index("      - name: Watchdog source status selftest",end)]
        self.assertIn("retention-days: 30",artifact)
        self.assertIn("receipt_ready == 'true'",artifact)
        self.assertIn("path: ${{ runner.temp }}/economic-receipt-${{ github.run_id }}-${{ github.run_attempt }}.json",artifact)
        self.assertNotIn("capture_root",artifact)
        self.assertNotIn("**",artifact)
        self.assertIn("adapters.economic_receipt",step)
        self.assertEqual(step.count("adapters.economic_components"),1)
        self.assertEqual(step.count("adapters.economic_context"),1)


class EconomicContextControls(unittest.TestCase):
    def setUp(self):
        from adapters import economic_context as e
        self.e=e

    def test_fred_terms_hold_precedes_any_subprocess(self):
        from unittest.mock import patch
        with patch("adapters.economic_context.subprocess.run") as run:
            with self.assertRaises(self.e.SourceTermsReviewRequired) as raised:
                self.e.fetch("fred-unemployment")
        self.assertEqual(str(raised.exception),"SOURCE_TERMS_REVIEW_REQUIRED")
        run.assert_not_called()

    def test_other_context_fetches_identify_bot_without_changing_budgets(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        expected_agent = "CSOAI-economic-qualification/0.1 (+https://councilof.ai/auth.md; contact@csoai.org)"
        for source in ("oecd-ai","ons-unemployment","imf-growth"):
            with self.subTest(source=source):
                with patch("adapters.economic_context.subprocess.run",
                           return_value=SimpleNamespace(returncode=0,stdout=b"fixture")) as run:
                    self.assertEqual(self.e.fetch(source),b"fixture")
                run.assert_called_once()
                cmd=run.call_args.args[0]
                self.assertEqual(cmd,["curl","--disable","-fsSL","--max-redirs","3","--max-time","15",
                    "--max-filesize","1000000","--proto","=https","--proto-redir","=https",
                    "-H","Accept: application/json","-H","User-Agent: "+expected_agent,
                    self.e.SOURCES[source]])
                self.assertEqual(run.call_args.kwargs,{"capture_output":True,"timeout":20})

    def test_oecd_unsorted_dimensions_and_break(self):
        dims=[{"id":k,"values":[{"id":v}]} for k,v in [
          ("REF_AREA","OECD"),("FREQ","A"),("MEASURE","G14_B"),
          ("UNIT_MEASURE","PT_ENT"),("ACTIVITY","_T"),("SIZE_CLASS","S_GE10")]]
        dims.append({"id":"TIME_PERIOD","values":[{"id":"2025"},{"id":"2023"}]})
        attrs=[{"id":"OBS_STATUS","values":[{"id":"B"},{"id":"A"}]},
               {"id":"UNIT_MULT","values":[{"id":"0"}]}]
        doc={"structure":{"dimensions":{"observation":dims},"attributes":{"observation":attrs}},
             "dataSets":[{"observations":{"0:0:0:0:0:0:0":[20.3,0,0],"0:0:0:0:0:0:1":[8.7,1,0]}}]}
        rows=self.e.oecd(json.dumps(doc).encode())
        self.assertEqual(rows[-1]["value"],20.3)
        self.assertTrue(rows[-1]["series_break"])
        self.assertIsNone(rows[0]["value"])
        dims[2]["values"][0]["id"]="B1_B"
        with self.assertRaises(ValueError):self.e.oecd(json.dumps(doc).encode())

    def test_ons_definition_and_period(self):
        doc={"description":{"cdid":"MGSX","datasetId":"LMS","unit":"%","title":"Unemployment rate, seasonally adjusted","releaseDate":"2026-11-17"},
             "years":[{"year":"2025","date":"2025","value":"4.9"}]}
        rows=self.e.ons(json.dumps(doc).encode())
        self.assertEqual(rows[-1]["value"],4.9)
        self.assertIsNone(rows[0]["value"])
        doc["description"]["cdid"]="MGSY"
        with self.assertRaises(ValueError):self.e.ons(json.dumps(doc).encode())

    def test_imf_sentinel_and_no_forecast_inference(self):
        doc={"values":{"NGDP_RPCH":{c:{"2023":-1.2,"2025":1.2,"2026":3} for c in self.e.COUNTRIES},"":None}}
        rows=self.e.imf(json.dumps(doc).encode())
        self.assertEqual(len(rows),18)
        self.assertEqual(rows[0]["value"],-1.2)
        self.assertIsNone(rows[1]["value"])
        self.assertEqual(rows[-1]["estimate_status"],"NOT_DISTINGUISHED_BY_RESPONSE")
        doc["values"]["OTHER"]={}
        with self.assertRaises(ValueError):self.e.imf(json.dumps(doc).encode())

    def test_fred_missing_month_value_and_wrong_series(self):
        raw=("observation_date,UNRATE\n"+"".join(f"2025-{m:02}-01,{'' if m==10 else '4.2'}\n" for m in range(1,13))).encode()
        rows=self.e.fred(raw)
        self.assertEqual(len(rows),12)
        self.assertIsNone(rows[9]["value"])
        with self.assertRaises(ValueError):self.e.fred(raw.replace(b"UNRATE",b"OTHER"))
        with self.assertRaises(ValueError):self.e.fred(raw.rsplit(b"\n",2)[0])

    def test_partial_failure_keeps_other_sources_and_no_board_write(self):
        raw=("observation_date,UNRATE\n"+"".join(f"2025-{m:02}-01,4.2\n" for m in range(1,13))).encode()
        def getter(source):
            if source=="fred-unemployment":return raw
            raise ValueError("test failed")
        with tempfile.TemporaryDirectory() as tmp:
            result=self.e.capture(Path(tmp)/"run",getter= getter,clock=lambda:"2026-11-27T00:00:00Z")
            self.assertEqual([x["state"] for x in result["sources"]],["UNCHECKABLE"]*3+["PROBED"])
            self.assertFalse(result["writes_board"])
            env=result["sources"][-1]["envelope"]
            self.assertEqual(ce.validate(env),[])
            self.assertIsNone(env["measurement"])


class EconomicReceiptControls(unittest.TestCase):
    def test_core_batch_diagnostic_first_failure_is_not_three_provider_failures(self):
        from adapters import economic_components as ec, economic_receipt as er
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)/"core"
            calls=[]
            def fail(url,request):
                calls.append(url)
                raise RuntimeError("private-provider-detail")
            with self.assertRaises(RuntimeError):
                ec.capture(folder,fetch=fail)
            d=er.build(folder,None)
            self.assertEqual(len(calls),1)
            self.assertEqual(d["probed_sources"],0)
            self.assertEqual(d["uncheckable_sources"],7)
            self.assertEqual(d["review_candidates"],[])
            self.assertEqual(d["core_batch_diagnostic"],{
                "state":"COLLECTOR_REPORTED_INCOMPLETE",
                "completed_sources":0,"stage":"FETCH",
                "failed_source_id":"anthropic",
                "not_reached_source_ids":list(ec.INDICATORS)})
            self.assertNotIn("private-provider-detail",json.dumps(d))
            self.assertFalse(d["writes_board"])

    def test_core_batch_diagnostic_second_source_invalid_preserves_atomic_hold(self):
        from adapters import economic_components as ec, economic_receipt as er
        fixture={"jsonrpc":"2.0","id":3,"result":{"structuredContent":{"result":{"period":"2026-05-01","regions":[
            {"region_code":c,"anthropic_usage_index":1.5,"augmentation_pct":51,"automation_pct":49}
            for c in ec.COUNTRIES]}}}}
        calls=[]
        def get(url,request):
            calls.append(url)
            return json.dumps(fixture).encode() if request else b"{}"
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)/"core"
            with self.assertRaises(ValueError):
                ec.capture(folder,fetch=get)
            d=er.build(folder,None)
            self.assertEqual(len(calls),2)
            self.assertFalse((folder/"manifest.json").exists())
            self.assertEqual(d["core_batch_diagnostic"],{
                "state":"COLLECTOR_REPORTED_INCOMPLETE",
                "completed_sources":1,"stage":"VALIDATE",
                "failed_source_id":"IT.NET.USER.ZS",
                "not_reached_source_ids":["SL.UEM.TOTL.ZS"]})
            self.assertTrue(all(x["candidate_count"] is None for x in d["sources"][:3]))
            self.assertEqual(d["review_candidates"],[])

    def test_core_batch_diagnostic_untrusted_or_legacy_marker(self):
        from adapters import economic_receipt as er
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            marker=folder/"capture-failed.json"
            for value in [
                {"state":"UNCHECKABLE","completed_sources":1},
                {"state":"UNCHECKABLE","completed_sources":True,"stage":"FETCH"},
                {"state":"UNCHECKABLE","completed_sources":3,"stage":"FETCH"},
                {"state":"UNCHECKABLE","completed_sources":0,"stage":"MANIFEST"},
                {"state":"UNCHECKABLE","completed_sources":0,"stage":"private-provider-detail"},
                {"state":"UNCHECKABLE","completed_sources":0,"stage":"FETCH","detail":"private-provider-detail"},
            ]:
                with self.subTest(value=value):
                    marker.write_text(json.dumps(value))
                    d=er.build(folder,None)
                    self.assertEqual(d["core_batch_diagnostic"],{"state":"NOT_ESTABLISHED"})
                    self.assertNotIn("private-provider-detail",json.dumps(d))
                    self.assertEqual(d["review_candidates"],[])
            marker.write_text('{"state":"UNCHECKABLE","completed_sources":0,"stage":"FETCH"}')
            (folder/"manifest.json").write_text("{}")
            self.assertEqual(er.build(folder,None)["core_batch_diagnostic"],{"state":"REPLAY_UNCHECKABLE"})

    def test_core_batch_diagnostic_manifest_failure_has_no_failed_provider(self):
        from adapters import economic_components as ec, economic_receipt as er
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            (folder/"capture-failed.json").write_text(json.dumps({
                "state":"UNCHECKABLE","completed_sources":len(er.CORE_IDS),"stage":"MANIFEST"}))
            self.assertEqual(er.build(folder,None)["core_batch_diagnostic"],{
                "state":"COLLECTOR_REPORTED_INCOMPLETE",
                "completed_sources":3,"stage":"MANIFEST",
                "failed_source_id":None,"not_reached_source_ids":[]})
            self.assertEqual(er.build(folder,None)["review_candidates"],[])

    def test_missing_batches_are_unknown_not_zero(self):
        from adapters import economic_receipt as er
        d=er.build(None,None)
        self.assertEqual(d["probed_sources"],0)
        self.assertEqual(d["uncheckable_sources"],7)
        self.assertTrue(all(x["candidate_count"] is None for x in d["sources"]))
        self.assertFalse(d["writes_board"])

    def test_metadata_replay_and_tamper_isolation(self):
        from adapters import economic_receipt as er, economic_context as ctx
        raw=("observation_date,UNRATE\n"+"".join(f"2025-{m:02}-01,4.2\n" for m in range(1,13))).encode()
        def getter(source):
            if source=="fred-unemployment":return raw
            raise ValueError("test source unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"run"
            ctx.capture(folder,getter=getter,clock=lambda:"2026-11-27T00:00:00Z")
            d=er.build(None,folder)
            self.assertEqual(d["probed_sources"],1)
            self.assertEqual(d["uncheckable_sources"],6)
            row=d["sources"][-1]
            self.assertEqual(row["candidate_count"],12)
            self.assertEqual(row["null_count"],0)
            self.assertEqual(row["source_sha256"],ce.sha256_hex(raw))
            self.assertNotIn("4.2",json.dumps(d))
            self.assertNotIn("component_candidates",json.dumps(d))
            (folder/"fred-unemployment.raw").write_bytes(raw.replace(b"4.2",b"4.3"))
            self.assertEqual(er.build(None,folder)["probed_sources"],0)


    def test_held_fred_metadata_keeps_six_other_sources_and_nulls(self):
        from adapters import economic_components as ec, economic_context as ctx, economic_receipt as er
        from types import SimpleNamespace
        from unittest.mock import patch
        at="2026-11-29T00:00:00Z"
        def core_getter(url, request):
            if request is not None:
                doc={"jsonrpc":"2.0","id":3,"result":{"structuredContent":{"result":{
                    "period":"2026-05-01","regions":[{"region_code":c,"anthropic_usage_index":1.5,
                        "augmentation_pct":51,"automation_pct":49} for c in ec.COUNTRIES]}}}}
            else:
                indicator=url.split("/indicator/")[1].split("?")[0]
                doc=[{"pages":1,"total":36},[{"countryiso3code":c,"date":year,
                    "indicator":{"id":indicator},"value":None if (c,year)==("CAN","2020") else 95}
                    for c in ec.COUNTRIES for year in ec.YEARS]]
            return json.dumps(doc).encode()
        dims=[{"id":k,"values":[{"id":v}]} for k,v in [
            ("REF_AREA","OECD"),("FREQ","A"),("MEASURE","G14_B"),("UNIT_MEASURE","PT_ENT"),
            ("ACTIVITY","_T"),("SIZE_CLASS","S_GE10"),("TIME_PERIOD","2025")]]
        docs={
            "oecd-ai":{"structure":{"dimensions":{"observation":dims},"attributes":{"observation":[
                {"id":"OBS_STATUS","values":[{"id":"A"}]},{"id":"UNIT_MULT","values":[{"id":"0"}]}]}},
                "dataSets":[{"observations":{"0:0:0:0:0:0:0":[20.3,0,0]}}]},
            "ons-unemployment":{"description":{"cdid":"MGSX","datasetId":"LMS","unit":"%",
                "title":"Unemployment rate, seasonally adjusted","releaseDate":"2026-11-17"},
                "years":[{"year":"2025","date":"2025","value":"4.9"}]},
            "imf-growth":{"values":{"NGDP_RPCH":{c:{"2023":-1.2,"2025":1.2} for c in ec.COUNTRIES},"":None}},
        }
        urls={url:source for source,url in ctx.SOURCES.items()}
        def fake_curl(cmd, **kwargs):
            source=urls[cmd[-1]]
            self.assertNotEqual(source,"fred-unemployment")
            return SimpleNamespace(returncode=0,stdout=json.dumps(docs[source]).encode())
        with tempfile.TemporaryDirectory() as temp:
            core=Path(temp)/"core";context=Path(temp)/"context"
            ec.capture(core,fetch=core_getter,clock=lambda:at)
            with patch("adapters.economic_context.subprocess.run",side_effect=fake_curl) as run:
                captured=ctx.capture(context,clock=lambda:at)
            self.assertEqual(run.call_count,3)
            self.assertEqual(captured["sources"][-1],{"source":"fred-unemployment","state":"UNCHECKABLE",
                "component_candidates":[],"reason":"SOURCE_TERMS_REVIEW_REQUIRED"})
            self.assertFalse((context/"fred-unemployment.raw").exists())
            receipt=er.build(core,context)
            self.assertEqual(receipt["expected_sources"],7)
            self.assertEqual(receipt["probed_sources"],6)
            self.assertEqual(receipt["uncheckable_sources"],1)
            held=receipt["sources"][-1]
            self.assertEqual(held["reason"],"SOURCE_TERMS_REVIEW_REQUIRED")
            for key in ("source_sha256","observed_at","candidate_count","null_count"):
                self.assertIsNone(held[key])
            self.assertEqual(held["periods"],[])
            self.assertEqual(sum(x["candidate_count"] for x in receipt["sources"][:-1]),117)
            self.assertEqual(sum(x["null_count"] for x in receipt["sources"][:-1]),15)
            self.assertEqual(receipt["candidate_state"],"UNMEASURED")
            self.assertEqual(receipt["review_candidates_count"],7)
            self.assertTrue(all(x["source_id"]!="fred-unemployment" for x in receipt["review_candidates"]))
            for candidate in receipt["review_candidates"]:
                self.assertEqual(candidate["measurement_state"],"UNMEASURED")
                self.assertEqual(candidate["rights_review"],"REQUIRED")
                for key in ("confirmed_change","execute_authorized","publication_authorized","signed","writes_board"):
                    self.assertFalse(candidate[key])
            for key in ("writes_board","signed","review_queue_submitted"):
                self.assertFalse(receipt[key])
            encoded=json.dumps(receipt)
            for text in ('"value"',"component_candidates","4.9","20.3"):
                self.assertNotIn(text,encoded)

    def test_hold_reason_is_whitelisted_and_does_not_copy_arbitrary_text(self):
        from adapters import economic_context as ctx, economic_receipt as er
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            sources=[{"source":source,"state":"UNCHECKABLE","component_candidates":[],
                "reason":"private-provider-text" if source=="fred-unemployment"
                         else "SOURCE_TERMS_REVIEW_REQUIRED"} for source in ctx.SOURCES]
            (folder/"qualification.json").write_text(json.dumps({"sources":sources}))
            receipt=er.build(None,folder)
            self.assertTrue(all("reason" not in x for x in receipt["sources"]))
            self.assertNotIn("private-provider-text",json.dumps(receipt))
            self.assertEqual(receipt["review_candidates"],[])


class EconomicReviewRoutingControls(unittest.TestCase):
    def test_review_identity_is_stable_under_transport_metadata(self):
        from adapters import economic_receipt as er, economic_context as ctx
        raw=("observation_date,UNRATE\n"+"".join(f"2025-{m:02}-01,4.2\n" for m in range(1,13))).encode()
        a=ctx.qualify("fred-unemployment",raw,"2026-11-27T00:00:00Z")
        b=ctx.qualify("fred-unemployment",raw.replace(b"\n",b"\r\n"),"2026-11-28T00:00:00Z")
        c=ctx.qualify("fred-unemployment",raw.replace(b"4.2",b"4.3"),"2026-11-28T00:00:00Z")
        def route(x):return er.review_candidates(x["source"],x["envelope"],x["component_candidates"])[0]
        x,y,z=map(route,(a,b,c))
        self.assertNotEqual(x["source_sha256"],y["source_sha256"])
        self.assertEqual(x["candidate_id"],y["candidate_id"])
        self.assertNotEqual(x["candidate_id"],z["candidate_id"])
        self.assertEqual(x["axis"],"labour-components")
        self.assertIsNone(x["reviewer"])
        for k in ("confirmed_change","execute_authorized","publication_authorized","signed","writes_board"):
            self.assertFalse(x[k])
        self.assertNotIn("value",x)

    def test_unavailable_sources_never_prepare_review_candidates(self):
        from adapters import economic_receipt as er
        d=er.build(None,None)
        self.assertEqual(d["review_candidates"],[])
        self.assertFalse(d["review_queue_submitted"])


if __name__ == "__main__":
    unittest.main()
