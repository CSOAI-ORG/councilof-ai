"""Opt-in, metadata-only observation of an existing Cloudflare response.

This module never sends requests, grades answers, or copies provider text.
Lengths are Unicode code points for strings and item/key counts for arrays/objects.
"""

import hashlib
import json
import math
import re

SCHEMA = "cf-response-observation-v1"
FILENAME = SCHEMA + ".jsonl"
MISSING = object()
MAX_COUNTER = (1 << 53) - 1
FINISH_REASONS = frozenset(("stop", "length", "tool_calls", "content_filter", "function_call"))
REASONING_EFFORTS = frozenset(("none", "minimal", "low", "medium", "high", "max"))


def shape(value=MISSING):
    """Return only presence, a closed type name, and a size where defined."""
    names = {type(None): "null", bool: "boolean", int: "number", float: "number",
             str: "string", list: "array", dict: "object"}
    result = {"present": value is not MISSING,
              "type": "missing" if value is MISSING else names.get(type(value), "invalid")}
    if type(value) in (str, list, dict):
        result["length"] = len(value)
    return result


def field(obj, key):
    return obj.get(key, MISSING) if type(obj) is dict else MISSING


def counter(value=MISSING):
    result = shape(value)
    result["value"] = value if type(value) is int and 0 <= value <= MAX_COUNTER else None
    return result


def known_string(value, allowed):
    result = shape(value)
    result["value"] = value if type(value) is str and value in allowed else None
    return result


def temperature(value):
    result = shape(value)
    result["value"] = (value if type(value) in (int, float)
                       and 0 <= value <= 2 and math.isfinite(value) else None)
    return result


def validated(value, pattern):
    return value if type(value) is str and re.fullmatch(pattern, value) else None


def describe_response(data, status, requested_model, payload):
    """Project untrusted JSON onto a closed metadata allowlist."""
    choices = field(data, "choices")
    first = choices[0] if type(choices) is list and choices else MISSING
    message = field(first, "message")
    reported = field(data, "model")
    reported_meta = shape(reported)
    reported_meta["matches_request"] = (reported == requested_model
                                        if type(reported) is str else None)
    # Never emit an arbitrary provider-returned identifier, even if it looks valid.
    reported_meta["value"] = requested_model if reported_meta["matches_request"] else None
    usage = field(data, "usage")
    details = field(usage, "completion_tokens_details")
    tool_calls = field(message, "tool_calls")
    template = field(payload, "chat_template_kwargs")
    thinking = field(template, "enable_thinking")
    return {
        "http_status": status if type(status) is int and 100 <= status <= 599 else None,
        "request": {
            "temperature": temperature(field(payload, "temperature")),
            "max_tokens": counter(field(payload, "max_tokens")),
            "max_completion_tokens": counter(field(payload, "max_completion_tokens")),
            "reasoning_effort": known_string(field(payload, "reasoning_effort"), REASONING_EFFORTS),
            "enable_thinking": dict(shape(thinking), value=thinking if type(thinking) is bool else None),
            "response_format": shape(field(payload, "response_format")),
        },
        "response": {
            "envelope": shape(data),
            "reported_model": reported_meta,
            "choices": shape(choices),
            "first_choice": shape(first),
            "finish_reason": known_string(field(first, "finish_reason"), FINISH_REASONS),
            "message": shape(message),
            "content": shape(field(message, "content")),
            "reasoning": shape(field(message, "reasoning")),
            "reasoning_content": shape(field(message, "reasoning_content")),
            "refusal": shape(field(message, "refusal")),
            "tool_calls": shape(tool_calls),
            "tool_call_count": len(tool_calls) if type(tool_calls) is list else None,
            "usage": {
                "shape": shape(usage),
                "prompt_tokens": counter(field(usage, "prompt_tokens")),
                "completion_tokens": counter(field(usage, "completion_tokens")),
                "total_tokens": counter(field(usage, "total_tokens")),
                "reasoning_tokens": counter(field(details, "reasoning_tokens")),
            },
        },
    }


class ResponseObservation:
    """At most one response for each configured model, separate from measurement files."""

    def __init__(self, path, run_id, allowed_models, source_sha="", workflow_run_id=""):
        self.path = path
        self.allowed_models = frozenset(allowed_models)
        self.seen = set()
        self.binding = {
            "run_id": validated(run_id, r"\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-\d{3}Z"),
            "source_sha": validated(source_sha, r"[0-9a-f]{40}"),
            "workflow_run_id": validated(workflow_run_id, r"[0-9]{1,20}"),
            "lane": "governance", "panel_index": 0,
        }
        # A reused output folder must not mix observations from separate runs.
        with open(self.path, "w", encoding="utf-8"):
            pass

    def capture(self, model, scenario, prompt, payload, data, status):
        if model not in self.allowed_models or model in self.seen:
            return
        self.seen.add(model)
        binding = dict(self.binding, requested_model=model,
                       scenario_sha256=hashlib.sha256(scenario.encode("utf-8")).hexdigest(),
                       prompt_sha256=hashlib.sha256(prompt.encode("utf-8")).hexdigest())
        record = dict(describe_response(data, status, model.split(":", 1)[1], payload),
                      schema=SCHEMA, binding=binding)
        encoded = json.dumps(record, sort_keys=True, allow_nan=False) + "\n"
        with open(self.path, "a", encoding="utf-8") as stream:
            stream.write(encoded)
