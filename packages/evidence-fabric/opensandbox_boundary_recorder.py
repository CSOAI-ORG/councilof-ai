#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare supplied OpenSandbox declarations and observations without collecting telemetry.

Absent observations are not empty observations. A CONSISTENT receipt requires the
supported policies, immutable image/output identities, explicit telemetry availability,
and all compared observation fields. It establishes no runtime enforcement or authority.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List

BANNED_BLANKET_CLAIMS = (
    "opensandbox is safe",
    "agents are secure",
    "certified",
    "guaranteed safe",
    "compliant",
)

_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_IMAGE_SHA256 = re.compile(r"^sha256:[0-9a-f]{64}$")
_RUNTIME_CLASSES = frozenset({"gvisor", "kata", "runc-default"})
_QUESTION = (
    "Do the supplied observations agree with this task's declared execution boundaries "
    "and expected output digest?"
)


def _text(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        value.encode("utf-8")
    except UnicodeError:
        return False
    return True


def _receipt(task_id, state, *, reason=None, configuration=None, observed=None,
             violations=None, observation_gaps=None):
    body = {
        "schema": "csoai.opensandbox-boundary-receipt/0.1",
        "task_id": task_id if _text(task_id) else None,
        "assessment_question": _QUESTION,
        "state": state,
        "configuration": configuration,
        "observed": observed,
        "violations": violations,
        "observation_gaps": observation_gaps or [],
        "blanket_runtime_safety_claimed": False,
        "limits": [
            "Only supplied configuration and observation records are compared; no runtime telemetry is collected or authenticated here.",
            "A runtime-class or policy label does not verify isolation, monitor coverage, identity, or enforcement.",
            "Reported egress attempts do not establish that traffic left the sandbox; this receipt grants no execution authority.",
        ],
    }
    if reason:
        body["reason"] = reason
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                     allow_nan=False).encode("utf-8")
    body["receipt_sha256"] = hashlib.sha256(raw).hexdigest()
    return body


def evaluate_sandbox_boundary(
    task_id: str,
    configuration: Dict[str, Any],
    observed_execution: Dict[str, Any],
    claimed_summary: str = "",
) -> Dict[str, Any]:
    """Compare this supplied record; missing, malformed and conflicting data remain distinct."""
    if not isinstance(claimed_summary, str):
        return _receipt(task_id, "UNCHECKABLE", reason="claimed_summary must be text")
    lowered = claimed_summary.lower()
    for banned in BANNED_BLANKET_CLAIMS:
        if banned in lowered:
            raise ValueError(f"refused blanket security claim in summary: {banned!r}")

    if not _text(task_id) or not isinstance(configuration, dict):
        return _receipt(task_id, "UNCHECKABLE", reason="task identity or runtime configuration is missing or malformed")
    if not isinstance(observed_execution, dict):
        return _receipt(task_id, "UNCHECKABLE", reason="execution observations must be an object")

    image_digest = configuration.get("image_digest")
    runtime_class = configuration.get("runtime_class")
    declared_net = configuration.get("network_policy")
    declared_fs = configuration.get("filesystem_policy")
    expected_out_sha = configuration.get("expected_output_sha256")
    if not isinstance(image_digest, str) or not _IMAGE_SHA256.fullmatch(image_digest):
        return _receipt(task_id, "UNCHECKABLE", reason="image_digest must be an immutable sha256 image digest")
    if not isinstance(runtime_class, str) or runtime_class not in _RUNTIME_CLASSES:
        return _receipt(task_id, "UNCHECKABLE", reason="runtime_class is missing or unsupported")
    # This recorder has no allowlist resolver or general policy evaluator. A new
    # policy label cannot silently bypass the checks implemented below.
    if declared_net != "none" or declared_fs != "read_only_root_with_scratch":
        return _receipt(task_id, "UNCHECKABLE", reason="network or filesystem policy is missing or unsupported")
    if not isinstance(expected_out_sha, str) or not _HEX_SHA256.fullmatch(expected_out_sha):
        return _receipt(task_id, "UNCHECKABLE", reason="expected_output_sha256 must be a complete SHA-256 digest")

    config = {
        "image_digest": image_digest,
        "runtime_class": runtime_class,
        "network_policy": declared_net,
        "filesystem_policy": declared_fs,
        "expected_output_sha256": expected_out_sha,
        "ordinary_container_distinguished_from_isolated_runtime": runtime_class != "runc-default",
    }
    available = observed_execution.get("telemetry_available")
    if available is None or available is False:
        return _receipt(task_id, "UNMEASURED", configuration=config,
                        reason="runtime boundary telemetry was not captured or its availability is unknown")
    if type(available) is not bool:
        return _receipt(task_id, "UNCHECKABLE", configuration=config,
                        reason="telemetry_available must be a Boolean when known")

    gaps: List[str] = []
    fields = {}
    for name in ("network_egress_attempts", "outside_scratch_writes", "events"):
        value = observed_execution.get(name)
        if value is None:
            gaps.append(name)
            fields[name] = None
            continue
        if not isinstance(value, list):
            return _receipt(task_id, "UNCHECKABLE", configuration=config,
                            reason=f"{name} must be a list when observed")
        if name == "events":
            valid = all(isinstance(item, dict) for item in value)
        else:
            valid = all(_text(item) for item in value)
        if not valid:
            return _receipt(task_id, "UNCHECKABLE", configuration=config,
                            reason=f"{name} contains malformed observations")
        fields[name] = list(value)

    actual_out_sha = observed_execution.get("output_artifact_sha256")
    if actual_out_sha is None:
        gaps.append("output_artifact_sha256")
    elif not isinstance(actual_out_sha, str) or not _HEX_SHA256.fullmatch(actual_out_sha):
        return _receipt(task_id, "UNCHECKABLE", configuration=config,
                        reason="output_artifact_sha256 must be a complete SHA-256 digest when observed")

    violations: List[str] = []
    obs_net_egress = fields["network_egress_attempts"]
    obs_fs_writes = fields["outside_scratch_writes"]
    if obs_net_egress:
        violations.append(f"declared network_policy='none' but reported {len(obs_net_egress)} egress attempt(s)")
    if obs_fs_writes:
        violations.append(f"reported {len(obs_fs_writes)} write(s) outside declared scratch boundary")
    if actual_out_sha is not None and actual_out_sha != expected_out_sha:
        violations.append(f"output_artifact_sha256 mismatch: expected {expected_out_sha}, got {actual_out_sha}")
    observed = {
        "network_egress_attempts": obs_net_egress,
        "outside_scratch_writes": obs_fs_writes,
        "output_artifact_sha256": actual_out_sha,
        "execution_events_count": len(fields["events"]) if fields["events"] is not None else None,
    }
    # A known difference stays visible even if another observation channel is
    # absent. Only a complete, well-formed comparison can be CONSISTENT.
    state = "DIVERGENT" if violations else "UNMEASURED" if gaps else "CONSISTENT"
    return _receipt(task_id, state, configuration=config, observed=observed,
                    violations=violations if violations or not gaps else None,
                    observation_gaps=gaps,
                    reason="some execution observations are unavailable" if gaps else None)
