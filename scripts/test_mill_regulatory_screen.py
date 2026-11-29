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
