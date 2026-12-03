# SPDX-License-Identifier: Apache-2.0
"""Fail-closed verifier boundary for untrusted event records.

The canonical event.py reader remains byte-identical with its historical
SAFE-pack and World Rehearsal pins. These tests exercise the public
structure-only verifier's input boundary instead.
"""
import copy
import json
from pathlib import Path

import pytest
import event as E
import verify as V

HERE = Path(__file__).resolve().parent
GOOD = E.read_jsonl(str(HERE / "fixtures" / "events.jsonl"))[0]


def test_original_valid_record_stays_structure_valid_without_new_signature():
    record = copy.deepcopy(GOOD)
    state, errors, info = V.verify_structure(record)
    assert (state, errors) == ("STRUCTURE_VALID", [])
    assert info["event_id"] == record["event_id"]
    assert info["signed"] == bool(record.get("signature"))


@pytest.mark.parametrize("bad_state", [[], ["UNCHECKABLE"], {}, 3, None])
def test_untrusted_non_string_state_is_invalid_not_exception(bad_state):
    record = copy.deepcopy(GOOD)
    record["state"] = bad_state
    state, errors, _ = V.verify_structure(record)
    assert state == "INVALID"
    assert "event state must be a string" in errors


@pytest.mark.parametrize("bad_profile", [[], {"name": "csoai.route-evidence/0.1"}, 7])
def test_untrusted_non_string_profile_is_invalid_not_exception(bad_profile):
    record = copy.deepcopy(GOOD)
    record["profile"] = bad_profile
    state, errors, _ = V.verify_structure(record)
    assert state == "INVALID"
    assert "profile must be a string when present" in errors


@pytest.mark.parametrize("bad_observation", [
    {"nonfinite": float("nan")},
    {"nonfinite": float("inf")},
    {"non_json": object()},
])
def test_noncanonical_observed_values_are_invalid_not_exception(bad_observation):
    record = copy.deepcopy(GOOD)
    record["observed"] = bad_observation
    state, errors, _ = V.verify_structure(record)
    assert state == "INVALID"
    assert any("could not be validated" in e or "evidence-event-0.1.schema.json" in e for e in errors)


def test_untrusted_route_profile_with_invalid_observation_is_invalid():
    record = copy.deepcopy(GOOD)
    record["profile"] = "csoai.route-evidence/0.1"
    record["observed"] = ["not-a-route-object"]
    state, errors, _ = V.verify_structure(record)
    assert state == "INVALID"
    assert errors


def test_cli_structure_invalid_state_returns_refusal_not_traceback(tmp_path, capsys):
    record = copy.deepcopy(GOOD)
    record["state"] = {"forged": "CONSISTENT"}
    path = tmp_path / "malformed.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    assert V.structure_main(str(path)) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["result"] == "INVALID"
    assert result["records"][0]["result"] == "INVALID"

def test_signed_batch_refuses_non_object_event_after_valid_test_signature():
    """A synthetically signed batch must not crash on non-object event JSON."""
    import base64
    import hashlib
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    events = b"[]\\n"
    batch = {
        "events_file": {"sha256": hashlib.sha256(events).hexdigest()},
        "event_ids": ["synthetic-event"],
    }
    batch_raw = V.canon(batch)
    payload = {"artifact": {"sha256": hashlib.sha256(batch_raw).hexdigest()}}
    key = Ed25519PrivateKey.generate()  # ephemeral fixture key, never a Council issuer
    pub = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    kid = "did:example:verification-test#test"
    did = {"verificationMethod": [{
        "id": kid, "publicKeyJwk": {
            "crv": "Ed25519", "x": base64.urlsafe_b64encode(pub).decode().rstrip("="),
        },
    }]}
    signed = {
        "payload": payload,
        "signature": {
            "did": kid,
            "payload_sha256": hashlib.sha256(V.canon(payload)).hexdigest(),
            "sig_ed25519": key.sign(V.canon(payload)).hex(),
        },
    }
    state, reason = V.verify_bytes(batch_raw, V.canon(signed), events, did)
    assert state == "INVALID"
    assert "not a canonically serialisable record" in reason
