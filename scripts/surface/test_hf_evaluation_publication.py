"""Offline publication controls; no API client, credentials or model is invoked."""
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
import yaml

PATH = Path(__file__).with_name("publish-hf-evaluation.py")
SPEC = importlib.util.spec_from_file_location("evaluation_publisher", PATH)
publisher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publisher)
SOURCE = "a" * 40


def test_published_readme_configures_every_manifest_bank_without_changing_its_bytes():
    payload = publisher.build_payload("pack", SOURCE)
    manifest = json.loads(payload["lm-eval/manifest.json"])
    header = payload["README.md"].decode().split("---", 2)[1]
    metadata = yaml.safe_load(header)
    configs = metadata["configs"]
    expected = {row["axis"]: row for row in manifest["axes"]}
    assert len(configs) == len(expected) == 12
    assert {config["config_name"] for config in configs} == set(expected)
    assert [config["config_name"] for config in configs if config.get("default")] == ["governance"]
    assert "license" not in metadata  # No collection-wide grant is invented.
    configured_paths = set()
    for config in configs:
        name = config["config_name"]
        path = f"lm-eval/{name}/bank.jsonl"
        assert config["data_files"] == [{"split": "train", "path": path}]
        assert publisher.digest(payload[path]) == expected[name]["bank_sha256"]
        configured_paths.add(path)
    assert configured_paths == {path for path in payload if path.endswith("/bank.jsonl")}


@pytest.mark.parametrize("target,held", [("pack", 8), ("auto-measure", 4)])
def test_review_payload_retains_unresolved_declarations(target, held):
    payload = publisher.build_payload(target, SOURCE)
    release = json.loads(payload["SOURCE_REVISION.json"])
    assert release["source_rights"]["state"] == "UNRESOLVED_SOURCE_DECLARATIONS"
    assert len(release["source_rights"]["unresolved"]) == held
    assert release["source_rights"]["scope"] == "SOURCE_DECLARATIONS_ONLY_NOT_LEGAL_CLEARANCE"
    assert release["publisher_model_calls"] == 0 and release["writes_board"] is False
    for path, raw in payload.items():
        if path != "SOURCE_REVISION.json":
            assert release["files"][path] == publisher.digest(raw)


@pytest.mark.parametrize("target", ["pack", "auto-measure"])
def test_apply_preflight_blocks_current_conflicts(target):
    with pytest.raises(ValueError, match="publication blocked"):
        publisher.build_payload(target, SOURCE, require_publishable_rights=True)


def test_auto_measure_does_not_export_a_bank_outside_the_validated_projection(monkeypatch):
    extra = publisher.ROOT / publisher.SPACE / "banks" / "unreviewed.jsonl"
    original_glob = Path.glob
    original_source = publisher.source_bytes

    def injected_glob(path, pattern):
        found = list(original_glob(path, pattern))
        return iter(found + [extra] if path == extra.parent and pattern == "*.jsonl" else found)

    def injected_source(path, committed=False):
        if path == f"{publisher.SPACE}/banks/unreviewed.jsonl":
            return b'{"fixture":"unreviewed bank"}\n'
        return original_source(path, committed)

    # Model an extra local/committed bank without writing it into the shared checkout.
    monkeypatch.setattr(Path, "glob", injected_glob)
    monkeypatch.setattr(publisher, "source_bytes", injected_source)
    payload = publisher.build_payload("auto-measure", SOURCE)
    assert "banks/unreviewed.jsonl" not in payload
    assert len([path for path in payload if path.startswith("banks/") and path.endswith(".jsonl")]) == 5


def test_exact_payload_privacy_gate_accepts_bounded_text():
    publisher.privacy_preflight({"README.md": b"Bounded synthetic publication fixture.\n"})


def test_exact_payload_privacy_gate_rejects_a_planted_credential():
    with pytest.raises(subprocess.CalledProcessError) as error:
        publisher.privacy_preflight({"SOURCE_REVISION.json": (json.dumps({"fixture": "hf_" + "x" * 32}) + "\n").encode()})
    assert error.value.returncode == 1


def test_uncheckable_payload_is_not_a_privacy_pass():
    with pytest.raises(subprocess.CalledProcessError) as error:
        publisher.privacy_preflight({"fixture.parquet": b"opaque synthetic fixture"})
    assert error.value.returncode == 2


def test_outgoing_payload_cannot_escape_the_exact_byte_stage():
    with pytest.raises(ValueError, match="unsafe publication payload path"):
        publisher.privacy_preflight({"../escape.txt": b"fixture"})
