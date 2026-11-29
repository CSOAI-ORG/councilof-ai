import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gspc_financial_facts as finance


def test_eight_source_failure_records_keep_screen_and_risk_state():
    err = {"url":"https://example.org", "http":503, "page_state":"UNREACHABLE",
           "body":"", "sha256":None, "n_bytes":0, "error":"fixture transport"}
    with (patch.object(finance, "fetch_raw", return_value=err),
          patch.object(finance, "fetch_json", return_value=(None, err)),
          patch.object(finance, "xrpl_account_info", return_value=(None, "fixture"))):
        result = finance.run(write=False)
    assert len(result["runs"]) == 8
    for row in result["runs"].values():
        assert row["content_id"] == finance.run_content_id(row)
        assert row["regulatory_at_measurement"]["frozen_rows"] == 417
        assert row["regulatory_at_measurement"]["claim_state"] == "REVIEW_REQUIRED"
    assert result["snapshot"]["risk_verdict"] == "UNMEASURED"


def test_effect_binding_signer_covers_scope_and_original_artifact(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("eb_regulatory_signer", HERE / "effect-binding/eb_sign_run.py")
    eb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(eb)
    raw = tmp_path / "test.jsonl"
    raw.write_text('{"fixture":true}\n')
    art = tmp_path / "test.json"
    art.write_text(json.dumps({"n":1, "n_unit":"control", "as_of":"2026-01-01T12:00:00Z",
        "rerun_of":{"sha256":"a"*64}, "third_party":{"counts":{"tried":1,
        "outcomes":{k:0 for k in ("BINDS","PARTIAL","DOES_NOT_BIND","UNCHECKABLE","UNREACHABLE","NO_TOOLS","NO_READONLY_TOOL")}}},
        "controls":{"both_behaved":True,"grader_can_fail":{"changed_as_required":True}}}))
    key = Ed25519PrivateKey.generate()
    def test_signer(payload, token_file):
        preimage = eb.B.canonical(payload)
        return {"payload_sha256":hashlib.sha256(preimage).hexdigest(), "sig_ed25519":key.sign(preimage).hex()}
    dst = tmp_path / "test.signed.json"
    monkeypatch.setattr(sys,"argv",["eb_sign_run",str(art),str(raw),"unused-test-fixture",str(dst)])
    monkeypatch.setattr(eb.B,"sign_payload",test_signer)
    eb.main()
    output = json.loads(dst.read_bytes())
    body = eb.B.canonical(output["payload"])
    assert len(body) <= 3072
    key.public_key().verify(bytes.fromhex(output["signature"]["sig_ed25519"]), body)
    assert output["payload"]["regulatory_at_issuance"]["frozen_rows"] == 417
    assert output["payload"]["artifact"]["sha256"] == hashlib.sha256(art.read_bytes()).hexdigest()
    assert output["payload"]["as_of"] == "2026-01-01T12:00:00Z"
