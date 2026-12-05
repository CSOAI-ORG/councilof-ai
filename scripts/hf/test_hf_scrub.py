"""--scrub: legacy agent directives and typed counts leave csoai cards; the reader's sentence stays."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("hoc", Path(__file__).with_name("hf-org-card.py"))
hoc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hoc)

CARD = """intro
**SUPERSEDED:** typed Hub triples `LIVE (re-GET /api/hub-cards → counts.*)` (and prior 885/900/937/1113/1182/1185) — do not re-paste. Hub cite = live GET only.
Measurement, never certification. Printer only — no axis mine on ZeroGPU. A100 COLD.
- Hub cite: https://councilof.ai/api/hub-cards — **re-GET**; quote `counts.*` (typed `LIVE (re-GET /api/hub-cards → counts.*)` SUPERSEDED 2026-09-14)
**Lid:** 22 axes measured · 14 model fleets · 3 public leader scores · 8 fact runs · TIE is TIE · not a certificate.
**Lid:** Read `totals.lid` from the live board at viewing time; measurement, not certification.
| MCP endpoint — 12 tools, verified 2026-09-04T04:33:29Z | `POST https://councilof.ai/mcp` |
@misc{x,
  doi          = {10.5281/zenodo.21991104},
  year = {2026}
}
"""
LID = "23 axes measured · 14 model comparisons: 0 separated · 7 TIE · 7 UNTESTED · 9 fact runs · TIE is TIE · not a certificate."


def test_scrub_removes_directives_and_updates_typed_numbers():
    out, changes = hoc.scrub_legacy(CARD, LID, 18, "2026-09-30T13:00:00Z")
    assert "A100 COLD" not in out and "Hub cite = live GET only" not in out and "do not re-paste" not in out
    assert "Measurement, never certification." in out
    assert "- Hub cards (read live): https://councilof.ai/api/hub-cards" in out
    assert hoc.LID_POINTER in out and "22 axes measured" not in out
    assert LID not in out  # the live value is not typed back in: it would be the next stale line
    assert "Read `totals.lid` from the live board" in out  # an untyped lid sentence is left alone
    assert hoc.MCP_POINTER in out and "12 tools" not in out and "18 tools" not in out
    assert "note         = {DOI record unavailable since 29 Sep 2026" in out
    assert hoc.stale_hits(out) == []


def test_scrub_is_idempotent_and_never_invents_numbers():
    once, _ = hoc.scrub_legacy(CARD, LID, 18, "t")
    twice, changes = hoc.scrub_legacy(once, LID, 18, "t")
    assert twice == once
    unread, _ = hoc.scrub_legacy(CARD, None, None, "t")
    assert unread == once  # the result never depends on a live value: nothing numeric is written
    assert "22 axes measured" not in unread and "12 tools" not in unread


# Live-board count variants found on public Hub cards (public-surface audit PS-13/PS-14, 25 Nov 2026).
LIVE_VARIANTS = """Live board: GET https://councilof.ai/api/gspc → 23 axes · 23 measured (23·23·0)
Live board: GET https://councilof.ai/api/gspc → 23 axes · 23 measured
Live board: GET https://councilof.ai/api/gspc → 22 axis · 22 measured
- `GET https://councilof.ai/api/gspc` → 23 axes · 23 measured
Lid: 22 axes measured · 14 model fleets · 3 public leader scores · 8 fact runs · TIE is TIE · not a certificate.
Living board: 23 axes · 23 measured. Jail is a measured floor (TIE), not a 16th pane.
Living board: **23 axes · 23 measured.** Jail is a measured floor (TIE), not a 16th pane.
Living board: GET https://councilof.ai/api/gspc — 23 axes · 23 measured. Do not freeze a table here.
Numbers come from GET https://councilof.ai/api/gspc — 23 axes · 23 measured (23·23·0).
> **Authority:** [`GET https://councilof.ai/api/gspc`](https://councilof.ai/api/gspc) → **22 axis · 22 measured** / 22·22·0.
Display **axis**. 23 axes · 23 measured = 14 model scores + 8 fact cards. Quote live `totals.public_count`. UNMEASURED stays empty.
The live 33-axis AI-governance board, free for humans and agents."""
DATED = """CSOAI board (`GET https://councilof.ai/api/gspc`, read 7 Oct 2026: 23 axes · 23 measured) lists none
`23 axis · 23 measured` · built 2026-09-27T10:05:38Z from repo commit `1f61fc707` ·"""


def test_scrub_replaces_undated_live_counts_with_the_canonical_pair():
    out, changes = hoc.scrub_legacy(LIVE_VARIANTS, None, None, "t")
    assert len(changes) == len(LIVE_VARIANTS.split("\n"))
    import re
    assert not re.search(r"\b(22|23|33)[ -]ax(is|es)\b|\d+·\d+·\d+|\d+ axes measured", out)
    assert out.count("`totals.separation_public_count`") == 10
    assert "Jail is a measured floor (TIE), not a 16th pane." in out and "Do not freeze a table here." in out
    assert "The live AI-governance board, free for humans and agents." in out
    again, more = hoc.scrub_legacy(out, None, None, "t")
    assert again == out and more == []


def test_scrub_leaves_dated_history_alone():
    out, changes = hoc.scrub_legacy(DATED, None, None, "t")
    assert out == DATED and changes == []


def test_kaggle_descriptions_use_the_same_rule_set():
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from axis_count_scrub import scrub_text
    scrubbed, _ = hoc.scrub_legacy(LIVE_VARIANTS, None, None, "t")
    assert scrub_text(LIVE_VARIANTS) == scrubbed
    assert scrub_text(DATED) == DATED


def test_scrub_keeps_dated_archive_blocks():
    block = "<!-- csoai-archive-by-axis:start 2026-10-06 -->\n- `GET https://councilof.ai/api/gspc` → 23 axes · 23 measured\n<!-- csoai-archive-by-axis:end 2026-10-06 -->"
    text = block + "\nLive board: GET https://councilof.ai/api/gspc → 23 axes · 23 measured"
    out, _ = hoc.scrub_legacy(text, None, None, "t")
    assert out.startswith(block + "\n") and "`totals.separation_public_count`" in out.split("\n")[-1]
