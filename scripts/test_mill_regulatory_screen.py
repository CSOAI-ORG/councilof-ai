"""Actual mill staging, board signing and retry with an ephemeral local key."""
import base64
from hashlib import sha256
import json
import sys
from pathlib import Path
from unittest import mock

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sign_mill_cards as signer
from mill_hub_queue import stage_unsigned
import measurement_scope


def test_real_sign_retry_and_reject_changed_measurement_binding(tmp_path, monkeypatch):
    src, dst = tmp_path / "source", tmp_path / "signed"
    src.mkdir()
    dst.mkdir()
    key = Ed25519PrivateKey.generate()
    monkeypatch.setenv("MILL_TEST_REGULATORY_KEY", base64.b64encode(key.private_bytes(
        serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption())).decode())
    monkeypatch.setattr(signer, "DST", dst)
    monkeypatch.setattr(signer, "LEDGER", dst / "SUPERSEDED.jsonl")
    argv = ["--source-dir", str(src), "--key-env", "MILL_TEST_REGULATORY_KEY",
            "--did", "did:example:local-test#test-key"]
    wrapped = stage_unsigned("unit/example", "governance", 24, 30, "")
    input_file = src / "unsigned-test.json"
    input_file.write_text(json.dumps(wrapped))
    assert signer.main(argv) == 0
    [signed] = list(dst.glob("signed-*.json"))
    before = signed.read_bytes()
    card = json.loads(before)
    raw = signer.canonical_bytes(card["body"])
    key.public_key().verify(bytes.fromhex(card["signature"]), raw)
    assert card["id"] == sha256(raw).hexdigest()
    assert len(raw) <= 3072
    for phase in ["regulatory_at_measurement", "regulatory_at_issuance"]:
        receipt = card["body"][phase]
        assert receipt["frozen_rows"] == 417
        assert receipt["report_sha256"] == sha256(measurement_scope.REPORT.read_bytes()).hexdigest()
        assert receipt["claim_state"] == "REVIEW_REQUIRED"

    with (mock.patch.object(signer, "sign_locally", side_effect=AssertionError("repeat signed")),
          mock.patch.object(signer.card_regulatory_screen, "at_check", side_effect=AssertionError("repeat screened"))):
        assert signer.main(argv) == 0
    assert signed.read_bytes() == before

    wrapped["body"]["regulatory_at_measurement"]["worldwide_coverage"] = "COMPLETE"
    input_file.write_text(json.dumps(wrapped))
    assert signer.main(argv) == 1
    assert list(dst.glob("signed-*.json")) == [signed]

    del wrapped["body"]["regulatory_at_measurement"]
    input_file.write_text(json.dumps(wrapped))
    monkeypatch.setattr(measurement_scope, "REPORT", tmp_path / "absent.json")
    assert signer.main(argv) == 1
    assert list(dst.glob("signed-*.json")) == [signed]


def test_old_receipt_can_replay_on_exact_archived_snapshot(tmp_path, monkeypatch):
    screen = signer.card_regulatory_screen
    archive = tmp_path / "previous-release.json"
    archive.write_bytes(measurement_scope.REPORT.read_bytes())
    receipt = screen.at_check()
    monkeypatch.setattr(measurement_scope, "REPORT", tmp_path / "no-current.json")
    screen.verify_staged(receipt, archive)
    archive.write_bytes(b'{}')
    try:
        screen.verify_staged(receipt, archive)
    except ValueError:
        pass
    else:
        raise AssertionError("wrong archived bytes accepted")


def test_new_mill_source_archive_lands_and_verifies_after_release_changes(tmp_path, monkeypatch):
    import batch_source_refresh
    import card_regulatory_screen as screen
    import land_mill_cards as landing
    from datetime import datetime, timezone
    staged, signed = tmp_path / "staged", tmp_path / "signed"
    inbox, evidence = tmp_path / "inbox", tmp_path / "evidence"
    staged.mkdir()
    snapshot = measurement_scope.read_report()
    when = datetime.now(timezone.utc).isoformat()
    def acquire():
        return snapshot, {"requested_at": when, "completed_at": when, "mode": "OFFICIAL_ACQUISITION_UNAVAILABLE"}
    monkeypatch.setattr(batch_source_refresh, "for_new_batch", acquire)
    portable = screen.new_observation()
    assert portable["snapshot"] == snapshot and portable["source_acquisition"]["mode"] == "OFFICIAL_ACQUISITION_UNAVAILABLE"
    compact = screen.new_observation(staged)
    archive = staged / screen.archive_name(compact["report_sha256"])
    raw = archive.read_bytes()
    assert sha256(raw).hexdigest() == compact["report_sha256"]
    wrap = stage_unsigned("unit/source-replay", "governance", 2, 5, "n<30 unquotable", regulatory_receipt=compact)
    (staged / "unsigned-scope.json").write_text(json.dumps(wrap))
    monkeypatch.setattr(measurement_scope, "REPORT", tmp_path / "unavailable-release.json")
    result = landing.land(staged, inbox, signed, "48123", evidence)
    assert len(result["landed"]) == 1, result
    screen.verify_staged(compact, evidence / archive.name)
    archive.write_bytes(b'{}')
    assert len(landing.land(staged, tmp_path / "tampered", signed, "48123", evidence)["landed"]) == 0
    assert (evidence / archive.name).read_bytes() == raw
