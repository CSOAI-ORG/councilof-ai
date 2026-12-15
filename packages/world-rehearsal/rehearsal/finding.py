"""One selected evidence file, one explicit fixture recipe, one replayable local report.

The file is data. Its links, instructions, signature and claimed permissions are
never executed, fetched, authenticated or adopted as authority by this module.
"""
import base64
import binascii
import json
import re
from . import VERSION
from .dependencies import fabric
from .engine import configure, digest, fingerprint, simulate
from .evidence import bundle_for, compare, strict_json

MAX_SOURCE_BYTES = 64 * 1024
MAX_REPORT_BYTES = 2 * 1024 * 1024
MAX_SAFE_INTEGER = 2 ** 53 - 1
RECIPE = "evidence-revocation-at-decision"
REPORT_SCHEMA = "csoai.finding-rehearsal-report/0.1"
PARAMETERS = {"seed", "population", "rounds", "revocation_tick", "permit_expires_tick"}
REPORT_KEYS = {"schema", "engine_version", "engine_fingerprint", "source", "recipe",
               "parameters", "baseline", "evidence_aware", "comparison", "decision_mapping",
               "perspectives", "follow_up", "scope", "limits", "evidence_events", "report_id"}
LIMITS = (
    "Synthetic fixture only; the selected source does not determine the simulation's rules or outcomes.",
    "The user selected the recipe; actual affected decisions and a causal mapping from this finding are not established.",
    "Source bytes and canonical event identity are checked; source truth, signature and anchors remain unverified.",
    "Counts are synthetic selection updates across record-ticks, not unique people or real-world effectiveness.",
    "No human authority, external effect, model calls, GSPC admission or training/reuse permission is granted.",
    "Follow-up is a prospective checklist, not a scheduled observation, remediation or learning result.",
)


def bind_source(raw):
    """Retain exact UTF-8 bytes, including whitespace and unverified attestations."""
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_SOURCE_BYTES:
        raise ValueError("Select one evidence-event JSON file between 1 byte and 64 KiB")
    event = strict_json(raw.decode("utf-8"))
    if not isinstance(event, dict):
        raise ValueError("Source must be one canonical evidence-event object, not a batch")
    # The UI saves parsed report JSON. A canonical event can carry Python-sized
    # integers, but this workbench must not silently round its copied fields in JS.
    # Large integral floats can also stringify as unsafe integers in the browser.
    pending = [event]
    while pending:
        value = pending.pop()
        if type(value) in (int, float) and abs(value) > MAX_SAFE_INTEGER:
            raise ValueError("Source numbers must fit the browser safe integer range (-9007199254740991 to 9007199254740991)")
        if isinstance(value, dict):
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)
    identity = event.get("event_id")
    if not isinstance(identity, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", identity):
        raise ValueError("Source requires its exact canonical event_id")
    # Canonicalisation checks all nested values, not only the numeric value field.
    fabric.jcs(event)
    errors = fabric.validate(event)
    if errors:
        raise ValueError("Invalid source event: " + "; ".join(errors))
    if identity != fabric.compute_event_id(event):
        raise ValueError("Source event_id does not match its canonical content")
    return {
        "encoding": "base64", "content_base64": base64.b64encode(raw).decode("ascii"),
        "sha256": fabric.sha256_hex(raw), "byte_count": len(raw), "event_id": identity,
        "event_schema": event["schema"], "subject": event["subject"],
        "claim": event["claim"]["text"], "method": event["method"], "state": event["state"],
        "limits": event["limits"],
        "available_fields": {
            "declared": "UNAVAILABLE" if event["declared"] is None else "PRESENT_UNVERIFIED",
            "observed": "UNAVAILABLE" if event["observed"] is None else "PRESENT_UNVERIFIED",
            "signature": "PRESENT_UNVERIFIED" if event.get("signature") is not None else "NOT_PROVIDED",
            "real_decision_mapping": "NOT_ESTABLISHED",
            "training_and_reuse_permission": "NOT_ESTABLISHED",
        },
    }


def decode_source(encoded):
    if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_SOURCE_BYTES + 2) // 3):
        raise ValueError("Encoded source exceeds the 64 KiB file bound")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("Source must retain canonical base64 of the original file bytes") from error
    if base64.b64encode(raw).decode("ascii") != encoded:
        raise ValueError("Source base64 is not canonical")
    return raw


def _parameters(params):
    if not isinstance(params, dict) or set(params) - PARAMETERS:
        raise ValueError("Matched pair accepts only seed, population and the three timing parameters")
    return {key: value for key, value in configure(params).items() if key != "intervention"}


