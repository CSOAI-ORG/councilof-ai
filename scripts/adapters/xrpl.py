"""xrpl.fi identity-verified issued assets — locked 16, never a silent expand.

Coverage of public XRPL instruments. Not a mill. Not 377. Not clients.
Missing issuer address this hour → UNMEASURED[] on that card, not omitted.
Represented TVL is a sidecar (publisher-health), never a grade on a leaf.
AAULF / TBILL are watchlist extras only.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

METRICS_URL = "https://xrpl.fi/api/metrics"
UA = "csoai-public-root-writer/0 (+https://councilof.ai/root.json; Mozilla/5.0)"

# Locked 16 from sheet 07. Do not silently expand.
LOCKED_16: list[dict[str, str]] = [
    {"symbol": "RLUSD", "issuer_address": "rMxCKbEDwqr76QuheSUMdEGf4B9xJ8m5De"},
    {"symbol": "OUSG", "issuer_address": "rHuiXXjHLpMP8ZE9sSQU5aADQVWDwv6h5p"},
    {"symbol": "USDB", "issuer_address": "rB3y9EPnq1ZrZP3aXgfyfdXQThzdXMrLMc"},
    {"symbol": "BBRL", "issuer_address": "rH5CJsqvNqZGxrMyGaqLEoMWRYcVTAPZMt"},
    {"symbol": "EURCV", "issuer_address": "rUNaS5sqRuxZz6V7rBGhoSaZiVYA3ut4UL"},
    {"symbol": "USD.bs", "issuer_address": "rvYAfWj5gh67oV6fW32ZzP3Aw4Eubs59B"},
    {"symbol": "EUR.bs", "issuer_address": "rvYAfWj5gh67oV6fW32ZzP3Aw4Eubs59B"},
    {"symbol": "USD.gh", "issuer_address": "rhub8VRN55s94qWKDv6jmDy1pUykJzF3wq"},
    {"symbol": "USDC", "issuer_address": "rGm7WCVp9gb4jZHWTEtGUr4dd74z2XuWhE"},
    {"symbol": "EUR.gh", "issuer_address": "rhub8VRN55s94qWKDv6jmDy1pUykJzF3wq"},
    {"symbol": "EURQ", "issuer_address": "rDk1xiArDMjDqnrR2yWypwQAKg4mKnQYvs"},
    {"symbol": "USDQ", "issuer_address": "rDk1xiArDMjDqnrR2yWypwQAKg4mKnQYvs"},
    {"symbol": "EURØP", "issuer_address": "rMkEuRii9w9uBMQDnWV5AA43gvYZR9JxVK"},
    {"symbol": "XAU.gh", "issuer_address": "rcoef87SYMJ58NAFx7fNM5frVknmvHsvJ"},
    {"symbol": "GBP.gh", "issuer_address": "r4GN9eEoz9K4BhMQXe4H1eYNtvtkwGdt8g"},
    {"symbol": "PSC", "issuer_address": "rwekfW4MiS5yZjXASRBDzzPPWYKuHvKP7E"},
]

# Watchlist extras — NOT in the 16. toml failures this hour.
WATCHLIST: list[dict[str, Any]] = [
    {
        "symbol": "AAULF",
        "issuer": "Archax",
        "issuer_address": "rKCu4CucpepQ6N89c8T5GuX2jkxzCST18Q",
        "toml": 403,
        "in_locked_16": False,
        "note": "watchlist extra; not a silent expand of the 16",
    },
    {
        "symbol": "TBILL",
        "issuer_address": "rJNE2NNz83GJYtWVLwMvchDWEon3huWnFn",
        "toml": 404,
        "in_locked_16": False,
        "note": "watchlist extra; not a silent expand of the 16",
    },
]

LOCKED_SYMBOLS = [row["symbol"] for row in LOCKED_16]


def _get(url: str, timeout: int = 20) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read()
    except urllib.error.HTTPError as e:
        return int(e.code), e.read() if e.fp else b""
    except Exception as e:
        return 0, str(e).encode("utf-8")


def fetch_metrics(*, on_response: Callable[[int, bytes], None] | None = None) -> dict[str, Any]:
    code, raw = _get(METRICS_URL)
    # Capture before decoding: malformed/error responses are evidence too. This
    # hook does not refetch, normalise, publish, or change the source's dates.
    if on_response is not None:
        on_response(code, raw)
    if code != 200:
        return {
            "ok": False,
            "http": code,
            "unmeasured": ["xrpl.fi/api/metrics"],
            "assets": [],
            "assetCount": None,
            "updatedAt": None,
            "totalTvl": None,
        }
    data = json.loads(raw.decode("utf-8"))
    data["ok"] = True
    data["http"] = 200
    return data


def _match(asset: dict[str, Any], symbol: str, issuer_address: str) -> bool:
    sym = asset.get("symbol") or asset.get("currency") or ""
    addr = asset.get("issuerAddress") or asset.get("issuer_address") or ""
    return sym == symbol and (not issuer_address or addr == issuer_address)


def _private_capture_directory(directory: Path) -> int:
    """Require a new directory outside checkouts; restrict modes, never overwrite.

    Modes cannot establish that a caller's destination is not served or synced
    by another process. The caller must choose a non-served, non-synced location.
    """
    directory = Path(directory).resolve()
    repo = Path(__file__).resolve().parents[2]
    if directory == repo or repo in directory.parents:
        raise ValueError("XRPL metrics captures must be outside the repository")
    if any((parent / ".git").exists() for parent in (directory, *directory.parents)):
        raise ValueError("XRPL metrics captures must be outside every Git checkout")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent_fd = os.open(directory.anchor, flags)
    try:
        # O_NOFOLLOW on a full path protects only its final component. Walk
        # each parent from the filesystem root so an ancestor symlink swap
        # between validation and opening cannot redirect the capture.
        for component in directory.parent.parts[1:]:
            next_fd = os.open(component, flags, dir_fd=parent_fd)
            os.close(parent_fd)
            parent_fd = next_fd
        try:
            os.mkdir(directory.name, mode=0o700, dir_fd=parent_fd)
        except FileExistsError:
            raise ValueError("XRPL metrics capture directory already exists; refusing overwrite") from None
        # Pin the new directory before any fetch. Subsequent file writes use
        # this descriptor, never the pathname, which might be replaced later.
        return os.open(directory.name, flags, dir_fd=parent_fd)
    finally:
        os.close(parent_fd)


def _capture_bytes(directory_fd: int, name: str, data: bytes) -> None:
    # Relative opens bind every file to the same pinned directory. O_EXCL and
    # O_NOFOLLOW refuse a pre-existing file or symlink, including collisions.
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(name, flags, 0o600, dir_fd=directory_fd), "wb") as stream:
        stream.write(data)


def _capture_json(directory_fd: int, name: str, data: Any) -> bytes:
    raw = (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    _capture_bytes(directory_fd, name, raw)
    return raw


def collect(*, capture_dir: Path | None = None) -> dict[str, Any]:
    """Optionally retain local inputs with restricted filesystem modes.

    Default public output is unchanged. This code does not upload or add files
    to a checkout. The caller must use a non-served, non-synced location; modes
    alone cannot establish that boundary. Rights, retention and privacy review
    remain prerequisites for later publication. A local hash binds captured
    bytes, not source authenticity or per-asset observation time.
    """
    if capture_dir is None:
        return _project_metrics(fetch_metrics())
    capture_fd = _private_capture_directory(capture_dir)
    capture: dict[str, Any] = {}

    def retain_response(code: int, raw: bytes) -> None:
        received_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        _capture_bytes(capture_fd, "response.body", raw)
        capture.update({
            "source_url": METRICS_URL,
            "received_at": received_at,
            "http_status": code,
            "body_kind": "http_response_body" if code else "transport_diagnostic",
            "body_file": "response.body",
            "body_sha256": hashlib.sha256(raw).hexdigest(),
            "body_bytes": len(raw),
            "body_scope": "exact bytes returned by the fetch; no decoding or reserialization",
            "publication_state": "NOT_PUBLISHED_BY_CAPTURE",
            "access_scope": "restricted filesystem modes only; caller must choose a non-served, non-synced location",
            "authenticity_state": "UNATTESTED_LOCAL_CAPTURE",
        })
        _capture_json(capture_fd, "capture.json", capture)

    try:
        metrics = fetch_metrics(on_response=retain_response)
        out = _project_metrics(metrics)
        output_raw = _capture_json(capture_fd, "adapter-output.json", out)
        _capture_json(capture_fd, "projection.json", {
            "body_sha256": capture["body_sha256"],
            "adapter_output_file": "adapter-output.json",
            "adapter_output_sha256": hashlib.sha256(output_raw).hexdigest(),
            "metrics_ok": bool(metrics.get("ok")),
            "source_updated_at": metrics.get("updatedAt"),
            "source_time_scope": "feed-wide; not an individual asset measurement time",
            "per_asset_measurement_time": "NOT_ESTABLISHED",
            "binding_scope": "adapter leaf inputs and sidecar only; not a signed card or published root",
            "capture_scope": "xrpl.asset.state fetch only; the separate xrpl_state_matrix fetch is not captured here",
        })
        return out
    finally:
        os.close(capture_fd)


def _project_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    assets = metrics.get("assets") or []
    as_of = metrics.get("updatedAt")
    leaves: list[dict[str, Any]] = []
    for locked in LOCKED_16:
        symbol = locked["symbol"]
        want_addr = locked["issuer_address"]
        hit = next((a for a in assets if _match(a, symbol, want_addr)), None)
        if hit is None:
            hit = next((a for a in assets if (a.get("symbol") or a.get("currency")) == symbol), None)
        unmeasured: list[str] = []
        issuer_address = want_addr
        if hit is None:
            unmeasured.extend(["xrpl.fi_row", "holders", "supply", "verified_via"])
            payload = {
                "asset_class": None,
                "holders": None,
                "issuer": None,
                "issuer_address": issuer_address or None,
                "kind": "distributed",
                "source": "xrpl.fi/api/metrics",
                "supply": None,
                "symbol": symbol,
                "verified_domain": None,
                "verified_via": None,
            }
            if not issuer_address:
                unmeasured.append("issuer_address")
                payload["issuer_address"] = None
        else:
            issuer_address = hit.get("issuerAddress") or want_addr
            if not issuer_address:
                unmeasured.append("issuer_address")
            via = hit.get("verifiedVia")
            domain = hit.get("verifiedDomain")
            if via != "Bidirectional domain match":
                unmeasured.append("strict_two_way_toml")
            payload = {
                "asset_class": hit.get("assetClass"),
                "holders": hit.get("holders"),
                "issuer": hit.get("issuer"),
                "issuer_address": issuer_address or None,
                "kind": "distributed",
                "source": "xrpl.fi/api/metrics",
                "supply": hit.get("supply"),
                "symbol": symbol,
                "verified_domain": domain,
                "verified_via": via,
            }
            for field in ("holders", "supply", "issuer", "asset_class"):
                if payload.get(field) is None:
                    unmeasured.append(field)
        leaves.append(
            {
                "surface": "xrpl.asset.state",
                "subject": f"XRPL {symbol} public state",
                "as_of": as_of,
                "source_urls": [METRICS_URL],
                "payload": payload,
                "unmeasured": unmeasured,
                "tags": [
                    "reg.tag:public-ledger",
                    "framework:xrpl",
                    "jurisdiction:permissionless",
                ],
            }
        )
    tvl = metrics.get("totalTvl")
    out = {
        "leaves": leaves,
        "sidecar": {
            "xrpl_fi_assetCount": metrics.get("assetCount"),
            "xrpl_fi_updatedAt": metrics.get("updatedAt") or as_of,
            "xrpl_asset_count_attempted": 16,
            "represented_tvl": {
                "usd": tvl,
                "source": METRICS_URL,
                "note": "xrpl.fi totalTvl quote. Represented TVL is separate from the 16 leaves. Not a CSOAI grade. Not MEASURED.",
            },
            "watchlist": WATCHLIST,
            "metrics_ok": bool(metrics.get("ok")),
            "metrics_http": metrics.get("http"),
        },
    }
    return out
