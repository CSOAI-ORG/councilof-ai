"""Build a model request without forwarding endpoint credentials."""

from __future__ import annotations

import json
import os
from urllib.parse import urlsplit
from urllib.request import Request


def completion_request(url: str, payload: dict, user_agent: str) -> Request:
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": user_agent},
        method="POST",
    )
    key = os.environ.get("GSPC_RUN_BENCH_API_KEY")
    endpoint = urlsplit(url)
    if not key and endpoint.scheme == "https" and endpoint.netloc.lower() in {
        "api.openai.com", "api.openai.com:443",
    }:
        key = os.environ.get("OPENAI_API_KEY")
    if key:
        request.add_unredirected_header("Authorization", f"Bearer {key}")
    return request
