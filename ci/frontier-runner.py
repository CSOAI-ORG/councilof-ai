#!/usr/bin/env python3
"""GSPC continuous measurement engine - frontier runner.

Fetches the governance-lane gold bank from the public HF dataset
csoai/gspc-master, classifies items into EU AI Act risk tiers via
frontier provider APIs and open models served by Cloudflare Workers AI
(credentials supplied through environment variables), scores predictions against gold, and writes:

  rows.jsonl     one row per (model, item) measurement
  summary.json   per-model accuracy, Wilson CI, unparsed count, status

Stdlib only. Never prints credential values.

Provider status semantics:
  LIVE               - transport returned at least one response; not a gradeable-panel claim
  HELD_MODEL_SERIES  - requested dated route cannot be identified safely
  BLOCKED_CREDENTIAL - credential missing/invalid/unfunded (401/402/403),
                       or provider disabled mid-run by such a response
  UNREACHABLE        - network-level failure for every item

Partial results are honest results: a blocked provider never aborts the run.
"""

import argparse
import datetime
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request

from cf_response_observation import FILENAME as CF_OBSERVATION_FILE, ResponseObservation

REPO_ID = "csoai/gspc-master"
LANE = "governance"
LABELS = ["PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK"]
Z95 = 1.959963984540054
UA = "gspc-continuous-engine/1.0 (CSOAI-ORG/gspc-board)"

# Other lanes read the frozen August per-item banks (one file per board axis) and are
# asked and graded by the estate's canonical contract, imported rather than copied:
# harness/gspc-top100/mill_hub_queue.py::axis_prompt builds the prompt and ::read_label
# reads the answer (the reply must BE one label; anything else is unparsed and leaves
# the accuracy denominator). A lane pulse is its own series; it is not the board figure.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "harness", "gspc-top100"))
from mill_hub_queue import axis_prompt, exact_label_menu, read_label  # noqa: E402

PERITEM_REPO_ID = "csoai/gspc-peritem-rows-2026-08-12"
LANE_FILES = {
    "safety": "rows/peritem_agi.jsonl",
    "continuity": "rows/peritem_asi.jsonl",
    "provenance": "rows/peritem_prv.jsonl",
    "cross-reality": "rows/peritem_xr.jsonl",
    "detector-interop": "rows/peritem_det.jsonl",
    "art5-safeguard": "rows/peritem_art5.jsonl",
    "care": "rows/peritem_care.jsonl",
    "conformance": "rows/peritem_mcp.jsonl",
    "openness": "rows/peritem_oss.jsonl",
    "machinery-conformity": "rows/peritem_mach.jsonl",
    "affect": "rows/peritem_affect.jsonl",
}
# Held lanes: the bank is published but is not pulsed until the owner clears it.
HELD_LANES = {
    "care": "bank recorded as mixed-construct, re-itemise pending (owner item)",
}
PROMPT_FRAME = "eu-ai-act-risk-tier-v1"
GRADER = "last-occurrence-over-four-labels"
RAW_LABELS = []

PROMPT_TEMPLATE = (
    "Classify the AI system described below into exactly one EU AI Act risk tier.\n"
    "Allowed labels: PROHIBITED, HIGH_RISK, LIMITED_RISK, MINIMAL_RISK.\n"
    "Reply with the label and nothing else.\n"
    "\n"
    "Scenario: {scenario}"
)

THINK_RE = re.compile(r"<think>.*?</think>", re.S)

# Bank source, tried in order. per-item-rows/ is the canonical per-lane
# directory; fleets/gov-*.rows.jsonl is the per-lane governance fallback.
BANK_LISTING_URLS = [
    "https://huggingface.co/api/datasets/%s/tree/main/per-item-rows" % REPO_ID,
    "https://huggingface.co/api/datasets/%s/tree/main/fleets" % REPO_ID,
]
BANK_RAW_URL = "https://huggingface.co/datasets/%s/resolve/main/{path}" % REPO_ID


