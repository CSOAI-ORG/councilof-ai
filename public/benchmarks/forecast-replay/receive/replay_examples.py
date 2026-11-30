"""Reproduce the cross-format example. Downloads two version-pinned public documents."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys
from twin_transfer import compare, digest

SOURCES = {
    "twin": ("https://raw.githubusercontent.com/eclipse-ditto/ditto/54ef35d305341e9a05f29d1f08e0f63e45a61681/documentation/src/main/resources/pages/ditto/basic-thing.md", "thingId"),
    "transfer": ("https://raw.githubusercontent.com/hyperledger-firefly/firefly/3b975f8d3ba177fda6885ca104f198683d40bad4/doc-site/docs/reference/types/tokentransfer.md", "blockchainEvent"),
}


def example(name):
    url, key = SOURCES[name]
    data = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--location",
                                    "--proto", "=https", "--proto-redir", "=https", "--max-time", "45", url])
    matches = []
    for block in re.findall(r"^```json\s*\n(.*?)^```", data.decode(), re.DOTALL | re.MULTILINE):
        document = json.loads(block)
        if isinstance(document, dict) and key in document:
            matches.append(block.encode())
    if len(matches) != 1:
        raise ValueError("Expected exactly one example of " + name)
    return matches[0]


def exercise(twin, transfer, reference):
    def as_bytes(value):
        return json.dumps(value, sort_keys=True).encode()

    controls = {}
    def check(name, t, tx, ref, expected):
        try:
            result = compare(t, tx, ref)["result"]
        except ValueError:
            result = "HOLD"
        if result != expected:
            raise ValueError(name + " returned " + result)
        controls[name] = result

    check("unlinked_public_examples", twin, transfer, b"{}", "HOLD")
    check("explicit_synthetic_reference", twin, transfer, reference, "REFERENCE_MATCH")
    for name, change in [("wrong_pool", {"pool": "other-pool"}), ("different_recipient", {"to": "other-account"}),
                         ("wrong_event", {"blockchainEvent": "another-event"}), ("missing_event", {"blockchainEvent": None}),
                         ("changed_amount", {"amount": "1000000000000000001"}), ("numeric_amount", {"amount": 10**18})]:
        record = json.loads(transfer)
        record.update(change)
        check(name, twin, as_bytes(record), reference, "HOLD")
    twin_record = json.loads(twin)
    twin_record["policyId"] = "example:changed-policy"
    check("different_policy", as_bytes(twin_record), transfer, reference, "HOLD")
    check("byte_only_change", twin+b" ", transfer, reference, "HOLD")
    record = json.loads(reference)
    wrong = deepcopy(record)
    wrong["expected"]["thingId"] = "example:other"
    check("wrong_twin_reference", twin, transfer, as_bytes(wrong), "HOLD")
    check("ambiguous_reference", twin, transfer, b'{"expected":{},'+reference.strip()[1:], "HOLD")
    return controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-inputs", type=Path, metavar="NEW_DIRECTORY",
                        help="Write the exact fetched twin.json and transfer.json to a new directory")
    args = parser.parse_args()
    if args.write_inputs and args.write_inputs.exists():
        parser.error("Choose a new input directory; existing files are never replaced")
    twin, transfer = example("twin"), example("transfer")
    reference = Path(__file__).with_name("example-reference.json").read_bytes()
    result = exercise(twin, transfer, reference)
    if args.write_inputs:
        args.write_inputs.mkdir(exist_ok=False)
        (args.write_inputs / "twin.json").write_bytes(twin)
        (args.write_inputs / "transfer.json").write_bytes(transfer)
    print(json.dumps({"scope":"Public documentation examples and a synthetic cross-reference.",
                      "twin_sha256":digest(twin),"transfer_sha256":digest(transfer),
                      "controls":result}, indent=2))


if __name__ == "__main__":
    main()

