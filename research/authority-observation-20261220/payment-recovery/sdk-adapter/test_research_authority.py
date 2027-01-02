import base64
import copy
import hashlib
import json
from pathlib import Path

from meok_sdk.research_authority import verify_research_receipt


def test_recorded_two_device_receipt():
    proof = json.loads((Path(__file__).parent / "fixtures" / "split-authority-result.json").read_text())
    raw = base64.b64decode(proof["challenge"]["body"])
    body = json.loads(raw)
    kw = dict(
        operator_pem=proof["challenge"]["operatorPub"].encode(),
        reviewer_pem=proof["reviewerPub"].encode(),
        expected_challenge_sha256=hashlib.sha256(raw).hexdigest(),
        verification_time_ms=body["expires"]-1,
    )
    assert verify_research_receipt(proof, **kw)
    assert not verify_research_receipt(proof, **dict(kw, verification_time_ms=body["expires"]))
    assert not verify_research_receipt(proof, **dict(kw, reviewer_pem=kw["operator_pem"]))
    assert not verify_research_receipt(proof, **dict(kw, expected_challenge_sha256="0"*64))
    for field, value in [("reviewerSig",proof["challenge"]["operatorSig"]),("capsuleDigest","0"*64),("body","e30=")]:
        bad = copy.deepcopy(proof)
        bad["review"][field] = value
        assert not verify_research_receipt(bad, **kw)
    bad = copy.deepcopy(proof)
    bad["reportDigest"] = "0"*64
    assert not verify_research_receipt(bad, **kw)
    assert not verify_research_receipt({}, **kw)