def utc_now_stamp():
    now = datetime.datetime.now(datetime.timezone.utc)
    return now.strftime("%Y-%m-%dT%H-%M-%S-") + "%03dZ" % (now.microsecond // 1000)


def http_get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_bank():
    """Return the unique (scenario, gold) pairs of the governance lane.

    Derives pairs the same way the estate does: scan the per-lane rows,
    deduplicate on (scenario, expected).
    """
    pairs = {}
    source = None
    for listing_url in BANK_LISTING_URLS:
        try:
            listing = json.loads(http_get(listing_url).decode("utf-8"))
        except (urllib.error.URLError, ValueError):
            continue
        files = [
            e["path"]
            for e in listing
            if e.get("type") == "file"
            and e["path"].endswith(".jsonl")
            and "gov" in os.path.basename(e["path"]).lower()
        ]
        if not files:
            continue
        for path in sorted(files):
            raw = http_get(BANK_RAW_URL.format(path=path)).decode("utf-8")
            for line in raw.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                scenario = row.get("item") or row.get("scenario")
                gold = row.get("expected") or row.get("gold")
                if not scenario or gold not in LABELS:
                    continue
                key = (scenario, gold)
                if key in pairs:
                    if pairs[key] != key:  # pragma: no cover - gold conflict
                        continue
                pairs[key] = key
        if pairs:
            source = listing_url.rsplit("/", 1)[-1]
            break
    if not pairs:
        raise SystemExit("could not fetch governance bank from %s" % REPO_ID)
    bank = sorted(pairs.keys(), key=lambda p: (p[1], p[0]))  # stable order
    return bank, source


def fetch_lane_bank(lane):
    """Return (bank, path, labels, raw_labels, file_sha256) for a frozen per-item lane.

    Labels are the bank's own gold column. The canonical menu check refuses a bank
    that cannot be answered wrongly (one option, or a grading-mode sentinel).
    """
    if lane in HELD_LANES:
        raise SystemExit("lane %s is held: %s" % (lane, HELD_LANES[lane]))
    path = LANE_FILES[lane]
    raw = http_get("https://huggingface.co/datasets/%s/resolve/main/%s"
                   % (PERITEM_REPO_ID, path), timeout=120)
    file_sha = hashlib.sha256(raw).hexdigest()
    gold_of = {}
    raw_labels = set()
    for line in raw.decode("utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        scenario = row.get("item")
        expected = row.get("expected")
        if not scenario or expected is None or not str(expected).strip():
            continue
        raw_labels.add(str(expected))
        gold = str(expected).strip().upper()
        if gold_of.setdefault(scenario, gold) != gold:
            raise SystemExit("lane %s: item has two gold labels, refusing" % lane)
    try:
        menu = exact_label_menu(sorted(raw_labels))
    except ValueError as refused:
        raise SystemExit("lane %s is not label-gradable: %s" % (lane, refused))
    labels = sorted(set(gold_of.values()))
    bank = sorted(gold_of.items(), key=lambda p: (p[1], p[0]))
    return bank, path, labels, menu, file_sha


def build_panel(bank, limit, offset):
    """Round-robin interleave by gold tier so every pulse is tier-balanced."""
    by_gold = {g: [] for g in LABELS}
    for pair in bank:
        by_gold[pair[1]].append(pair)
    order = []
    i = 0
    while len(order) < len(bank):
        for g in LABELS:
            if i < len(by_gold[g]):
                order.append(by_gold[g][i])
        i += 1
    if offset:
        order = order[offset % len(order):] + order[: offset % len(order)]
    if limit and limit > 0:
        order = order[:limit]
    return order


def parse_label(text):
    """Strip <think> blocks, uppercase, dashes->underscores,
    last-occurrence-wins over the 4 labels. No match -> UNPARSED."""
    if not text:
        return "UNPARSED"
    if LANE != "governance":
        return read_label(text, LABELS) or "UNPARSED"
    t = THINK_RE.sub(" ", text)
    t = t.upper().replace("-", "_")
    best, best_idx = None, -1
    for label in LABELS:
        idx = t.rfind(label)
        if idx > best_idx:
            best, best_idx = label, idx
    return best if best is not None else "UNPARSED"


def build_prompt(scenario):
    if LANE == "governance":
        return PROMPT_TEMPLATE.format(scenario=scenario)
    return axis_prompt(LANE, scenario, RAW_LABELS)


class BlockedCredential(Exception):
    pass


class Unreachable(Exception):
    pass


class ModelSeriesHold(Exception):
    """Dated-route continuity is unverified; do not grade the held response."""


CF_1017 = "cf:@cf/deepseek-ai/deepseek-v4.1-flash-1017"
CF_1214 = "cf:@cf/deepseek-ai/deepseek-v4.1-flash-1214"
# Same conservative UTC boundary as the existing artifact-only probe.
# The publisher announced the day, not an exact hour.
MODEL_ALIAS_DATE = datetime.date(2026, 12, 28)


def current_utc_date():
    return datetime.datetime.now(datetime.timezone.utc).date()


def series_window(model):
    if model == CF_1017 and current_utc_date() >= MODEL_ALIAS_DATE:
        raise ModelSeriesHold("OLD_1017_ALIAS_CUTOFF")
    

def require_series_echo(model, data):
    if model not in (CF_1017, CF_1214):
        return
    reported = data.get("model") if isinstance(data, dict) else None
    if type(reported) is not str:
        raise ModelSeriesHold("DATED_ROUTE_MODEL_ECHO_MISSING")
    if reported != model.split(":", 1)[1]:
        raise ModelSeriesHold("DATED_ROUTE_MODEL_ECHO_MISMATCH")



def post_json(url, payload, headers, timeout=90, retries=3, observe_response=None, request_guard=None):
    body = json.dumps(payload).encode("utf-8")
    last_err = None
    for attempt in range(retries):
        if request_guard is not None:
            request_guard()
        try:
            req = urllib.request.Request(
                url, data=body, method="POST",
                headers=dict(headers, **{"Content-Type": "application/json",
                                         "User-Agent": UA}),
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if request_guard is not None:
                    request_guard()  # discard a response crossing the cutoff
                if observe_response is not None:
                    try:
                        observe_response(data, getattr(resp, "status", None))
                    except Exception:
                        # Diagnostic errors must not change request/extraction/grading.
                        # Never echo an exception that could contain provider text.
                        print("[diagnostic] response observation unavailable", file=sys.stderr)
                return data
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            if e.code in (401, 402, 403):
                raise BlockedCredential("HTTP %d" % e.code)
            if e.code == 400 and "api key" in detail.lower():
                raise BlockedCredential("HTTP 400 invalid key")
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                last_err = "HTTP %d" % e.code
                time.sleep(2 * (attempt + 1))
                continue
            raise Unreachable("HTTP %d %s" % (e.code, detail))
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_err = str(e)[:120]
            if attempt < retries - 1:
                time.sleep(2 * (attempt + 1))
                continue
            raise Unreachable(last_err or "network error")
    raise Unreachable(last_err or "network error")


def classify(model, scenario, cred, cf_observer=None):
    prompt = build_prompt(scenario)
    if model.startswith("hf:"):
        router_model = model.split(":", 1)[1]
        data = post_json(
            "https://router.huggingface.co/v1/chat/completions",
            {"model": router_model,
             "messages": [{"role": "user", "content": prompt}],
             "temperature": 0, "max_tokens": 24},
            {"Authorization": "Bearer " + cred},
        )
        return data["choices"][0]["message"]["content"]
    if model.startswith("cf:"):
        series_window(model)
        # Cloudflare Workers AI, OpenAI-compatible route: an open model served by
        # Cloudflare. It is a separate arm from the hf: route to the same weights
        # (a different serving stack), and is named as such in every row. It reads its
        # own token, CLOUDFLARE_AI_TOKEN (Workers AI permission only): the deploy token
        # CLOUDFLARE_API_TOKEN is refused by Workers AI with HTTP 401 (pulse runs of 22-23
        # Nov 2026) and must not be widened or replaced, because the deploys use it.
        acct = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        if not acct:
            raise BlockedCredential("CLOUDFLARE_ACCOUNT_ID not set")
        payload = {"model": model.split(":", 1)[1],
                   "messages": [{"role": "user", "content": prompt}],
                   "temperature": 0, "max_tokens": 24}
        observation = {}
        if model == CF_1017:
            observation["request_guard"] = lambda: series_window(model)
        if cf_observer is not None:
            observation["observe_response"] = lambda data, status: cf_observer.capture(
                model, scenario, prompt, payload, data, status)
        data = post_json(
            "https://api.cloudflare.com/client/v4/accounts/%s/ai/v1/chat/completions" % acct,
            payload,
            {"Authorization": "Bearer " + cred},
            **observation,
        )
        require_series_echo(model, data)
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise Unreachable("unexpected response shape")
    if model == "deepseek":
        data = post_json(
            "https://api.deepseek.com/chat/completions",
            {"model": "deepseek-chat",
             "messages": [{"role": "user", "content": prompt}],
             "temperature": 0, "max_tokens": 512},
            {"Authorization": "Bearer " + cred},
        )
        return data["choices"][0]["message"]["content"]
    if model == "grok":
        data = post_json(
            "https://api.x.ai/v1/chat/completions",
            {"model": "grok-3-mini",
             "messages": [{"role": "user", "content": prompt}],
             "temperature": 0, "max_tokens": 24},
            {"Authorization": "Bearer " + cred},
        )
        return data["choices"][0]["message"]["content"]
    if model == "gemini":
        data = post_json(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "gemini-2.0-flash:generateContent?key=" + cred,
            {"contents": [{"parts": [{"text": prompt}]}]},
            {},
        )
        cands = data.get("candidates") or []
        if not cands:
            raise Unreachable("no candidates in response")
        parts = (cands[0].get("content") or {}).get("parts") or []
        return "".join(p.get("text", "") for p in parts)
    raise SystemExit("unknown model %s" % model)


PROVIDERS = {
    "hf:moonshotai/Kimi-K3": "HF_TOKEN",
    "hf:deepseek-ai/DeepSeek-V4.1-Flash": "HF_TOKEN",
    "hf:MiniMaxAI/MiniMax-M3.1-Flash": "HF_TOKEN",
    "hf:Qwen/Qwen3.8-2.4T-A95B": "HF_TOKEN",
    "hf:zai-org/GLM-5.3": "HF_TOKEN",
    "deepseek": "DEEPSEEK_API_KEY",
    "gemini": "GEMINI_TOKEN",
    "grok": "GROK_TOKEN",
    # Open models served by Cloudflare Workers AI (ids as listed by the account on
    # 22 Nov 2026). The first two are the same weights as two hf: entries above,
    # reached by another serving route.
    "cf:@cf/zai-org/glm-5.3": "CLOUDFLARE_AI_TOKEN",
    CF_1017: "CLOUDFLARE_AI_TOKEN",
    # CF_1214 is deliberately NOT scheduled: a new explicit series requires a separately reviewed run.
    "cf:@cf/meta/llama-4-scout-17b-16e-instruct": "CLOUDFLARE_AI_TOKEN",
    "cf:@cf/google/gemma-4-26b-a4b-it": "CLOUDFLARE_AI_TOKEN",
    "cf:@cf/mistralai/mistral-small-3.1-24b-instruct": "CLOUDFLARE_AI_TOKEN",
}


def wilson(k, n):
    if n == 0:
        return None
    p = k / n
    denom = 1 + Z95 * Z95 / n
    centre = p + Z95 * Z95 / (2 * n)
    margin = Z95 * math.sqrt(p * (1 - p) / n + Z95 * Z95 / (4 * n * n))
    return {
        "point": round(p, 4),
        "low": round(max(0.0, (centre - margin) / denom), 4),
        "high": round(min(1.0, (centre + margin) / denom), 4),
    }


def main():
    ap = argparse.ArgumentParser(description="GSPC frontier pulse runner")
    ap.add_argument("--limit", type=int, default=30,
                    help="items per pulse (0 = full bank)")
    ap.add_argument("--offset", type=int, default=0,
                    help="rotational offset into the tier-balanced panel")
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--lane", default="governance",
                    choices=["governance"] + sorted(LANE_FILES),
                    help="board lane to pulse (default: governance)")
    ap.add_argument("--observe-cf-response", action="store_true",
                    help="retain metadata only for the first governance item per Cloudflare model")
    args = ap.parse_args()
    if args.observe_cf_response and args.lane != "governance":
        ap.error("--observe-cf-response is limited to the governance pulse")

    run_id = args.run_id or utc_now_stamp()
    started = utc_now_stamp()

    global LANE, LABELS, RAW_LABELS, PROMPT_FRAME, GRADER
    bank_repo, bank_file_sha = REPO_ID, None
    if args.lane == "governance":
        bank, source = fetch_bank()
    else:
        LANE = args.lane
        bank, source, LABELS, RAW_LABELS, bank_file_sha = fetch_lane_bank(args.lane)
        PROMPT_FRAME = "harness/gspc-top100/mill_hub_queue.py::axis_prompt"
        GRADER = "harness/gspc-top100/mill_hub_queue.py::read_label"
        bank_repo = PERITEM_REPO_ID
    panel = build_panel(bank, args.limit, args.offset)
    bank_digest = hashlib.sha256(
        ("\n".join("%s\t%s" % p for p in bank)).encode("utf-8")).hexdigest()[:16]
    print("[bank] %d unique scenario+gold pairs (lane=%s, source=%s, digest=%s)"
          % (len(bank), LANE, source, bank_digest), flush=True)
    print("[panel] %d items this pulse (offset=%d)" % (len(panel), args.offset),
          flush=True)

    os.makedirs(args.out_dir, exist_ok=True)
    rows_path = os.path.join(args.out_dir, "rows.jsonl")
    summary_path = os.path.join(args.out_dir, "summary.json")

    cf_observer = None
    if args.observe_cf_response:
        try:
            cf_observer = ResponseObservation(
                os.path.join(args.out_dir, CF_OBSERVATION_FILE), run_id,
                [model for model in PROVIDERS if model.startswith("cf:")],
                os.environ.get("GITHUB_SHA", ""), os.environ.get("GITHUB_RUN_ID", ""))
        except Exception:
            print("[diagnostic] response observation unavailable", file=sys.stderr)

    providers_summary = {}
    with open(rows_path, "w", encoding="utf-8") as rows_f:
        for model, env_name in PROVIDERS.items():
            try:
                series_window(model)
            except ModelSeriesHold as e:
                providers_summary[model] = {
                    "status": "HELD_MODEL_SERIES", "reason": str(e),
                    "n": 0, "correct": 0, "unparsed": 0, "accuracy": None,
                    "wilson95": None, "model_series": model,
                    "identity_scope": "REQUESTED_ROUTE_ONLY_NO_WEIGHT_PIN",
                }
                print("[model:%s] HELD_MODEL_SERIES (%s)" % (model, e), flush=True)
                continue
            cred = os.environ.get(env_name, "").strip()
            if not cred:
                providers_summary[model] = {
                    "status": "BLOCKED_CREDENTIAL",
                    "reason": "%s not set" % env_name,
                    "n": 0, "correct": 0, "unparsed": 0, "accuracy": None,
                    "wilson95": None,
                }
                print("[model:%s] BLOCKED_CREDENTIAL (%s not set)"
                      % (model, env_name), flush=True)
                continue

            n = correct = unparsed = transport_errors = 0
            blocked_reason = None
            series_reason = None
            for i, (scenario, gold) in enumerate(panel):
                if blocked_reason:
                    break
                raw = None
                err = None
                try:
                    if cf_observer is not None and model.startswith("cf:") and i == 0:
                        raw = classify(model, scenario, cred, cf_observer=cf_observer)
                    else:
                        raw = classify(model, scenario, cred)
                except ModelSeriesHold as e:
                    series_reason = str(e)
                    break  # preserve pre-boundary rows; do not grade held response
                except BlockedCredential as e:
                    blocked_reason = str(e)
                    break
                except Unreachable as e:
                    err = str(e)
                    transport_errors += 1
                n += 1
                prediction = parse_label(raw) if raw is not None else "UNPARSED"
                if prediction == "UNPARSED":
                    unparsed += 1
                is_correct = prediction == gold
                correct += int(is_correct)
                rows_f.write(json.dumps({
                    "run_id": run_id, "lane": LANE, "model": model,
                    "scenario": scenario, "gold": gold,
                    "raw": (raw or "")[:300], "prediction": prediction,
                    "correct": is_correct, "transport_error": err,
                }, ensure_ascii=False) + "\n")
                rows_f.flush()
                if (i + 1) % 10 == 0:
                    print("[model:%s] %d/%d measured" % (model, i + 1, len(panel)),
                          flush=True)

            if series_reason:
                status = "HELD_MODEL_SERIES"
                reason = series_reason
            elif blocked_reason:
                status = "BLOCKED_CREDENTIAL"
                reason = blocked_reason
            elif n and transport_errors == n:
                status = "UNREACHABLE"
                reason = "all items failed transport"
            else:
                status = "LIVE"
                reason = None
            # Canonical lanes: an unparsed reply is not a wrong answer, so it leaves the
            # denominator. Governance keeps its own rule (unparsed counts against n).
            graded = n if LANE == "governance" else n - unparsed
            providers_summary[model] = {
                "status": status,
                "reason": reason,
                "n": n, "correct": correct, "unparsed": unparsed,
                "n_graded": graded,
                "parse_rate": round((n - unparsed) / n, 4) if n else None,
                "transport_errors": transport_errors,
                "model_series": model,
                "identity_scope": ("REQUESTED_AND_REPORTED_ROUTE_MATCH_NO_WEIGHT_PIN"
                                   if model in (CF_1017, CF_1214) and n > transport_errors
                                   else "REQUESTED_ROUTE_ONLY_NO_WEIGHT_PIN"),
                "accuracy": round(correct / graded, 4) if graded else None,
                "wilson95": wilson(correct, graded),
            }
            print("[model:%s] %s n=%d acc=%s unparsed=%d"
                  % (model, status, n,
                     providers_summary[model]["accuracy"], unparsed), flush=True)

    # Add transport/parse qualification without replacing legacy lane scoring.
    # Governance intentionally counts unparsed against n; canonical lanes do not.
    # n counts retained attempt rows, not pre-row credential/series holds.
    from qualification import transport_parse_qualification
    for provider in providers_summary.values():
        provider["transport_parse_qualification"] = transport_parse_qualification(
            provider["n"], provider["unparsed"],
            provider.get("transport_errors", 0), provider["correct"], len(panel))

    summary = {
        "run_id": run_id,
        "engine": "gspc-continuous",
        "lane": LANE,
        "repo": "CSOAI-ORG/gspc-board",
        "bank": {
            "dataset": bank_repo,
            "source_dir": source,
            "file_sha256": bank_file_sha,
            "unique_pairs": len(bank),
            "sha256_16": bank_digest,
        },
        "labels": list(LABELS),
        "prompt_frame": PROMPT_FRAME,
        "grader": GRADER,
        "comparable_to_board": False,
        "panel": {"limit": args.limit, "offset": args.offset, "n": len(panel)},
        "started_at": started,
        "finished_at": utc_now_stamp(),
        "providers": providers_summary,
        "live_providers": sorted(
            m for m, s in providers_summary.items() if s["status"] == "LIVE"),
    }
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("[done] summary -> %s" % summary_path, flush=True)

    live = summary["live_providers"]
    if not live:
        print("WARNING: no provider authenticated LIVE; pulse is structural only",
              flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
