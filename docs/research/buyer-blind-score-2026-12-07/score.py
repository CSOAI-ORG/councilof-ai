"""Compare buyer-held pilot expectations and operator results offline (Python 3.9+)."""

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sys

METHOD = "council-buyer-score-v1"
DECISIONS = ("ALLOW", "HOLD", "REVIEW")
ROLES = ("expectations", "observations")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def read_data(path, role):
    data = Path(path).read_bytes()
    doc = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(doc, dict) or set(doc) != {"role", "study_id", "cases"}:
        raise ValueError("use exactly role, study_id and cases")
    if role not in ROLES or doc["role"] != role:
        raise ValueError("role mismatch")
    study = doc["study_id"]
    if not isinstance(study, str) or not ID.fullmatch(study):
        raise ValueError("invalid study identifier")
    cases = doc["cases"]
    if not isinstance(cases, dict) or len(cases) > 20:
        raise ValueError("cases must map up to twenty opaque IDs to decisions")
    if role == "expectations" and len(cases) != 20:
        raise ValueError("freeze exactly twenty expected decisions")
    for case_id, decision in cases.items():
        if not ID.fullmatch(case_id) or decision not in DECISIONS:
            raise ValueError("invalid case identifier or decision")
    return data, doc


def digest(role, data, nonce):
    if len(nonce) != 32:
        raise ValueError("invalid opening nonce")
    prefix = (METHOD + "\0" + role + "\0").encode("ascii")
    return hashlib.sha256(prefix + nonce + data).hexdigest()


def seal(role, source, opening):
    data, _ = read_data(source, role)
    nonce = secrets.token_bytes(32)
    # Exclusive creation prevents a rerun from discarding an existing opening.
    fd = os.open(opening, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as output:
        output.write(nonce)
    return digest(role, data, nonce)


def verify(role, source, opening, commitment):
    data, doc = read_data(source, role)
    actual = digest(role, data, Path(opening).read_bytes())
    if not re.fullmatch(r"[0-9a-f]{64}", commitment) or not hmac.compare_digest(actual, commitment):
        raise ValueError(role + " does not match its previously recorded commitment")
    return doc


def compare(expected, observed):
    if expected["study_id"] != observed["study_id"]:
        raise ValueError("study identifiers differ")
    reference = expected["cases"]
    results = observed["cases"]
    if results.keys() - reference.keys():
        raise ValueError("operator returned a case outside the frozen population")
    matrix = {row: dict.fromkeys((*DECISIONS, "MISSING"), 0) for row in DECISIONS}
    for case_id, decision in reference.items():
        matrix[decision][results.get(case_id, "MISSING")] += 1
    return {
        "method": METHOD, "study_id": expected["study_id"], "expected_cases": len(reference),
        "observed_cases": len(results), "missing_observations": len(reference) - len(results),
        "exact_agreements": sum(matrix[label][label] for label in DECISIONS),
        "false_allows": matrix["HOLD"]["ALLOW"] + matrix["REVIEW"]["ALLOW"],
        "unnecessary_holds": matrix["ALLOW"]["HOLD"],
        "unnecessary_referrals": matrix["ALLOW"]["REVIEW"],
        "matrix_expected_by_observed": matrix,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    freeze = actions.add_parser("seal", help="print a digest and save a private opening")
    freeze.add_argument("role", choices=ROLES)
    freeze.add_argument("source")
    freeze.add_argument("opening")
    score = actions.add_parser("score", help="verify both commitments and compare all twenty cases")
    for role in ROLES:
        for suffix in ("source", "opening", "digest"):
            score.add_argument(role + "_" + suffix)
    args = parser.parse_args()
    if args.action == "seal":
        print(seal(args.role, args.source, args.opening))
        return
    docs = [verify(role, *(getattr(args, role + "_" + s) for s in ("source", "opening", "digest")))
            for role in ROLES]
    print(json.dumps(compare(*docs), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
