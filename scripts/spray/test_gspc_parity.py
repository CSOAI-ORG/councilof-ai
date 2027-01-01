import hashlib
import importlib.util
import io
import json
import zipfile
from pathlib import Path

import pytest


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("gspc_parity", HERE / "verify-gspc-parity.py")
assert SPEC and SPEC.loader
parity = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(parity)

SPRAY_SPEC = importlib.util.spec_from_file_location("gspc_spray", HERE / "gspc-spray.py")
assert SPRAY_SPEC and SPRAY_SPEC.loader
spray = importlib.util.module_from_spec(SPRAY_SPEC)
SPRAY_SPEC.loader.exec_module(spray)


def fixture(as_of: str = "2026-09-12T13:27:43Z", read_at: str | None = None) -> dict[str, bytes]:
    root = {"as_of": as_of, "card_count": 2,
            "card_sha256": ["00" * 32, "11" * 32], "merkle_root": "22" * 32}
    root_bytes = (json.dumps(root) + "\n").encode()
    snapshot = {"as_of": root["as_of"], "card_count": 2, "merkle_root": root["merkle_root"],
                "root_sha256": hashlib.sha256(root_bytes).hexdigest()}
    if read_at is not None:
        snapshot["read_at"] = read_at
    files = {name: f"fixture {name}\n".encode() for name in parity.FILES}
    files["root.json"] = root_bytes
    files["SNAPSHOT.json"] = (json.dumps(snapshot) + "\n").encode()
    rows = []
    for name in parity.FILES:
        if name != "manifest.jsonl":
            rows.append(json.dumps({"file": name, "bytes": len(files[name]),
                                    "sha256": hashlib.sha256(files[name]).hexdigest()}))
    files["manifest.jsonl"] = ("\n".join(rows) + "\n").encode()
    return files


def test_validate_accepts_a_self_consistent_snapshot():
    result = parity.validate("fixture", fixture())
    assert result["card_count"] == 2


def test_validate_rejects_manifest_drift():
    files = fixture()
    files["README.md"] += b"changed"
    try:
        parity.validate("fixture", files)
    except ValueError as error:
        assert "manifest entry" in str(error)
    else:
        raise AssertionError("manifest drift passed")


@pytest.mark.parametrize("conflicting", [False, True], ids=["identical", "conflicting"])
def test_validate_rejects_duplicate_manifest_entries(conflicting):
    files = fixture()
    duplicate = json.loads(files["manifest.jsonl"].splitlines()[0])
    if conflicting:
        duplicate.update(bytes=0, sha256="0" * 64)
    # The earlier entry used to disappear when the rows were converted to a dict.
    files["manifest.jsonl"] = json.dumps(duplicate).encode() + b"\n" + files["manifest.jsonl"]
    with pytest.raises(ValueError, match="manifest has duplicate entry"):
        parity.validate("fixture", files)


@pytest.mark.parametrize("reader,error", [
    (spray.kaggle_public_files, spray.Refused), (parity.read_kaggle, ValueError),
], ids=["publisher", "verifier"])
@pytest.mark.parametrize("duplicate_path", ["board.json", "other/board.json"], ids=["same-path", "same-basename"])
@pytest.mark.parametrize("conflicting", [False, True], ids=["identical", "conflicting"])
def test_kaggle_readers_reject_duplicate_required_files(monkeypatch, reader, error, duplicate_path, conflicting):
    files = fixture()
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as archive:
        archive.writestr(duplicate_path, b"conflicting earlier copy" if conflicting else files["board.json"])
        for name, data in files.items():
            if name == duplicate_path:
                with pytest.warns(UserWarning, match="Duplicate name"):
                    archive.writestr(name, data)
            else:
                archive.writestr(name, data)
    metadata = json.dumps({"versions": [{"versionNumber": 1, "status": "Ready"}]}).encode()
    def fetch(url, timeout=120):
        return metadata if "/view/" in url else body.getvalue()
    monkeypatch.setattr(spray, "fetch_ok", fetch)
    monkeypatch.setattr(parity, "get", fetch)
    with pytest.raises(error, match="duplicate required file: board.json"):
        reader()


@pytest.mark.parametrize("reader", [spray.kaggle_public_files, parity.read_kaggle], ids=["publisher", "verifier"])
@pytest.mark.parametrize("layout", ["flat", "nested", "mixed"])
def test_kaggle_readers_preserve_unique_archive_layouts(monkeypatch, reader, layout):
    files = fixture()
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as archive:
        archive.writestr("snapshot/", b"")
        for name, data in files.items():
            prefix = "snapshot/" if layout == "nested" or (layout == "mixed" and name == "board.json") else ""
            archive.writestr(prefix + name, data)
    metadata = json.dumps({"versions": [{"versionNumber": 1, "status": "Ready"}]}).encode()
    def fetch(url, timeout=120):
        return metadata if "/view/" in url else body.getvalue()
    monkeypatch.setattr(spray, "fetch_ok", fetch)
    monkeypatch.setattr(parity, "get", fetch)
    assert reader() == files