def rehearse(raw, recipe, parameters):
    if recipe != RECIPE:
        raise ValueError("Explicitly select the evidence-revocation-at-decision recipe")
    source = bind_source(raw)
    params = _parameters(parameters)
    baseline, aware = [bundle_for(simulate({**params, "intervention": mode}))
                       for mode in ("baseline", "evidence-aware")]
    comparison = compare(baseline, aware)  # Replays both originals and checks all paired inputs.
    assessment = comparison["assessment"]
    delta = comparison["new_revoked_A_selection_delta"]
    a, b = comparison["first_summary"], comparison["second_summary"]
    result = (f"{assessment}: baseline {a['new_revoked_A_selections']}, "
              f"evidence-aware {b['new_revoked_A_selections']} new revoked-A selections; "
              f"change {delta} record-tick updates.")
    scope = {"simulation": True, "model_calls": 0, "human_authority": False,
             "external_effect": False, "gspc_admitted": False,
             "source_truth": "UNVERIFIED", "source_signature": "UNVERIFIED",
             "actual_affected_decisions": "NOT_ESTABLISHED",
             "model_training_permission": "NOT_ESTABLISHED",
             "source_reuse_permission": "NOT_ESTABLISHED"}
    core = {
        "schema": REPORT_SCHEMA, "engine_version": VERSION, "engine_fingerprint": fingerprint(),
        "source": source, "recipe": recipe, "parameters": params,
        "baseline": baseline, "evidence_aware": aware, "comparison": comparison,
        "decision_mapping": {
            "selection": "USER_SELECTED_RECIPE", "real_mapping": "NOT_ESTABLISHED",
            "fixture_decision": "Choose synthetic supplier A, B or C at each permitted tick.",
            "baseline": "Keep the initial evidence snapshot after A is revoked.",
            "intervention": "Recheck evidence at decision time and exclude revoked A.",
            "hypothesis": "Within this fixture, checking current evidence can reduce new selections using revoked A when decisions occur after revocation.",
            "source_role": "A source-bound prompt for rehearsal; no source field is automatically mapped to a supplier, decision or causal effect.",
        },
        "perspectives": {
            "sme": {"result": result,
                    "next": "Identify the real affected decision, responsible owner and evidence dependency before considering a practical change. The fixture is not an operational recommendation."},
            "reviewer": {"result": result,
                         "next": "Check the retained source bytes, event identity, missing source fields and identical paired parameters. Replay establishes internal consistency; independently check truth and any signature."},
            "ai_provider": {"result": result,
                            "next": "This run evaluates no model and authorises no training. Establish source rights and model/version/task scope, then predeclare a separate evaluation and negative control before drawing provider conclusions."},
        },
        "follow_up": {
            "state": "PROSPECTIVE_NOT_SCHEDULED", "observation": None,
            "requirements": [
                "Verify source provenance, relevant facts, retention and reuse rights; a matching hash is not proof of truth or permission.",
                "Document one real affected decision, its owner and evidence dependency; explain why this recipe is relevant or choose another method outside this workbench.",
                "Before observing outcomes, declare the comparison, metric, denominator, time window, negative control and conditions that would contradict the hypothesis.",
                "For any real external test, use the existing authority/effect process with an actual authorised operator; this report supplies no approval.",
                "Retain the later observation and its limits in a separate canonical event, reference this report ID and source digest, and obtain an independent readback.",
                "Compare the later observation with the predeclared expectation; record contradiction, missing exposure or uncertainty as well as support. Rehearsing again does not itself validate the real hypothesis.",
            ],
        },
        "scope": scope, "limits": list(LIMITS),
    }
    event = fabric.build(
        subject={"kind": "sandbox_run", "locator": "sha256:" + digest(core)},
        claim={"text": "Retained source-bound matched synthetic rehearsal; real effects remain unmeasured"},
        method={"id": "world-rehearsal-finding-report", "version": VERSION,
                "holder": "csoai", "code_sha256": fingerprint()},
        declared={"source_event_id": source["event_id"], "source_bytes_sha256": source["sha256"],
                  "source_byte_count": source["byte_count"], "recipe": recipe, "parameters": params},
        observed={"report_core_sha256": digest(core), "baseline_bundle_id": baseline["bundle_id"],
                  "evidence_aware_bundle_id": aware["bundle_id"], "comparison": comparison, "scope": scope},
        state="UNMEASURED", value=None, limits=LIMITS)
    payload = {**core, "evidence_events": [event]}
    report = {**payload, "report_id": "sha256:" + digest(payload)}
    # Budget the complete default export, not only the incoming source. Refuse,
    # never truncate, if an unusually shaped source cannot fit the existing host.
    if len(json.dumps(report, indent=2).encode("utf-8")) + 1 > MAX_REPORT_BYTES:
        raise ValueError("Complete report exceeds the existing 2 MiB bound; select a smaller source event")
    return report


def from_request(request):
    if not isinstance(request, dict) or set(request) != {"source_base64", "recipe", "parameters"}:
        raise ValueError("Provide one source file, an explicit recipe and matched parameters")
    return rehearse(decode_source(request["source_base64"]), request["recipe"], request["parameters"])


def verify_report(report):
    if not isinstance(report, dict) or set(report) != REPORT_KEYS:
        raise ValueError("Unsupported finding report shape")
    if report["schema"] != REPORT_SCHEMA or report["engine_version"] != VERSION:
        raise ValueError("Unsupported report version. Reopen it with the retained source version that created it.")
    if report["engine_fingerprint"] != fingerprint():
        raise ValueError("Different engine bytes; report replay requires the pinned implementation")
    source = report["source"]
    if not isinstance(source, dict) or not isinstance(source.get("content_base64"), str):
        raise ValueError("Report must retain the original source file bytes")
    expected = rehearse(decode_source(source["content_base64"]), report["recipe"], report["parameters"])
    if fabric.jcs(report) != fabric.jcs(expected):
        raise ValueError("Finding report does not match deterministic replay and source binding")
    return {"state": "REPORT_REPLAY_MATCH", "report_id": report["report_id"],
            "source_bytes_sha256": source["sha256"], "source_event_id": source["event_id"],
            "source_truth_verified": False, "signature_verified": False,
            "human_authority": False, "external_effect": False, "gspc_admitted": False,
            "model_training_permission": "NOT_ESTABLISHED", "source_reuse_permission": "NOT_ESTABLISHED"}


def report_events(report):
    verify_report(report)
    return "".join(fabric.jcs(event).decode("utf-8") + "\n" for event in report["evidence_events"])
