#!/usr/bin/env python3
"""Offline EvalHub request/source preflight; no submission, model call or admission.

Reads request.json, provider.json and binding.json from --case. binding.observed_at
is the frozen review observation; source_observed_at retains an earlier source time.
Uses the retained
EvalHub source contract, exact benchmark metadata and bound source records. Emits
the existing evidence-event and connector-envelope formats under --out. A source
contract match never establishes present service, adapter-format or model readiness.

python3 scripts/adapters/evalhub_request.py --case DIR --out NEW_DIR
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
from adapters import connector_envelope as ce  # noqa: E402

_spec = importlib.util.spec_from_file_location("evidence_event", ROOT / "packages/evidence-fabric/event.py")
assert _spec and _spec.loader
event = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(event)

UPSTREAM_REVISION = "9c1660e0904d094b9f849fd90c798295cc138ec3"
CONTRACT = HERE / "fixtures/evalhub-request/upstream-contract.json"
CONTRACT_SHA256 = "64a5faf286e4c24d4d3aca509755cec130a396223ae55c8469166e7526dd0abc"
REPLAY_ADAPTER_SHA256 = "ce8615cffb8fc80ab7da03f02e62a9a211744dbb3f1b0583adf8303f368796f7"
PINS = ("source_sha256", "model_sha256", "benchmark_sha256", "capture_sha256", "answer_key_sha256", "score_script_sha256")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
MAX_BYTES = 8 * 1024 * 1024
PRODUCER = "scripts/adapters/evalhub_request.py"
EVENT_FILE = "evalhub-request-event.json"


class InputRefused(ValueError):
    """Unreadable or ambiguous selected input; not a compatibility verdict."""


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _pairs(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise InputRefused("duplicate JSON key")
        obj[key] = value
    return obj


def parse(raw: bytes):
    try:
        return json.loads(raw, object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(InputRefused("non-finite JSON number")))
    except (ValueError, UnicodeDecodeError) as exc:
        raise InputRefused("input is not unambiguous UTF-8 JSON") from exc


class Inputs:
    """Read selected regular files once; source paths cannot leave the case root."""

    def __init__(self, root: Path):
        self.root = root.resolve(strict=True)
        self.raw: dict[str, bytes] = {}

    def read(self, name: str) -> bytes:
        if not isinstance(name, str) or not name or Path(name).is_absolute() or ".." in Path(name).parts:
            raise InputRefused("source path must stay inside the selected case")
        if name in self.raw:
            return self.raw[name]
        path = self.root
        for part in Path(name).parts:
            path = path / part
            if path.is_symlink():
                raise InputRefused("source symlinks are not accepted")
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            raise InputRefused("source must be an available regular file of at most 8 MiB")
        raw = path.read_bytes()
        if len(raw) > MAX_BYTES:
            raise InputRefused("source exceeded the bounded read size")
        self.raw[name] = raw
        return raw

    def document(self, name: str) -> dict:
        doc = parse(self.read(name))
        if not isinstance(doc, dict):
            raise InputRefused("selected JSON document must be an object")
        return doc


def load_contract(path: Path = CONTRACT) -> dict:
    raw = Inputs(path.parent).read(path.name)
    if sha(raw) != CONTRACT_SHA256:
        raise InputRefused("unsupported or changed EvalHub contract projection")
    return parse(raw)


def _pointer(doc, pointer):
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise InputRefused("a version/ref JSON pointer is required")
    for part in pointer[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        try:
            doc = doc[int(part)] if isinstance(doc, list) else doc[part]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise InputRefused("version/ref pointer does not resolve") from exc
    return doc


def _check(request: dict, provider: dict, binding: dict, inputs: Inputs, contract: dict):
    findings, rows = [], []

    def add(code, index=None, unknown=False):
        findings.append({"code": code, "benchmark_index": index,
                         "state": "UNCHECKABLE" if unknown else "DIVERGENT"})

    runtime = provider.get("runtime")
    if not isinstance(runtime, dict):
        raise InputRefused("provider runtime must be an object")
    backend = binding.get("backend")
    mode = binding.get("evaluation_mode")
    if backend not in ("local", "k8s"):
        add("BACKEND_UNKNOWN", unknown=True)
    elif not isinstance(runtime.get(backend), dict):
        add("PROVIDER_BACKEND_UNSUPPORTED")
    if mode not in ("model_execution", "retained_replay"):
        add("EXECUTION_MODE_UNKNOWN", unknown=True)
    benchmarks = request.get("benchmarks")
    if not isinstance(benchmarks, list) or not benchmarks or "collection" in request:
        add("EXPLICIT_BENCHMARKS_REQUIRED", unknown=True)
        return findings, rows
    sources = binding.get("sources", [])
    if not isinstance(sources, list) or any(not isinstance(s, dict) for s in sources):
        raise InputRefused("sources must be a list of source bindings")
    indices = [s.get("benchmark_index") for s in sources]
    if any(type(i) is not int or i < 0 or i >= len(benchmarks) for i in indices) or len(set(indices)) != len(indices):
        raise InputRefused("source bindings need unique existing benchmark indices")
    configured = provider.get("benchmarks", [])
    if not isinstance(configured, list):
        raise InputRefused("provider benchmarks must be a list")
    resource = provider.get("resource")
    provider_id = provider.get("id") or (resource.get("id") if isinstance(resource, dict) else None)
    if not isinstance(provider_id, str) or not provider_id:
        add("PROVIDER_ID_UNKNOWN", unknown=True)
    schemas = contract["schemas"]
    allowed_types = schemas["TestDataRefType"]["enum"]
    kinds = [next(iter(v["required"])) for v in schemas["TestDataRef"]["oneOf"]]
    model = request.get("model")
    if not isinstance(model, dict) or not isinstance(model.get("name"), str) or not model["name"]:
        add("MODEL_IDENTITY_REQUIRED")
        model = {}

    for i, benchmark in enumerate(benchmarks):
        if not isinstance(benchmark, dict):
            add("BENCHMARK_NOT_OBJECT", i)
            continue
        if any(not isinstance(benchmark.get(k), str) or not benchmark[k] for k in ("id", "provider_id")):
            add("BENCHMARK_IDENTITY_REQUIRED", i)
            continue
        row = {"benchmark_index": i, "provider_id": benchmark.get("provider_id"),
               "benchmark_id": benchmark.get("id"), "source_state": "UNKNOWN", "reported_source_lifecycle": None}
        rows.append(row)
        if provider_id and benchmark.get("provider_id") != provider_id:
            add("PROVIDER_MISMATCH", i)
        offered = [b for b in configured if isinstance(b, dict) and b.get("id") == benchmark.get("id")]
        if len(offered) != 1:
            add("BENCHMARK_SUPPORT_UNKNOWN", i, unknown=True)
            continue
        metadata = offered[0].get("metadata")
        if metadata is not None and (not isinstance(metadata, dict) or type(metadata.get("schema_version")) is not int or metadata.get("schema_version") != 1):
            add("METADATA_VERSION_UNSUPPORTED", i, unknown=True)
            continue
        # Metadata is per benchmark. Provider metadata and agent hints are not inherited.
        requirement = None
        accepted = None
        if metadata is not None and "test_data" in metadata:
            td = metadata["test_data"]
            if not isinstance(td, dict):
                add("TEST_DATA_DECLARATION_UNSUPPORTED", i, unknown=True)
                continue
            requirement, accepted = td.get("requirement"), td.get("accepted_types")
            requirements = schemas["BenchmarkMetadataTestData"]["properties"]["requirement"]["enum"]
            if (requirement not in requirements or not isinstance(accepted, list)
                    or any(t not in allowed_types for t in accepted)
                    or (requirement in ("bundled", "generated")) != (len(accepted) == 0)):
                add("TEST_DATA_DECLARATION_UNSUPPORTED", i, unknown=True)
                continue
        source = next((s for s in sources if s["benchmark_index"] == i), None)
        data = benchmark.get("test_data_ref")
        if data is None:
            if requirement == "required":
                add("TEST_DATA_REQUIRED", i)
            if requirement == "optional_with_alternatives":
                add("ALTERNATIVE_INPUT_UNVERIFIED", i, unknown=True)
            if source and source.get("kind") == "retained_capture":
                row["evaluation_kind"] = "retained_replay"
                if (backend in ("local", "k8s") and backend != "local") or provider_id != "csoai_source_replay" or benchmark.get("id") != "article50_reading":
                    add("RETAINED_ADAPTER_SCOPE_MISMATCH", i)
                if mode != "retained_replay":
                    add("REPLAY_MODE_MISMATCH", i)
                expected, actual = source.get("parameters"), benchmark.get("parameters", {})
                if (not isinstance(expected, dict) or not isinstance(actual, dict) or set(expected) != set(PINS)
                        or any(not isinstance(expected.get(p), str) or not HEX64.fullmatch(expected[p]) or actual.get(p) != expected[p] for p in PINS)):
                    add("RETAINED_SOURCE_PIN_MISMATCH", i)
                try:
                    digest = sha(inputs.read(source.get("adapter_path")))
                    if digest != source.get("adapter_sha256") or digest != REPLAY_ADAPTER_SHA256:
                        add("RETAINED_ADAPTER_DIGEST_MISMATCH", i)
                    else:
                        row["source_state"] = "PIN_RECORD_AND_ADAPTER_BOUND"
                except (InputRefused, OSError):
                    add("RETAINED_ADAPTER_UNAVAILABLE", i, unknown=True)
            else:
                row["evaluation_kind"] = "model_execution"
                if mode == "retained_replay":
                    add("REPLAY_SOURCE_UNBOUND", i, unknown=True)
                if source is not None:
                    add("SOURCE_WITHOUT_TEST_DATA_REF", i)
            if not model.get("url"):
                add("MODEL_URL_REQUIRED", i)
            continue
        if not isinstance(data, dict):
            add("TEST_DATA_REF_NOT_OBJECT", i)
            continue
        data_type = data.get("type", "data_set")
        row["test_data_type"] = data_type
        row["evaluation_kind"] = "retained_replay" if data_type == "pre_recorded_data" else "model_execution"
        if data_type not in allowed_types:
            add("TEST_DATA_TYPE_UNSUPPORTED", i)
        if mode in ("model_execution", "retained_replay") and mode != row["evaluation_kind"]:
            add("REPLAY_MODE_MISMATCH", i)
        if data_type != "pre_recorded_data" and not model.get("url"):
            add("MODEL_URL_REQUIRED", i)
        if backend != "k8s":
            add("EXTERNAL_DATA_REQUIRES_K8S", i, unknown=backend not in ("local", "k8s"))
        if "resolved_sha" in data:
            add("SERVER_RESOLVED_SHA_IN_REQUEST", i)
        selected = [k for k in kinds if k in data]
        if len(selected) != 1 or set(data) - set(kinds) - {"type", "resolved_sha"}:
            add("EXACTLY_ONE_SUPPORTED_SOURCE_REQUIRED", i)
            continue
        kind = selected[0]
        ref = data[kind]
        if not isinstance(ref, dict):
            add("SOURCE_REF_NOT_OBJECT", i)
            continue
        ref_schema = schemas[{"hf": "TestDataRefHF", "git": "TestDataRefGit", "s3": "TestDataRefS3", "pvc": "TestDataRefPVC"}[kind]]
        if any(not isinstance(ref.get(k), str) or not ref[k] for k in ref_schema.get("required", [])):
            add("SOURCE_REF_REQUIRED_FIELD", i)
        for name, field in ref_schema.get("properties", {}).items():
            if name not in ref:
                continue
            value = ref[name]
            if field.get("type") == "string" and not isinstance(value, str):
                add("SOURCE_REF_FIELD_TYPE", i)
                continue
            if isinstance(value, str):
                if ("maxLength" in field and len(value) > field["maxLength"]
                        or "minLength" in field and len(value) < field["minLength"]
                        or "pattern" in field and not re.search(field["pattern"], value)):
                    add("SOURCE_REF_FIELD_CONSTRAINT", i)
            if "enum" in field and value not in field["enum"]:
                add("SOURCE_REF_FIELD_CONSTRAINT", i)
        if requirement in ("bundled", "generated"):
            add("EXTERNAL_DATA_NOT_ACCEPTED", i)
        elif accepted is not None and data_type not in accepted:
            add("BENCHMARK_DATA_TYPE_MISMATCH", i)
        elif accepted is None and data_type == "pre_recorded_data":
            add("REPLAY_SUPPORT_UNDECLARED", i, unknown=True)
        if source is None:
            add("SOURCE_BINDING_MISSING", i, unknown=True)
            continue
        row["source_kind"] = source.get("kind")
        if kind in ("hf", "git"):
            identity, revision = ("repo_id", "revision") if kind == "hf" else ("url", "ref")
            pin = ref.get(revision)
            if not isinstance(pin, str) or not HEX40.fullmatch(pin):
                # Floating refs are valid upstream syntax; the reproducibility binding is unknown.
                add("IMMUTABLE_REVISION_UNCHECKABLE", i, unknown=True)
            if source.get("kind") != kind or any(source.get(k) != ref.get(k) for k in (identity, revision, "sub_path")):
                add("SOURCE_IDENTITY_MISMATCH", i)
            if isinstance(pin, str) and HEX40.fullmatch(pin):
                row["source_state"] = "PINNED_REFERENCE_ONLY"
                row["revision"] = pin
            continue
        if source.get("kind") not in ("staged", "kaggle_output"):
            add("STAGED_SOURCE_BINDING_REQUIRED", i, unknown=True)
            continue
        if source.get("transport") != {kind: ref}:
            add("STAGED_TRANSPORT_MISMATCH", i)
        try:
            raw = inputs.read(source.get("artifact_path"))
            digest = sha(raw)
            if digest != source.get("artifact_sha256"):
                add("STAGED_BYTES_MISMATCH", i)
            else:
                row["source_state"] = "STAGED_BYTES_BOUND"
                row["artifact_sha256"] = digest
            if source.get("kind") == "kaggle_output":
                if data_type != "pre_recorded_data":
                    add("KAGGLE_OUTPUT_REQUIRES_REPLAY", i)
                version = source.get("version")
                if not isinstance(version, (str, int)) or isinstance(version, bool) or not str(version).isdigit() or int(version) < 1:
                    add("KAGGLE_VERSION_UNCHECKABLE", i, unknown=True)
                else:
                    version_doc = inputs.document(source.get("version_metadata_path"))
                    # Preserve the supplied source field. Never equate scriptVersionId with versionNumber.
                    if (_pointer(version_doc, source.get("version_pointer")) != version
                            or _pointer(version_doc, source.get("ref_pointer")) != source.get("ref")):
                        add("KAGGLE_VERSION_BINDING_MISMATCH", i)
                    row["version_pointer"] = source.get("version_pointer")
                    row["version"] = version
                envelope = inputs.document(source.get("envelope_path"))
                if ce.validate(envelope) or envelope.get("artifact", {}).get("sha256") != digest:
                    add("SOURCE_ENVELOPE_BINDING_MISMATCH", i)
                else:
                    row["reported_source_lifecycle"] = envelope["lifecycle_state"]
        except (InputRefused, OSError):
            add("STAGED_SOURCE_UNAVAILABLE", i, unknown=True)
    return findings, rows


def _state(findings):
    if any(f["state"] == "DIVERGENT" for f in findings):
        return "DIVERGENT"
    return "UNCHECKABLE" if findings else "CONSISTENT"


def assess(case: Path, contract_path: Path = CONTRACT):
    inputs = Inputs(case)
    request, provider, binding = [inputs.document(p) for p in ("request.json", "provider.json", "binding.json")]
    observed_at = binding.get("observed_at")
    if not isinstance(observed_at, str) or not UTC.fullmatch(observed_at):
        raise InputRefused("observed_at must come from a frozen UTC review observation")
    source_observed_at = binding.get("source_observed_at")
    if source_observed_at is not None and (not isinstance(source_observed_at, str) or not UTC.fullmatch(source_observed_at)):
        raise InputRefused("source_observed_at must be a frozen UTC source time when present")
    contract = load_contract(contract_path)
    findings, rows = _check(request, provider, binding, inputs, contract)
    control = copy.deepcopy(request)
    resource = provider.get("resource")
    provider_id = provider.get("id") or (resource.get("id") if isinstance(resource, dict) else None)
    if (isinstance(provider_id, str) and provider_id and isinstance(control.get("benchmarks"), list)
            and control["benchmarks"] and isinstance(control["benchmarks"][0], dict)):
        control["benchmarks"][0]["provider_id"] = "negative-control-provider-mismatch"
        control_findings, _ = _check(control, provider, binding, inputs, contract)
        got = _state(control_findings)
        if got != "DIVERGENT":
            raise InputRefused("provider-binding negative control did not discriminate")
        negative = {"id": "provider-id-substitution", "expected": "DIVERGENT", "got": got}
    else:
        negative = {"id": None, "expected": None, "got": "NOT_RUN"}
    request_digest = sha(inputs.raw["request.json"])
    state = _state(findings)
    record = event.build(
        subject={"kind": "model_run", "locator": "urn:sha256:" + request_digest},
        claim={"text": "The frozen request agrees with the scoped EvalHub source/data declarations.",
               "source_url": contract["source"]["repository"] + "/blob/" + UPSTREAM_REVISION + "/docs/openapi.json",
               "source_sha256": contract["source"]["sha256"], "read_at": observed_at},
        method={"id": PRODUCER, "version": "0.1", "holder": "csoai", "code_sha256": sha(Path(__file__).read_bytes())},
        declared={"backend": binding.get("backend"), "evaluation_mode": binding.get("evaluation_mode"),
                  "contract_revision": UPSTREAM_REVISION, "contract_sha256": CONTRACT_SHA256},
        observed={"checks": findings, "benchmarks": rows, "operational_readiness": "UNKNOWN",
                  "review_observed_at": observed_at, "source_observed_at": source_observed_at,
                  "runtime_observation_state": binding.get("operational_readiness", "UNKNOWN"),
                  "submitted": False, "writes_board": False, "source_hashes": {p: sha(raw) for p, raw in sorted(inputs.raw.items())}},
        state=state, value=None, negative_control=negative,
        limits=["Offline source/data compatibility only; present service, credentials, provider image, model and data-format readiness remain unknown.",
                "Pinned references do not prove downloaded or server-resolved bytes. Staged-byte checks do not prove upload or mounting.",
                "No inference, submission, regrade, admission, signing or publication was performed. Source lifecycle is reported only; signatures and admission authority are not verified.",
                "Kaggle version metadata is a supplied pinned record, not proof of source fetch or server acceptance. scriptVersionId and versionNumber are never equated.",
                "Only the explicit benchmark/data subset is checked; this is not a replacement for upstream request validation."],
    )
    raw = event.jcs(record) + b"\n"
    source = {"connector": "evalhub-request", "url": record["claim"]["source_url"]}
    subject = {"kind": "model-run", "id": "evalhub-request:" + request_digest, "revision": "sha256:" + request_digest}
    quarantined = state == "DIVERGENT" or any(r["reported_source_lifecycle"] == "QUARANTINED" for r in rows)
    lifecycle = "QUARANTINED" if quarantined else ("UNCHECKABLE" if state == "UNCHECKABLE" else "PROBED")
    envelope = {"schema": ce.SCHEMA, "source": source, "subject": subject, "measurement_kind": "deterministic-facts",
                "artifact": {"sha256": sha(raw), "bytes": len(raw), "path": EVENT_FILE},
                "observed_at": observed_at, "license": "UNCHECKABLE",
                "provenance": {"producer": PRODUCER, "producer_revision": "sha256:" + sha(Path(__file__).read_bytes())},
                "lifecycle_state": lifecycle, "measurement": None,
                "error": {"code": findings[0]["code"], "detail": "See the bound event for scoped source/data checks."} if findings else None,
                "idempotency_key": ce.idempotency_key(source, subject, "deterministic-facts", sha(raw)), "writes_board": False}
    if ce.validate(envelope):
        raise InputRefused("generated envelope failed the canonical validator")
    return record, envelope, raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--case", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="new directory for the event and connector envelope")
    args = parser.parse_args(argv)
    try:
        record, envelope, raw = assess(args.case)
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / EVENT_FILE).write_bytes(raw)
        (args.out / "connector-envelope.json").write_bytes(ce.canonical_bytes(envelope) + b"\n")
    except (InputRefused, OSError) as exc:
        print(f"UNCHECKABLE: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"compatibility": record["state"], "operational_readiness": "UNKNOWN",
                      "event_id": record["event_id"], "lifecycle_state": envelope["lifecycle_state"]}))
    return 1 if record["state"] == "DIVERGENT" else (2 if record["state"] == "UNCHECKABLE" else 0)


if __name__ == "__main__":
    raise SystemExit(main())