def test_preflight_refuses_a_newer_hugging_face_snapshot(monkeypatch):
    remote = json.dumps({"as_of": "2026-09-13T00:00:00Z"}).encode()
    monkeypatch.setattr(spray, "fetch_ok", lambda *_args, **_kwargs: remote)
    with pytest.raises(spray.Refused, match="newer as_of"):
        spray.refuse_newer_remote(["hf"], {"as_of": "2026-09-12T13:27:43Z"})


def test_verify_waits_for_a_kaggle_archive_that_is_behind_then_passes(monkeypatch):
    fresh = fixture(as_of="2026-09-13T08:40:49Z")
    stale = fixture(as_of="2026-09-13T06:03:55Z")
    reads = [stale, stale, fresh]
    monkeypatch.setattr(parity, "read_hf", lambda: fresh)
    monkeypatch.setattr(parity, "read_kaggle", lambda: reads.pop(0))
    slept = []
    result = parity.verify(require_live=False, kaggle_wait_seconds=120, poll_seconds=30, sleep=slept.append)
    assert result["state"] == "EXTERNALLY_VERIFIED"
    assert slept == [30, 30]


def test_verify_does_not_wait_on_an_equal_as_of_byte_mismatch(monkeypatch):
    fresh = fixture()
    other = dict(fresh); other["README.md"] = fresh["README.md"] + b"\nedited"
    monkeypatch.setattr(parity, "read_hf", lambda: fresh)
    monkeypatch.setattr(parity, "read_kaggle", lambda: other)
    # validate() would refuse the edited README on its manifest first; this test is about the
    # wait decision, so let both sides through to the byte comparison.
    monkeypatch.setattr(parity, "validate", lambda label, files: ("same",))
    slept = []
    with pytest.raises(ValueError, match="byte mismatches"):
        parity.verify(require_live=False, kaggle_wait_seconds=600, poll_seconds=30, sleep=slept.append)
    assert slept == []


def test_verify_waits_for_an_older_capture_of_the_same_root(monkeypatch):
    prior = fixture(read_at="2026-11-22T07:50:33Z")
    current = fixture(read_at="2026-11-30T05:39:09+01:00")
    assert prior["root.json"] == current["root.json"]
    monkeypatch.setattr(parity, "read_hf", lambda: current)
    reads = iter([prior, current])
    monkeypatch.setattr(parity, "read_kaggle", lambda: next(reads))
    slept = []
    result = parity.verify(require_live=False, kaggle_wait_seconds=7, poll_seconds=30, sleep=slept.append)
    assert result["state"] == "EXTERNALLY_VERIFIED"
    assert slept == [7]


def test_verify_still_fails_when_an_older_capture_does_not_propagate(monkeypatch):
    monkeypatch.setattr(parity, "read_hf", lambda: fixture(read_at="2026-11-30T04:39:09Z"))
    monkeypatch.setattr(parity, "read_kaggle", lambda: fixture(read_at="2026-11-22T07:50:33Z"))
    slept = []
    with pytest.raises(ValueError, match="archive is still behind after the bounded wait"):
        parity.verify(require_live=False, kaggle_wait_seconds=7, poll_seconds=5, sleep=slept.append)
    assert slept == [5, 2]


@pytest.mark.parametrize(("status", "seconds"), [
    ("PUBLISHED", 900), ("PUBLISHED-UNCONFIRMED", 900), ("FAILED", 0), (None, 0),
])
def test_cli_only_waits_after_an_accepted_kaggle_upload(monkeypatch, tmp_path, status, seconds):
    report = tmp_path / "spray-report.json"
    if status is not None:
        report.write_text(json.dumps({"results": [{"surface": "hf", "status": "PUBLISHED"},
                                                  {"surface": "kaggle", "status": status}]}))
    monkeypatch.setattr("sys.argv", ["verify", "--kaggle-wait-seconds", "900", "--publisher-report", str(report)])
    calls = []
    monkeypatch.setattr(parity, "verify", lambda **kwargs: calls.append(kwargs) or {})
    assert parity.main() == 0
    assert calls == [{"require_live": True, "kaggle_wait_seconds": seconds}]


def test_newest_ready_version_ignores_stale_current_pointer_and_pending_version():
    metadata = {
        "currentVersionNumber": 24,
        "versions": [
            {"versionNumber": 27, "status": "Pending"},
            {"versionNumber": 24, "status": "Ready"},
            {"versionNumber": 26, "status": "Ready"},
            {"versionNumber": 25, "status": "Ready"},
        ],
    }
    assert parity.newest_ready_kaggle_version(metadata) == 26
    assert spray.newest_ready_kaggle_version(metadata) == 26


def test_parity_downloads_the_newest_ready_version_explicitly(monkeypatch):
    metadata = {"currentVersionNumber": 24, "versions": [{"versionNumber": 26, "status": "Ready"}]}
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as archive:
        for name in parity.FILES:
            archive.writestr(name, name)
    seen = []

    def fake_get(url, timeout=120):
        seen.append(url)
        return json.dumps(metadata).encode() if "/view/" in url else body.getvalue()

    monkeypatch.setattr(parity, "get", fake_get)
    files = parity.read_kaggle()
    assert set(files) == set(parity.FILES)
    assert seen[-1].endswith("?datasetVersionNumber=26")
