#!/usr/bin/env python3
"""Derive the Hugging Face org card, the ONE living Space card, and any csoai/* dataset card
from GET /api/gspc and the repository's own file tree. Nothing numeric is typed here.

    python3 scripts/hf/hf-org-card.py                      # derive the live-board block, write to --out (dry)
    python3 scripts/hf/hf-org-card.py --push               # also `hf upload` the two Space READMEs
    python3 scripts/hf/hf-org-card.py --check              # score every csoai/* card on the 16-point rubric
    python3 scripts/hf/hf-org-card.py --check --public     # public repos only (what a stranger can see)
    python3 scripts/hf/hf-org-card.py --dataset-board      # local viewer preview; HF publication is owned by gspc-spray
    python3 scripts/hf/hf-org-card.py --hubcard csoai/x402-bazaar-census [...]   # refresh the 16-point block on a dataset

Two idempotent blocks, each replaced between its own markers and never appended twice:
    <!-- csoai-live-board --> … <!-- /csoai-live-board -->   the live-derived axis table (Spaces + board datasets)
    <!-- csoai-hubcard-v2 --> … <!-- /csoai-hubcard-v2 -->   the 16-point rubric block (every card)

The ONE living Space rule: this script never creates a Space or a repo. The viewer rule: a
dataset's `configs:` name ONE file format; when there is nothing to view the card says
`viewer: false` instead of leaving the viewer to error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

API = "https://councilof.ai/api/gspc"
MCP = "https://councilof.ai/mcp"
MCP_PROTOCOL = "2026-07-28"
ORG = "csoai"
TARGETS = {"README": "space", "gspc-board": "space"}
BOARD_DATASET = f"{ORG}/gspc-board"
OPEN, CLOSE = "<!-- csoai-live-board -->", "<!-- /csoai-live-board -->"
HUB_OPEN, HUB_CLOSE = "<!-- csoai-hubcard-v2 -->", "<!-- /csoai-hubcard-v2 -->"
# One line per bank card that names the ONE board row this bank stands behind. Spliced before the
# hubcard block under its own markers, so a hand edit and a producer run land the same bytes and
# neither appends twice. scripts/hf/hf_live_row.py (run on the pod) uses this same function.
LIVE_ROW_OPEN, LIVE_ROW_CLOSE = "<!-- csoai-live-row -->", "<!-- /csoai-live-row -->"
DOI = "10.5281/zenodo.21991104"
SNAPSHOT_DOI = "10.5281/zenodo.22293341"
# 29 Sep 2026: Zenodo blocked the account holding these deposits; every record answers HTTP 410.
# The DOIs stay as identifiers; no card links them as available. The cards on the Hub were
# relabelled with exactly these strings, so a producer run and the hand pass land the same bytes.
ZENODO_NOTICE = "Zenodo record unavailable since 29 Sep 2026: account blocked by Zenodo; no appeal on record (live status: https://councilof.ai/interop/zenodo-status.json)."
METHODOLOGY_LIVE = "https://councilof.ai/methodology/"
BOARD_DATASET_URL = "https://huggingface.co/datasets/csoai/gspc-board"
DOI_TEXT = f"{DOI} ({ZENODO_NOTICE} Live methodology page (not the deposit's bytes): <{METHODOLOGY_LIVE}>)"
SNAPSHOT_TEXT = f"{SNAPSHOT_DOI} ({ZENODO_NOTICE} Live board dataset (not the deposit's bytes): <{BOARD_DATASET_URL}>)"
LINKS = {
    "Live board (authority)": API,
    "Verify a card, free": "https://councilof.ai/gspc-verify",
    "Signed Merkle root": "https://councilof.ai/root.json",
    "DID document (did:web:csoai.org)": "https://csoai.org/.well-known/did.json",
    "How to verify by hand": "https://councilof.ai/signed/HOW-TO-VERIFY.md",
    "A2A agent card": "https://councilof.ai/.well-known/agent-card.json",
    "AG-UI stream (living board as events)": "https://councilof.ai/api/agui/gspc-state",
    "Council OS (the board, for people)": "https://councilof.ai/dashboard",
}
# A stale string counts only in a sentence with no negation: "never print 2410 measured" is a guardrail.
STALE = [r"13 measured of 14", r"mint after final name", r"14-slot", r"14 slot", r"2410 measured", r"22·15·7",
         r"22·22·0", r"22 axes measured", r"22 axis · 22 measured", r"A100 COLD", r"no axis mine on ZeroGPU", r"Hub cite = live GET only"]
NEGATION = re.compile(r"\b(never|not|no|nothing|superseded|retired|earlier|history|was|were|old|stale)\b", re.I)
FILLER_TAGS = ["council-of-ai", "measurement", "transparency", "ai-governance", "responsible-ai", "evaluation"]
DATA_EXT = (".parquet", ".jsonl", ".csv")

# The 14 frozen predicate/behaviour banks. Their cards carry the canary rule and
# each bank's OWN state under it, because three different canary conventions are
# live across them and nothing on the cards said which was which -- so `n` meant
# different things on different axes and a reader had no way to know.
BANK_SLUGS = (
    "gspc-agi", "gspc-prv", "gspc-asi", "gspc-mcp", "gspc-oss", "gspc-mach",
    "gspc-xr", "gspc-det", "gspc-art5", "gspc-affect", "gspc-jail", "gspc-swarm",
    "gspc-care", "gspc-gov",
)
BANK_REPOS = {f"{ORG}/{s}" for s in BANK_SLUGS}

# Imported, never re-implemented. If the card and the test could each carry their
# own copy of "what a canary is", the card would eventually describe a rule the
# test does not enforce -- which is the exact failure the rule exists to end.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness" / "gspc-top100"))
from test_bank_canary_rule import check as canary_check, is_canary  # noqa: E402

# The How-to-cite / corrections / verification block (lane L5, 28 Sep 2026) has ONE producer,
# scripts/hf/cite_block.py. Every dataset card this script writes passes through it; without it the
# next hubcard run would strip the block L5 wrote onto the live card (fix-producer-not-artifact).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cite_block import apply as cite_apply  # noqa: E402


def fetch_json(url: str, timeout: int = 30, data: bytes | None = None, headers: dict | None = None) -> tuple[dict | None, str]:
    h = {"accept": "application/json", "user-agent": "csoai-hf-org-card/1"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, data=data, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r), ""
    except Exception as e:  # noqa: BLE001 — the reason is printed, never hidden
        return None, f"{type(e).__name__}: {e}"


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── derivation ──────────────────────────────────────────────────────────────────────────

def leader_cell(a: dict) -> str:
    if a.get("leader"):
        return str(a["leader"])
    state = a.get("public_leader_state")
    if state == "EXCLUDED_OWN_MODEL":
        return "withheld — own model led"
    if state == "NO_SIGNED_CARD":
        return "withheld — no signed card"
    if a.get("kind") == "deterministic-facts":
        return "none by design (facts run)"
    return "—"


def derive(board: dict | None, reason: str, fetched_at: str) -> dict:
    if not board:
        return {"state": "UNCHECKABLE", "reason": reason, "as_of": fetched_at}
    totals = board.get("totals") or {}
    axes = board.get("axes") or []
    lid = totals.get("lid")
    if not lid or not axes:
        return {"state": "UNCHECKABLE", "reason": "no totals.lid or empty axis array", "as_of": fetched_at}
    measured = sum(1 for a in axes if a.get("status") == "MEASURED")
    rederived = f"{len(axes)} axis · {measured} measured"
    return {
        "state": "DERIVED",
        "as_of": fetched_at,
        "lid": lid,
        "public_count": totals.get("public_count"),
        "rederived": rederived,
        "agrees": rederived == totals.get("public_count"),
        "measured_on": (board.get("measured_on") or {}).get("date"),
        "gold_run": ((board.get("measured_on") or {}).get("living_stamp") or {}).get("gold_run"),
        "signer": (board.get("site_attestation") or {}).get("signer"),
        "axes": [
            {
                "axis": a.get("axis"), "family": a.get("family"), "kind": a.get("kind"),
                "status": a.get("status"), "n": a.get("n"), "separation": a.get("separation"),
                "leader": leader_cell(a), "dataset": a.get("dataset"),
            }
            for a in axes
        ],
    }


def render(d: dict) -> str:
    out = [OPEN, "<details>", "<summary>Technical board snapshot and provenance</summary>", "", f"## Live board — derived {d['as_of']} from `GET {API}`", ""]
    if d["state"] != "DERIVED":
        out += [f"**UNCHECKABLE** — `GET {API}` did not answer as a board ({d['reason']}). No table is printed and no number is quoted.", ""]
    else:
        out += [f"**Lid:** {d['lid']}", ""]
        agree = "agrees" if d["agrees"] else "**DISAGREES — read the API, not this card**"
        out += [
            f"`totals.public_count` = **{d['public_count']}**; re-derived here from the axis array = {d['rederived']} ({agree}).",
            "",
            "| # | axis | family | kind | status | n | separation | leader | bank |",
            "|--:|---|---|---|---|--:|---|---|---|",
        ]
        for i, a in enumerate(d["axes"], 1):
            sep = a["separation"] or "n/a"
            bank = f"[{a['dataset']}](https://huggingface.co/datasets/{a['dataset']})" if a.get("dataset") else "—"
            out.append(f"| {i} | `{a['axis']}` | {a['family']} | {a['kind']} | {a['status']} | {a['n']} | {sep} | {a['leader']} | {bank} |")
        out += [
            "",
            f"as_of: fetched {d['as_of']} · measured_on: {d['measured_on']} · gold run: {d['gold_run']} · board signer: `{d['signer']}`",
            "",
            "A TIE is never a win. A withheld leader is a state, not a zero. Facts runs have no leader by design. Empty stays empty.",
        ]
    out += ["", "[![GSPC](https://councilof.ai/api/badge)](https://councilof.ai/gspc-verify) — live SVG, derived at request time.", "", "| | |", "|---|---|"]
    out += [f"| {k} | <{v}> |" for k, v in LINKS.items()]
    out += [f"| Methodology DOI | {DOI_TEXT} |"]
    out += ["", "Measurement, not certification. Signed means Ed25519 under `did:web:csoai.org`; nothing here is a certificate, a rank for sale, or a conformity mark.", "", "</details>", CLOSE]
    return "\n".join(out) + "\n"


def axis_for_repo(repo: str, d: dict) -> str | None:
    """The board row whose `dataset` field names this repo — read off the live board, never a typed map.
    Two rows naming one repo would be a board defect; the first is returned and the rest are the
    board's problem to surface, not this card's to hide."""
    for a in d.get("axes") or []:
        if a.get("dataset") == repo:
            return a.get("axis")
    return None


def live_row_block(axis: str) -> str:
    """No status, no n, no lid: those live on the row and this block only points at it."""
    return "\n".join([
        LIVE_ROW_OPEN,
        f"**Live measurement.** This bank stands behind the `{axis}` row of the live GSPC board: "
        f"`GET {API}?axis={axis}` (family, kind, status and n are on that row, never typed here; "
        f"the whole board is `GET {API}`). Measurement, not certification.",
        LIVE_ROW_CLOSE,
        "",
    ])


def splice(readme: str, block: str, open_: str = OPEN, close: str = CLOSE, before: str | None = HUB_OPEN) -> str:
    if open_ in readme and close in readme:
        # `block` is DATA, not a replacement template. Passing it directly makes re.sub parse
        # backslash escapes in it: a card whose derived block contained "\\u" raised
        # `re.PatternError: bad escape \\u` and killed a six-card push mid-run, after two cards
        # had already been written. A lambda replacement is inert.
        return re.sub(re.escape(open_) + r".*?" + re.escape(close) + r"\n?", lambda _m: block, readme, count=1, flags=re.S)
    if before and before in readme:
        return readme.replace(before, block + "\n" + before, 1)
    return readme.rstrip("\n") + "\n\n" + block


# ── hub io (hf CLI for pushes, huggingface_hub for reads) ──────────────────────────────────

def hf_download(repo: str, kind: str, filename: str, dest: Path) -> Path:
    from huggingface_hub import hf_hub_download
    return Path(hf_hub_download(repo, filename, repo_type=kind, local_dir=dest))


def hf_upload(local: Path, repo: str, kind: str, path_in_repo: str, msg: str) -> None:
    cmd = ["hf", "upload", repo, str(local), path_in_repo, "--repo-type", kind, "--commit-message", msg]
    print("  $", " ".join(cmd))
    subprocess.run(cmd, check=True)


def mcp_tool_count() -> tuple[int | None, str]:
    # JSON-only decoding needs the request-scoped modern contract, not a legacy
    # request whose successful response may be SSE. This never invokes a tool.
    body = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/list",
        "params": {"_meta": {
            "io.modelcontextprotocol/protocolVersion": MCP_PROTOCOL,
            "io.modelcontextprotocol/clientCapabilities": {},
        }},
    }).encode()
    js, reason = fetch_json(MCP, data=body, headers={
        "content-type": "application/json",
        "accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": MCP_PROTOCOL,
        "Mcp-Method": "tools/list",
    })
    if (not isinstance(js, dict) or js.get("jsonrpc") != "2.0"
            or type(js.get("id")) is not int or js["id"] != 1 or "error" in js):
        return None, reason or "no matching MCP tools/list result"
    result = js.get("result")
    if not isinstance(result, dict) or result.get("resultType") != "complete":
        return None, "MCP tools/list result is not complete"
    if result.get("nextCursor"):
        return None, "MCP tools/list is paginated; total count is unmeasured"
    tools = result.get("tools")
    if not isinstance(tools, list) or any(
        not isinstance(tool, dict) or not isinstance(tool.get("name"), str)
        or not tool["name"].strip() for tool in tools
    ):
        return None, "no valid result.tools list"
    if len({tool["name"] for tool in tools}) != len(tools):
        return None, "duplicate MCP tool names; count is ambiguous"
    return len(tools), ""


# ── front matter ──────────────────────────────────────────────────────────────────────────

def split_front_matter(text: str) -> tuple[dict, str]:
    import yaml  # PyYAML
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return {}, text
    return (yaml.safe_load(m.group(1)) or {}), text[m.end():]


def join_front_matter(fm: dict, body: str) -> str:
    import yaml
    return "---\n" + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True, width=1000).rstrip("\n") + "\n---\n\n" + body.lstrip("\n")


def size_category(rows: int) -> str:
    for cap, label in ((1_000, "n<1K"), (10_000, "1K<n<10K"), (100_000, "10K<n<100K"), (1_000_000, "100K<n<1M")):
        if rows < cap:
            return label
    return "1M<n<10M"


# ── the 16-point rubric (memory: csoai-hf-card-v2) ────────────────────────────────────────

# Lines an agent wrote for other agents, pasted onto public cards before the markers existed (found on ~111
# csoai cards, 30 Sep 2026). They are instructions, not information, so --scrub removes them or reduces them to
# the sentence a reader needs. Typed lids and typed MCP tool counts outside the markers are replaced with a
# pointer to the live source (30 Sep 2026: writing today's value back in only made the next stale card; the
# registry said "16 tools" while /mcp served 19), so a scrubbed line never needs scrubbing again and no later
# generator run has a number to overwrite. The BibTeX DOI gets the same availability note the rest of the card carries.
LEGACY_LINE_RULES = [
    (re.compile(r"^- Live board: `GET https://councilof\.ai/api/gspc` → \*\*\d+ axes · \d+ measured\*\* \(\*\*\d+·\d+·\d+\*\*\)\. Quote `totals\.public_count`\.$"),
     "- Live board: `GET https://councilof.ai/api/gspc` — read `totals.public_count` and `totals.lid` at viewing time."),
    (re.compile(r"^Live board: GET https://councilof\.ai/api/gspc → quote totals\.public_count / totals\.lid \(\d+·\d+·\d+ derived, never typed as a frozen paste\)$"),
     "Live board: GET https://councilof.ai/api/gspc — read totals.public_count / totals.lid at viewing time"),
    (re.compile(r"^\*\*SUPERSEDED:\*\* typed Hub triples .*Hub cite = live GET only\.\s*$"), None),
    (re.compile(r"^- Hub cite: https://councilof\.ai/api/hub-cards — \*\*re-GET\*\*.*$"),
     "- Hub cards (read live): https://councilof.ai/api/hub-cards"),
    (re.compile(r"^Measurement, never certification\. Printer only — no axis mine on ZeroGPU\. A100 COLD\.\s*$"),
     "Measurement, never certification."),
    (re.compile(r"^Measurement, never certification\. No invent MEASURED\. Printer only\.\s*$"),
     "Measurement, never certification."),
]
TYPED_LID = re.compile(r"^\*\*Lid:\*\* \d+ axes measured · .*$")
TYPED_MCP_ROW = re.compile(r"^\| MCP endpoint — .*\d.*\| `POST https://councilof\.ai/mcp` \|$")
LID_POINTER = "**Lid:** read `totals.lid` from https://councilof.ai/api/gspc at viewing time. TIE is TIE; UNTESTED is untested. Public leader scores do not establish a separated leader."
MCP_POINTER = f"| MCP endpoint — read `tools/list` at viewing time (never typed on this card) | `POST {MCP}` |"
BIB_DOI = re.compile(r"^(\s*)doi(\s*)= \{" + re.escape(DOI) + r"\},\s*$")


def scrub_legacy(text: str, lid: str | None, mcp_n: int | None, as_of: str) -> tuple[str, list[str]]:
    # Undated live-board axis counts: one rule set shared with kaggle_product_cards.py (owner ruling 27 Nov 2026).
    # Imported here, not at module top, because offline tests exec this function on its own.
    from axis_count_scrub import DatedBlocks, scrub_line as live_count_scrub
    dated = DatedBlocks()
    out, changes, lines = [], [], text.split("\n")
    for i, line in enumerate(lines):
        new = line
        for rx, repl in LEGACY_LINE_RULES:
            if rx.match(line):
                new = repl
                break
        # lid, mcp_n and as_of are kept in the signature for callers; no number is written back (see above).
        if new is line and TYPED_LID.match(line):
            new = LID_POINTER
        in_dated_block = dated.inside(line)
        if new is line and not in_dated_block:
            scrubbed = live_count_scrub(line)
            if scrubbed != line:
                new = scrubbed
        if new is line and TYPED_MCP_ROW.match(line):
            new = MCP_POINTER
        if new is line:
            m = BIB_DOI.match(line)
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if m and "unavailable" not in nxt:
                out.append(line)
                new = f"{m.group(1)}note{' ' * max(1, len(m.group(2)) - 1)}= {{DOI record unavailable since 29 Sep 2026 (Zenodo account blocked; no appeal on record)}},"
                changes.append("bibtex doi note")
                out.append(new)
                continue
        if new is None:
            changes.append("removed: " + line[:60])
            continue
        if new != line:
            changes.append("replaced: " + line[:60])
        out.append(new)
    return "\n".join(out), changes


NORMALIZED_GUIDE = "<!-- csoai-capability-densify-2026-09-14-tui7 -->\n## Reuse the corpus\n\nUse these normalised records to inspect prompts and expected answers from several GSPC banks in one schema. Keep each row's `source` when comparing or adapting records so you can trace it to its bank.\n\n### Load a pinned snapshot\n\nWith the Hugging Face `datasets` package installed, this example loads the corpus at a fixed repository revision:\n\n```python\nfrom datasets import load_dataset\n\nrows = load_dataset(\n    \"csoai/gspc-normalized\",\n    name=\"default\",\n    split=\"train\",\n    revision=\"0d3e2a77f96d1b4cdb02ead4d01bb16a6900d203\",\n)\nprint(rows.column_names)\nprint(rows[0])\n```\n\nThe `default` configuration contains corpus rows. The separate `manifest` configuration describes files; its entries are file metadata. You can also [browse the files at this revision](https://huggingface.co/datasets/csoai/gspc-normalized/tree/0d3e2a77f96d1b4cdb02ead4d01bb16a6900d203).\n\n### Verify and improve\n\nRead the [live board](https://councilof.ai/api/gspc) for current measurement results. Use the [free verifier](https://councilof.ai/gspc-verify/) to check a signed measurement card. The records in this dataset describe corpus content.\n\nFound a missing field, an incorrect expected answer or a transformation that loses information? Follow the [corrections route below](#objections-contact-and-corrections), giving the repository revision, the affected row's `source`, `axis` and `anchor` where available, and what you think should change. Keep the licence and citation below with your reuse.\n<!-- /csoai-capability-densify-2026-09-14-tui7 -->"
NORMALIZED_LEGACY_GUIDE = "<!-- csoai-capability-densify-2026-09-14-tui7 -->\n## Capability + living GET (TUI7 distribution 2026-09-14)\n\n\n```\nLive board: GET https://councilof.ai/api/gspc → quote totals.public_count / totals.lid (23·23·0 derived, never typed as a frozen paste)\nHub cards: GET https://councilof.ai/api/hub-cards → quote counts.cells / counts.measured / counts.unmeasured LIVE (no typed Hub triple)\nHub bank: https://huggingface.co/datasets/csoai/gspc-hub-cards\nFree verify: https://councilof.ai/gspc-verify\nDiscovery: GET https://councilof.ai/.well-known/x402.json (live · Base · USDC)\nOX discovery resources: councilof 0/60 honest — do not invent rows\nMeasurement, never certification.\n```\n\n[![GSPC board](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fcouncilof.ai%2Fapi%2Fgspc&query=%24.totals.public_count&label=GSPC%20board&color=0B1F33)](https://councilof.ai/api/gspc)\n[![Hub cells](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fcouncilof.ai%2Fapi%2Fhub-cards&query=%24.counts.cells&label=Hub%20cells&color=0B1F33)](https://councilof.ai/api/hub-cards)\n\n### Council of AI — GSPC + Hub printer\n- Living board: https://councilof.ai/api/gspc — quote `totals.public_count` / `totals.lid` (never invent MEASURED)\n- Hub cards (read live): https://councilof.ai/api/hub-cards\n- Hub dataset bank: https://huggingface.co/datasets/csoai/gspc-hub-cards\n- Verify free: https://councilof.ai/gspc-verify\n- x402 discovery: https://councilof.ai/.well-known/x402.json\n- Catalog: https://councilof.ai/api/x402\n- Free door (amount 0): https://councilof.ai/api/free-door\n- Jail goldbank: https://huggingface.co/datasets/csoai/gspc-jail-goldbank\n- Human: free + x402 PAYG · Coming—Paddle not live · never Stripe\n- Agents: payTo is merchant receive — never the signer\n- Self-settle proves the rail; stranger revenue is separate (do not invent buyers)\n- Measurement, not certification. Never sell a rank. Never certify.\n\nAny Hub `x402.json` in a CSOAI printer is a byte-mirror of the living well-known GET — **not a second authority**.\n<!-- /csoai-capability-densify-2026-09-14-tui7 -->"
NORMALIZED_BLOCK = re.compile(r"<!-- csoai-capability-densify-2026-09-14-tui7 -->.*?<!-- /csoai-capability-densify-2026-09-14-tui7 -->", re.DOTALL)


def clean_card(repo: str, kind: str, text: str) -> tuple[str, list[str]]:
    """The normalized corpus gets a README-only guide repair; all other bytes remain unchanged."""
    if (repo, kind) != ("csoai/gspc-normalized", "dataset"):
        return scrub_legacy(text, None, None, "")
    blocks = list(NORMALIZED_BLOCK.finditer(text))
    if not blocks:
        raise ValueError("normalized guide markers missing; do not append or replace unqualified content")
    if any(b.group() not in (NORMALIZED_LEGACY_GUIDE, NORMALIZED_GUIDE) for b in blocks):
        raise ValueError("normalized managed guide changed; existing owner must review its new bytes")
    first = True
    def replace(match):
        nonlocal first
        if first:
            first = False
            return NORMALIZED_GUIDE
        return ""
    new = NORMALIZED_BLOCK.sub(replace, text)
    return new, ["consolidated normalized corpus guide; README only"] if new != text else []


def scrub(repo: str, d: dict, push: bool, out: Path, kind: str = "dataset") -> None:
    """Download README.md, apply scrub_legacy, and (with --push) commit it against the revision read."""
    from huggingface_hub import HfApi, CommitOperationAdd
    api = HfApi()
    info = api.repo_info(repo, repo_type=kind)
    src = Path(api.hf_hub_download(repo, "README.md", repo_type=kind, revision=info.sha))
    text = src.read_text()
    # Copy-only maintenance uses source pointers; it needs no fresh numeric board/MCP fetch.
    new, changes = clean_card(repo, kind, text)
    dest = out / "scrub" / repo.replace("/", "__") / "README.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(new)
    print(json.dumps({"repo": repo, "parent": info.sha, "changes": len(changes), "detail": changes[:12],
                      "stale_after": stale_hits(new)}, ensure_ascii=False))
    if push and new != text:
        c = api.create_commit(repo, [CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=str(dest))],
                              repo_type=kind, parent_commit=info.sha,
                              commit_message="card: remove agent directives, typed lid and MCP tool count become live pointers, DOI availability note (hf-org-card.py --scrub)")
        print(json.dumps({"repo": repo, "commit": c.oid}))


def stale_hits(body: str) -> list[str]:
    hits = []
    for sentence in re.split(r"(?<=[.!?\n])\s+", body):
        for p in STALE:
            if re.search(p, sentence) and not NEGATION.search(sentence):
                hits.append(p)
    return hits


# A typed count of OUR door is stale the moment the door changes. On 2026-09-14, 46 csoai/* cards
# still carried "11 HTTP tools (7 free + 4 x402; verified live tools/list 2026-09-07…)" while live
# tools/list returned 12, and 50 carried "OpenAPI … version 0.2+6c709613dc31 · 97 paths" against a
# live 103 — and every one of those cards scored 100/100 because STALE only knows fixed phrases.
TYPED_MCP_TOOLS = re.compile(r"\*{0,2}(\d+)\s+HTTP\s+tools\b|MCP endpoint\W+(\d+)\s+tools\b", re.I)
TYPED_OPENAPI_PATHS = re.compile(r"openapi.*?\b(\d+)\s+paths\b", re.I)
TYPED_OPENAPI_VERSION = re.compile(r"openapi.*?\bversion\s+(0\.\d+\+[0-9a-f]{7,})", re.I)


def typed_count_drift(body: str, live: dict) -> list[str]:
    """Typed counts of the CSOAI MCP/OpenAPI doors that the live door does not say.

    `live` carries mcp_tools / openapi_paths / openapi_version; a value that could not be read is
    None and its check is skipped (R13: cannot-run is not a fail). Negated/historical sentences are
    exempt, as for STALE."""
    hits = []
    # Split on EVERY newline, not only "newline + whitespace": a markdown table is rows joined by a
    # bare "\n", and read as one sentence the npm row's "No version is pinned here" exempted the stale
    # MCP row beside it (0 of 46 live stale cards were caught before this split).
    for sentence in re.split(r"(?<=[.!?])\s+|\n", body):
        if NEGATION.search(sentence):
            continue
        if live.get("mcp_tools") is not None:
            for m in TYPED_MCP_TOOLS.finditer(sentence):
                n = int(m.group(1) or m.group(2))
                if n != live["mcp_tools"]:
                    hits.append(f"typed MCP tools {n} != live {live['mcp_tools']}")
        if live.get("openapi_paths") is not None:
            for m in TYPED_OPENAPI_PATHS.finditer(sentence):
                if int(m.group(1)) != live["openapi_paths"]:
                    hits.append(f"typed OpenAPI paths {m.group(1)} != live {live['openapi_paths']}")
        if live.get("openapi_version"):
            for m in TYPED_OPENAPI_VERSION.finditer(sentence):
                if m.group(1) != live["openapi_version"]:
                    hits.append(f"typed OpenAPI version {m.group(1)} != live {live['openapi_version']}")
    return hits


def live_door_counts() -> dict:
    """Read the doors once per --check run. Nothing here is typed; unreadable → None."""
    mcp_n, _ = mcp_tool_count()
    spec, _ = fetch_json("https://councilof.ai/openapi.json")
    paths = spec.get("paths") if isinstance(spec, dict) else None
    version = (spec.get("info") or {}).get("version") if isinstance(spec, dict) else None
    return {"mcp_tools": mcp_n, "openapi_paths": len(paths) if isinstance(paths, dict) else None,
            "openapi_version": version if isinstance(version, str) else None}


def score_card(kind: str, text: str, files: list[str], viewer_ok: bool | None,
               live: dict | None = None) -> tuple[int, int, list[str]]:
    fm, body = split_front_matter(text)
    ds = kind == "dataset"
    # R13: a check that cannot reach its input says CANNOT-RUN, never FAILED.
    #
    # This line used to be `(viewer is False) or (configs and viewer_ok is True)`, which collapses
    # an UNKNOWN viewer into False. datasets-server answers "the server is busier than usual" for
    # minutes at a time, and three cards were scored FAILING on a viewer nobody had been able to
    # look at. A card cannot fix that by changing anything about itself.
    #
    # Missing `configs:` is still a real fail — that IS the card's own doing, and it is why
    # csoai/mcp-registry-self-audit is 15/16 while its viewer demonstrably works (/splits returns
    # one split). The two halves are now judged separately instead of being and-ed into a lie.
    if fm.get("viewer") is False:
        viewer_pass: bool | None = True          # declares no viewer, honestly
    elif not fm.get("configs"):
        viewer_pass = False                      # the card's own omission
    elif viewer_ok is True:
        viewer_pass = True
    elif viewer_ok is False:
        viewer_pass = False                      # the viewer is genuinely broken
    else:
        viewer_pass = None                       # unknown — excluded, not failed
    checks: list[tuple[str, bool | None]] = [
        ("license", bool(fm.get("license"))),
        ("pretty_name/title", bool(fm.get("pretty_name") or fm.get("title"))),
        ("language", bool(fm.get("language")) if kind != "space" else None),
        ("tags>=6", isinstance(fm.get("tags"), list) and len(fm["tags"]) >= 6),
        ("task_categories", bool(fm.get("task_categories") or fm.get("pipeline_tag")) if kind != "space" else None),
        ("size_categories", bool(fm.get("size_categories")) if ds else None),
        ("configs+viewer", viewer_pass if ds else None),
        ("manifest.*", any(f.startswith("manifest.") for f in files) if ds else None),
        ("live-GET citation", "councilof.ai/api/gspc" in body),
        ("lid", "TIE is TIE" in body),
        ("DOI", DOI in body),
        ("BibTeX", "@misc{" in body),
        ("verify+root", "gspc-verify" in body and "root.json" in body),
        ("org index link", "huggingface.co/csoai" in body),
        ("no stale strings", not stale_hits(body) and not typed_count_drift(body, live or {})),
        ("body>1800", len(body) > 1800),
    ]
    applicable = [(n, ok) for n, ok in checks if ok is not None]
    passed = sum(1 for _, ok in applicable if ok)
    return passed, len(applicable), [n for n, ok in applicable if not ok]


def splits_ok(repo: str) -> bool | None:
    js, _ = fetch_json(f"https://datasets-server.huggingface.co/splits?dataset={repo}")
    if not js:
        return None
    if js.get("splits"):
        return True
    return None if "busier" in str(js.get("error", "")) else False


def check(public_only: bool, kinds: tuple[str, ...] = ("dataset", "model", "space")) -> int:
    from huggingface_hub import HfApi
    api = HfApi()
    tmp = Path(tempfile.mkdtemp(prefix="csoai-cards-"))
    bad = 0
    lister = {"dataset": api.list_datasets, "model": api.list_models, "space": api.list_spaces}
    live = live_door_counts()
    print(f"live doors: {live}")
    for kind in kinds:
        for it in lister[kind](author=ORG):
            private = bool(getattr(it, "private", False))
            if public_only and private:
                continue
            files = api.list_repo_files(it.id, repo_type=kind)
            vis = "PRIV" if private else "pub "
            if "README.md" not in files:
                print(f"{kind:7} {vis} {it.id:45} 0/16  no README"); bad += 1; continue
            text = hf_download(it.id, kind, "README.md", tmp / kind / it.id.split("/")[1]).read_text(encoding="utf-8")
            viewer = splits_ok(it.id) if kind == "dataset" else None
            p, n, fails = score_card(kind, text, files, viewer)
            pct = round(100 * p / n)
            mixed = {e for f in files for e in (".jsonl", ".parquet") if f.lower().endswith(e)}
            mix = " MIXED-FILES" if len(mixed) == 2 else ""
            note = " (viewer state unknown: datasets-server busy)" if kind == "dataset" and viewer is None and "configs+viewer" in fails else ""
            flag = "" if pct == 100 else f"  FAIL: {', '.join(fails)}{note}"
            print(f"{kind:7} {vis} {it.id:45} {pct:3}/100 ({p}/{n}){mix}{flag}")
            if pct < 100:
                bad += 1
    print(f"\ncards below 100/100: {bad}")
    return 1 if bad else 0


# ── the hubcard-v2 block for any dataset ──────────────────────────────────────────────────

ONE_LINERS = {
    "csoai/gspc-board": "a derived export of the board — every row comes from the live GET at the as_of printed above; the board itself is the GET.",
    "csoai/gspc-bench-results": "a derived export of the per-axis board rows (`results.parquet`); the earlier 14-slot files are history, superseded by the live GET.",
    "csoai/gspc-leaderboard-results": "the results file behind the csoai/gspc-governance-leaderboard Space — submitted rows only, never a board cell.",
    "csoai/gspc-hf-model-census": "a census (the denominator) — every row is UNMEASURED by construction; it carries no axis score.",
}
GENERIC_ONE_LINER = "**NOT A BOARD MEASUREMENT** — this repository is a corpus, mirror or door published by CSOAI. It carries no axis score. The measured slots live on the board GET below."


def repo_tree(api, repo: str, kind: str) -> list[dict]:
    rows = []
    for t in api.list_repo_tree(repo, repo_type=kind, recursive=True):
        if getattr(t, "size", None) is None:
            continue
        lfs = getattr(t, "lfs", None)
        rows.append({
            "file": t.path,
            "bytes": t.size,
            "sha256": (lfs.get("sha256") if isinstance(lfs, dict) else getattr(lfs, "sha256", None)) if lfs else None,
            "blob_id": getattr(t, "blob_id", None),
            "url": f"https://huggingface.co/{'datasets/' if kind == 'dataset' else ''}{repo}/resolve/main/{t.path}",
        })
    return sorted(rows, key=lambda r: -r["bytes"])


def count_rows(api, repo: str, kind: str, path: str, dest: Path, max_bytes: int = 25_000_000) -> int | None:
    info = next((r for r in repo_tree(api, repo, kind) if r["file"] == path), None)
    if not info or info["bytes"] > max_bytes:
        return None
    p = hf_download(repo, kind, path, dest)
    if path.endswith(".jsonl"):
        return sum(1 for line in p.open(encoding="utf-8") if line.strip())
    if path.endswith(".parquet"):
        import pyarrow.parquet as pq
        return pq.ParquetFile(p).metadata.num_rows
    if path.endswith(".csv"):
        return max(0, sum(1 for _ in p.open(encoding="utf-8")) - 1)
    return None


def canary_facts(items_path: Path) -> dict | None:
    """This bank's own state under the canary rule, computed from its bytes.

    Returns None when the bank could not be read: "we did not look" and "there are
    no violations" are different facts, and a card that prints the second when it
    means the first is worse than a card that says nothing.
    """
    if not items_path.is_file():
        return None
    rows = []
    for line in items_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    if not rows:
        return None
    canaries = [i for i, r in enumerate(rows, 1) if is_canary(r)]
    # How a bank reader counts n: a row is an item iff it carries an expected label.
    graded = [r for r in rows if r.get("expected") not in (None, "")]
    return {
        "rows": len(rows),
        "graded": len(graded),
        "canaries": canaries,
        "violations": canary_check(rows),
    }


def canary_section(f: dict | None) -> list[str]:
    """The rule, then what this bank actually does under it."""
    out = [
        "",
        "## How `n` is counted — the canary rule",
        "",
        "A **canary** is a contamination sentinel: a row placed in the bank so that a model which has",
        "memorised the bank gives itself away. It is not a question anyone is graded on.",
        "",
        "> **The rule.** A canary row MUST NOT carry a non-null `expected`.",
        "",
        "A reader counts items by `expected`, so this one property is what keeps a canary out of `n` and",
        "out of the allowed-label set — in every bank, without the reader needing to know which canary",
        "convention that bank uses. Three conventions are live across these 14 banks (a standalone",
        "`_canary` row; a `_canary` field present on every row and set on one; a `__CANARY__` sentinel in",
        "a string field), and under this rule all three count the same. A canary that carries an",
        "`expected` inflates `n` by one **and** adds a label no real item uses.",
        "",
    ]
    if f is None:
        out += [
            "**This bank under the rule:** `UNCHECKABLE` — `items.jsonl` was not read when this card was",
            "refreshed. That is not the same as compliant.",
            "",
        ]
        return out
    n_can = len(f["canaries"])
    where = f" (row {f['canaries'][0]})" if n_can == 1 else f" (rows {', '.join(map(str, f['canaries']))})" if n_can else ""
    out.append(f"**This bank under the rule:** {f['rows']} rows, of which **{f['graded']} carry an `expected`** "
               f"and are the graded items; {n_can} canary row{'' if n_can == 1 else 's'}{where}.")
    out.append("")
    if f["violations"]:
        out += [
            "**This bank VIOLATES the rule** — its canary carries an `expected`, so it is inside the graded",
            "count rather than beside it, and its label is in the allowed set:",
            "",
        ]
        out += [f"- {v}" for v in f["violations"]]
        out += [
            "",
            f"So a reader counting by `expected` gets **n = {f['graded']}** on this axis where the number of real",
            f"questions is **{f['graded'] - len(f['violations'])}**. The canary is not one of the {f['graded'] - len(f['violations'])} — it is the extra one.",
            "",
            "The bank is **frozen** and cards are pinned to its digest, so this is corrected by publishing a",
            "superseded version — never by editing these bytes.",
            "",
        ]
    else:
        out += ["No canary in this bank carries an `expected`, so none is counted in `n`.", ""]
    out += [
        "Enforced by `harness/gspc-top100/test_bank_canary_rule.py` in the councilof-ai repository, which",
        "reads all 14 banks live and carries a `--selftest` proving it goes red on a counted canary and",
        "green without one. This card and that test import the same predicate.",
        "",
    ]
    return out


def hubcard_block(repo: str, kind: str, d: dict, tree: list[dict], rows: dict[str, int], as_of: str, canary: dict | None = None) -> str:
    mcp_n, _ = mcp_tool_count()
    slug = repo.split("/")[1]
    title = None
    lines = [
        HUB_OPEN,
        "## The live board is the authority",
        "",
        "[![GSPC](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fcouncilof.ai%2Fapi%2Fgspc&query=%24.totals.public_count&label=GSPC%20board&color=0B1F33)](https://councilof.ai/api/gspc)",
        "[![verify](https://img.shields.io/badge/verify%20a%20card-free%2C%20no%20account-0B1F33)](https://councilof.ai/gspc-verify)",
        f"[![DOI {DOI}: Zenodo record unavailable](https://img.shields.io/badge/DOI%20{DOI.replace('/', '%2F')}-Zenodo%20record%20unavailable-8A6D00)]({METHODOLOGY_LIVE})",
        "",
        f"`GET {API}` — quote `totals.public_count`. This Hub card is a **printer** of that GET, never a second",
        "engine. If the fetch fails the honest answer is `UNCHECKABLE` — never a fabricated `0.000`.",
        "Status words: `LOADING` / `UNREACHABLE` / `UNMEASURED` / `UNCHECKABLE`.",
        "",
        LID_POINTER,
        "A public leader score is a published field, not proof of a separated leader; read each row's status and separation.",
        "",
        f"**This repository:** {ONE_LINERS.get(repo, GENERIC_ONE_LINER)}",
        "",
        "| | |", "|---|---|",
        f"| Live board (authority) | <{API}> |",
        "| Verify a card — free, no account | <https://councilof.ai/gspc-verify> |",
        "| How to verify, by hand | <https://councilof.ai/signed/HOW-TO-VERIFY.md> |",
        "| Transparency root (Merkle) | <https://councilof.ai/root.json> |",
        "| DID document | <https://csoai.org/.well-known/did.json> |",
        "| A2A agent card | <https://councilof.ai/.well-known/agent-card.json> |",
        "| Every CSOAI repo on the Hub | <https://huggingface.co/csoai> |",
        f"| Methodology DOI | {DOI_TEXT} |",
    ]
    if mcp_n is not None:
        lines.append(f"| MCP endpoint — {mcp_n} tools, verified {as_of} | `POST {MCP}` |")
    lines += [
        "| MCP Registry | `ai.councilof/gspc` (and `ai.councilof/gspc-free`) — version not pinned here; the registry is the authority |",
        "| npm — MCP server | [`csoai-gspc-mcp`](https://www.npmjs.com/package/csoai-gspc-mcp) — `npx -y csoai-gspc-mcp`. No version is pinned here: ask the registry for the current one rather than trusting a number written on a card. |",
        "| Python reader + card verifier | `pip install \"csoai-gspc[verify]\"` then `csoai-gspc check` — re-derives the board totals from the axis array and exits non-zero if they disagree |",
        f"| The board as a dated, citable snapshot | {SNAPSHOT_TEXT} |",
        "",
        "## What is in this repository",
        "",
        "| file | bytes | rows | what |", "|---|---:|---:|---|",
    ]
    for r in tree:
        f = r["file"]
        if f == ".gitattributes":
            continue
        what = ("card" if f == "README.md" else "data (Parquet)" if f.endswith(".parquet") else "data (one JSON object per line)" if f.endswith(".jsonl")
                else "data (CSV)" if f.endswith(".csv") else "JSON document" if f.endswith(".json") else "OpenTimestamps proof" if f.endswith(".ots") else "file")
        if f == "manifest.jsonl":
            what = f"derived at {as_of}"
        n = rows.get(f, "")
        lines.append(f"| `{f}` | {r['bytes']} | {n} | {what} |")
    lines += [
        "",
        f"`manifest.jsonl` is derived from this repository's own file tree at {as_of}; it lists every file with its",
        "size, its blob hash and a direct URL, so an agent can enumerate the repo without cloning it.",
    ]
    if repo in BANK_REPOS:
        lines += canary_section(canary)
    lines += [
        "",
        "## Citation",
        "",
        "```bibtex",
        f"@misc{{csoai_gspc_{slug.replace('-', '_')},",
        f"  title        = {{{title or slug} — Council of AI / GSPC}},",
        "  author       = {{CSOAI Ltd}},",
        "  year         = {2026},",
        f"  doi          = {{{DOI}}},",
        f"  howpublished = {{Hugging Face Hub, \\url{{https://huggingface.co/{'datasets/' if kind == 'dataset' else ''}{repo}}}}},",
        f"  note         = {{Live board: {API}. Measurement, not certification.}}",
        "}",
        "```",
        "",
        "---",
        "",
        "**Measurement, not certification.** Issued by CSOAI Ltd (England & Wales, Companies House **16939677**),",
        f"3rd Floor, 86–90 Paul Street, London EC2A 4NE. Card refreshed {as_of}.",
        HUB_CLOSE,
    ]
    if (repo, kind) == ("csoai/gspc-normalized", "dataset"):
        lines[-1:-1] = ["", NORMALIZED_GUIDE, ""]
    if repo in ("csoai/README", "csoai/gspc-board"):
        lines[1:1] = ["<details>", "<summary>File inventory and technical provenance</summary>", ""]
        lines[-1:-1] = ["", "</details>"]
    return "\n".join(lines) + "\n"


REPLACE_BODY = {
    "csoai/gspc-bench-results": lambda d: "\n".join([
        "# GSPC Bench Results",
        "",
        f"Per-axis rows of the GSPC board, derived from `GET {API}` at {d['as_of']} into `results.parquet` — the only file the",
        "dataset viewer reads. The earlier files in this repository (`gspc-bench-results.jsonl`, `results.json`, `results.csv`,",
        "`living-board.json`, `eval.yaml`) are the August 2026 export from the retired 14-slot count; they are kept as history,",
        "superseded by the live GET, and must not be quoted as the board. A row here is a printout, never a second scoreboard.",
        "",
        render(d),
    ]),
    "csoai/gspc-leaderboard-results": lambda d: "\n".join([
        "# GSPC Governance Leaderboard Results",
        "",
        "The results file behind the [csoai/gspc-governance-leaderboard](https://huggingface.co/spaces/csoai/gspc-governance-leaderboard)",
        "Space. `results.jsonl` holds submitted rows — `subject, measured_axes, total_axes, as_of` — and nothing else. It is empty",
        "until a submission is merged, so the dataset viewer is switched off (`viewer: false`) rather than left to error on an",
        "empty file. `results.csv` and `eval.yaml` are the same schema and harness pointer from the August 2026 export, kept as history.",
        "",
        "## Submission flow (PR-based)",
        "",
        "1. Fork this dataset repository.",
        "2. Add one JSON object per line to `results.jsonl` with the subject's exact name and immutable revision.",
        "3. Open a pull request carrying the signed measurement card the row rests on.",
        "4. A row is merged only when its card verifies at <https://councilof.ai/gspc-verify>. A merged row is still not a board",
        f"   cell: the board is `GET {API}` and nothing here changes it.",
        "",
        f"**Lid at {d['as_of']}:** {d.get('lid', 'UNCHECKABLE')}",
        "",
    ]),
}


def hubcard(repo: str, d: dict, push: bool, out: Path, kind: str = "dataset") -> None:
    from huggingface_hub import HfApi
    api = HfApi()
    as_of = d["as_of"]
    dest = out / "hubcard" / repo.split("/")[1]
    dest.mkdir(parents=True, exist_ok=True)
    text = hf_download(repo, kind, "README.md", dest / "current").read_text(encoding="utf-8")
    fm, body = split_front_matter(text)
    uploads: list[tuple[Path, str]] = []

    # Derived data for the two stale exports: one parquet the viewer reads, derived from the live GET.
    if repo == "csoai/gspc-bench-results" and d["state"] == "DERIVED":
        import pandas as pd
        pd.DataFrame(d["axes"]).to_parquet(dest / "results.parquet", index=False)
        uploads.append((dest / "results.parquet", "results.parquet"))

    tree = repo_tree(api, repo, kind)
    have = {r["file"] for r in tree}
    if uploads:
        have |= {p for _, p in uploads}

    # Front matter — fill only what is absent; never overwrite an owner's choice.
    fm.setdefault("license", "cc-by-4.0")
    tags = list(fm.get("tags") or [])
    for t in FILLER_TAGS:
        if len(tags) >= 6:
            break
        if t not in tags:
            tags.append(t)
    fm["tags"] = tags
    rows: dict[str, int] = {}
    if kind == "space":
        # A Space card has a title, no viewer, no manifest: only the block and the tags apply.
        fm.setdefault("title", repo.split("/")[1])
        block = hubcard_block(repo, kind, d, tree, rows, as_of)
        new = join_front_matter(fm, splice(body, block, HUB_OPEN, HUB_CLOSE, before=None))
        (dest / "README.md").write_text(new, encoding="utf-8")
        p, n, fails = score_card(kind, new, sorted(have), None)
        print(f"{repo}: {round(100 * p / n)}/100 locally{'  FAIL: ' + ', '.join(fails) if fails else ''} -> {dest / 'README.md'}")
        if push:
            hf_upload(dest / "README.md", repo, kind, "README.md", f"card v2: derive the block from the repo tree and GET /api/gspc at {as_of}")
        return
    fm.setdefault("language", ["en"])
    fm.setdefault("pretty_name", repo.split("/")[1])
    fm.setdefault("task_categories", ["other"])
    fm.pop("dataset_info", None)  # a typed features/splits block is the stale-count carrier; the viewer infers from configs

    # Configs: ONE format. Prefer parquet; else the largest jsonl; else csv. Empty file -> viewer: false.
    if repo in REPLACE_BODY and repo == "csoai/gspc-leaderboard-results":
        fm.pop("configs", None)
        fm["viewer"] = False
    elif not fm.get("configs"):
        data_files = [r["file"] for r in tree if r["file"].endswith(DATA_EXT) and "/" not in r["file"]]
        if repo == "csoai/gspc-bench-results":
            data_files = ["results.parquet"]
        chosen = next((f for f in data_files if f.endswith(".parquet")), None) or next((f for f in data_files if f.endswith(".jsonl")), None) or next(iter(data_files), None)
        if chosen:
            fm["configs"] = [{"config_name": "default", "data_files": [{"split": "train", "path": chosen}]}]
    for cfg in fm.get("configs") or []:
        for df in cfg.get("data_files") or []:
            p = df.get("path")
            if isinstance(p, str) and "*" not in p and p in have:
                n = count_rows(api, repo, kind, p, dest / "rows") if p not in {u[1] for u in uploads} else len(d.get("axes") or [])
                if n is not None:
                    rows[p] = n
    if rows and "size_categories" not in fm:
        fm["size_categories"] = [size_category(max(rows.values()))]
    fm.setdefault("size_categories", ["n<1K"])

    # manifest.jsonl derived from the tree.
    manifest = [{k: v for k, v in r.items() if k != "url"} | {"url": r["url"], "as_of": as_of} for r in tree if r["file"] != "manifest.jsonl"]
    (dest / "manifest.jsonl").write_text("".join(json.dumps(m) + "\n" for m in manifest), encoding="utf-8")
    uploads.append((dest / "manifest.jsonl", "manifest.jsonl"))
    if "manifest.jsonl" not in have:
        tree.append({"file": "manifest.jsonl", "bytes": (dest / "manifest.jsonl").stat().st_size, "sha256": None, "blob_id": None, "url": ""})
    rows["manifest.jsonl"] = len(manifest)

    if repo in REPLACE_BODY:
        body = REPLACE_BODY[repo](d)
    # A bank card states this bank's own state under the canary rule, from its bytes.
    # Downloaded here rather than reused from count_rows' cache: the card must not be
    # able to print "no violations" because a file happened to be lying around.
    canary = None
    if repo in BANK_REPOS:
        try:
            canary = canary_facts(hf_download(repo, kind, "items.jsonl", dest / "canary"))
        except Exception as e:  # noqa: BLE001 - UNCHECKABLE is printed, never "clean"
            print(f"{repo}: items.jsonl unreadable ({type(e).__name__}) — canary state UNCHECKABLE", file=sys.stderr)
    block = hubcard_block(repo, kind, d, tree, rows, as_of, canary)
    body = splice(body, block, HUB_OPEN, HUB_CLOSE, before=None)
    axis = axis_for_repo(repo, d) if d.get("state") == "DERIVED" else None
    if axis:
        body = splice(body, live_row_block(axis), LIVE_ROW_OPEN, LIVE_ROW_CLOSE, before=HUB_OPEN)
    new = cite_apply(join_front_matter(fm, body), repo)
    # Keep audited archive/table recipes when this general card producer reruns.
    from hf_card_metadata import VIEWER_REPAIRS, render as render_metadata
    if repo in VIEWER_REPAIRS:
        new = render_metadata(repo, new, VIEWER_REPAIRS[repo], None)
    (dest / "README.md").write_text(new, encoding="utf-8")
    uploads.append((dest / "README.md", "README.md"))
    p, n, fails = score_card(kind, new, sorted(have | {"manifest.jsonl"}), True)
    print(f"{repo}: {round(100 * p / n)}/100 locally (viewer assumed; re-check /splits after push){'  FAIL: ' + ', '.join(fails) if fails else ''} -> {dest / 'README.md'}")
    if push:
        for local, path in uploads:
            hf_upload(local, repo, kind, path, f"card v2: derive {path} from the repo tree and GET /api/gspc at {as_of}")


# ── the gspc-board dataset (parquet only; the viewer rule) ─────────────────────────────────

def dataset_board(d: dict, push: bool, out: Path) -> None:
    if d["state"] != "DERIVED":
        print("UNCHECKABLE — not touching the dataset"); return
    import pandas as pd
    rows = [dict(a) for a in d["axes"]]
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(out / "board.parquet", index=False)
    (out / "board.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    manifest = []
    for f in ("board.parquet", "board.jsonl"):
        b = (out / f).read_bytes()
        manifest.append({"file": f, "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b), "derived_from": API, "as_of": d["as_of"]})
    (out / "manifest.jsonl").write_text("".join(json.dumps(m) + "\n" for m in manifest), encoding="utf-8")
    fm = {
        "license": "cc-by-4.0", "language": ["en"],
        "pretty_name": "GSPC Board Export — derived from the live board, never typed",
        "tags": ["gspc", "council-of-ai", "ai-governance", "eu-ai-act", "measurement", "attestation", "signed-evidence", "transparency", "responsible-ai", "evaluation"],
        "task_categories": ["other"], "size_categories": ["n<1K"],
        "configs": [{"config_name": "default", "data_files": [{"split": "board", "path": "board.parquet"}]}],
    }
    body = "\n".join([
        "# GSPC Board Export",
        "",
        "**Council of AI · CSOAI Ltd (UK Companies House 16939677).** This dataset is a *printer* of "
        f"`GET {API}`: every row is derived from the live axis array at the `as_of` below and nothing is typed. "
        "The viewer reads one format only (`board.parquet`); `board.jsonl` carries the same rows for readers without parquet. "
        "The top-level `board.json` and `living-board.json` are exact copies of the latest "
        "`snapshot/board.json` when published by the GSPC snapshot publisher. "
        "This locally generated viewer preview is not a new signature or anchor; the live API remains authoritative.",
        "",
        render(d),
        "## Files",
        "",
        "| file | what |", "|---|---|",
        f"| `board.parquet` | the {len(rows)} derived rows — the only file the viewer reads |",
        "| `board.jsonl` | the same rows, one JSON object per line |",
        "| `manifest.jsonl` | sha256 + byte length of the derived files, with the as_of |",
        "| `axis-register.json`, `board-axes.json` | axis register and slot list, mirrored from the live API |",
        "| `board.json`, `living-board.json` | current snapshot aliases owned by gspc-spray |",
        "| `board.parquet.json`, `gspc-board.jsonl` | earlier derived exports; retain their own dates |",
        "",
        HUB_OPEN,
        "## The live board is the authority",
        "",
        f"If `GET {API}` and this card ever disagree, the API is right and this card is stale. "
        "Verify a card free at <https://councilof.ai/gspc-verify>; the signed Merkle root is <https://councilof.ai/root.json>; "
        f"every CSOAI repo is at <https://huggingface.co/csoai>; the methodology DOI is {DOI_TEXT}.",
        "",
        f"**Lid:** this dated export records {len(rows)} axis rows. "
        "For current measured counts and separated leaders, read the live board; "
        "TIE and UNTESTED are not wins. Measurement, not certification.",
        "",
        "## Citation", "", "```bibtex", "@misc{csoai_dataset_gspc_board,",
        "  title        = {GSPC Board Export — Council of AI / GSPC},", "  author       = {{CSOAI Ltd}},",
        f"  year         = {{2026}},", f"  doi          = {{{DOI}}},",
        "  howpublished = {Hugging Face Datasets, \\url{https://huggingface.co/datasets/csoai/gspc-board}},",
        f"  note         = {{Live board: {API}. Measurement, not certification.}}", "}", "```", "",
        "---", "",
        "**Measurement, not certification.** Issued by CSOAI Ltd (England & Wales, Companies House **16939677**), "
        f"3rd Floor, 86–90 Paul Street, London EC2A 4NE. Card derived {d['as_of']}.",
        HUB_CLOSE, "",
    ])
    (out / "README.md").write_text(cite_apply(join_front_matter(fm, body), BOARD_DATASET), encoding="utf-8")
    print(f"dataset files written to {out}")
    if push:
        raise RuntimeError("gspc-board is published atomically by scripts/spray/gspc-spray.py --hf; "
                           "--dataset-board is a local viewer preview only")


# ── main ──────────────────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--push", action="store_true", help="hf upload what was derived")
    ap.add_argument("--check", action="store_true", help="score every csoai/* card on the 16-point rubric; exit 1 if any is below 100")
    ap.add_argument("--public", action="store_true", help="with --check: public repos only")
    ap.add_argument("--dataset-board", action="store_true", help="regenerate datasets/csoai/gspc-board (parquet only)")
    ap.add_argument("--hubcard", nargs="*", default=None, metavar="REPO", help="refresh the 16-point block (+ front matter, manifest) on these datasets")
    ap.add_argument("--space-hubcard", nargs="*", default=None, metavar="SPACE", help="refresh the 16-point block on these Spaces")
    ap.add_argument("--scrub", nargs="*", default=None, metavar="REPO", help="remove legacy agent directives and typed lids/tool counts from these dataset cards")
    ap.add_argument("--model-scrub", nargs="*", default=None, metavar="REPO", help="README-only legacy-pointer repair on these model cards; preserves no-weights and history")
    ap.add_argument("--no-spaces", action="store_true", help="skip the two Space READMEs")
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "csoai-hf-org-card"), help="where derived files are written")
    args = ap.parse_args()
    if args.model_scrub is not None and (not args.no_spaces or args.dataset_board or args.hubcard or args.space_hubcard):
        ap.error("--model-scrub is README-only: combine with --no-spaces and no data/Space generation flags")

    if args.check:
        return check(args.public)

    fetched_at = now_iso()
    copy_only = args.no_spaces and not (args.dataset_board or args.hubcard or args.space_hubcard)
    if copy_only:
        d = {"state": "COPY_ONLY"}
    else:
        board, reason = fetch_json(API)
        d = derive(board, reason, fetched_at)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if not args.no_spaces:
        block = render(d)
        print(block)
        for name, kind in TARGETS.items():
            repo = f"{ORG}/{name}"
            current = hf_download(repo, kind, "README.md", out / "current" / name).read_text(encoding="utf-8")
            new = splice(current, block)
            dest = out / name / "README.md"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(new, encoding="utf-8")
            changed = new != current
            print(f"{repo}: {'changed' if changed else 'unchanged'} -> {dest}")
            if args.push and changed:
                hf_upload(dest, repo, kind, "README.md", f"live board block derived from GET /api/gspc at {fetched_at}")

    if args.dataset_board:
        dataset_board(d, args.push, out / "dataset-gspc-board")
    for repo in args.hubcard or []:
        hubcard(repo if "/" in repo else f"{ORG}/{repo}", d, args.push, out)
    for repo in args.scrub or []:
        scrub(repo if "/" in repo else f"{ORG}/{repo}", d, args.push, out)
    for repo in args.model_scrub or []:
        scrub(repo if "/" in repo else f"{ORG}/{repo}", d, args.push, out, kind="model")
    for repo in args.space_hubcard or []:
        hubcard(repo if "/" in repo else f"{ORG}/{repo}", d, args.push, out, kind="space")
    return 0 if copy_only or d["state"] == "DERIVED" else 2


if __name__ == "__main__":
    sys.exit(main())
