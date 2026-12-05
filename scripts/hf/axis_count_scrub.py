"""Undated live-board axis counts on Hub and Kaggle text become the canonical pointer.

Public-surface audit PS-13/PS-14/PS-19 (25 Nov 2026): Hub cards and Kaggle descriptions still printed
"23 axes · 23 measured", "22 axis · 22 measured" or "the live 33-axis board" as the live board. Owner ruling
of 27 Nov 2026: canon wording is totals.public_count paired with totals.separation_public_count. Generated
text names that pair rather than typing today's numbers, so a scrubbed line never needs scrubbing again.
Dated lines ("read 7 Oct 2026: ...", "observed 20 September 2026", "built 2026-09-27") are history and stay.

Shared by hf-org-card.py --scrub and kaggle_product_cards.py so both producers apply one rule set.
"""
from __future__ import annotations

import re

TYPED_LID_PLAIN = re.compile(r"^Lid: \d+ axes measured · .*$")
CANON_POINTER = "quote `totals.public_count` with `totals.separation_public_count`, read at viewing time"
LIVE_COUNT_LINE = re.compile(
    r"^(?P<lead>- )?(?:Live board: )?`?GET https://councilof\.ai/api/gspc`? → (?:\*\*)?\d+ ax(?:is|es) · \d+ measured(?:\*\*)?"
    r"(?: \((?:\*\*)?\d+·\d+·\d+(?:\*\*)?\))?\.?\s*$")
LIVE_COUNT_SPANS = [
    # "Living board: 23 axes · 23 measured." / "Living board: **23 axes · 23 measured.**" /
    # "Living board: GET https://councilof.ai/api/gspc — 23 axes · 23 measured."
    (re.compile(r"Living board: (?:GET https://councilof\.ai/api/gspc — )?(?:\*\*)?\d+ ax(?:is|es) · \d+ measured\.(?:\*\*)?"),
     "Living board: GET https://councilof.ai/api/gspc — " + CANON_POINTER + "."),
    # "Numbers come from GET https://councilof.ai/api/gspc — 23 axes · 23 measured (23·23·0)."
    (re.compile(r"(GET https://councilof\.ai/api/gspc) — \d+ ax(?:is|es) · \d+ measured(?: \(\d+·\d+·\d+\))?\."),
     r"\1 — " + CANON_POINTER + "."),
    # "> **Authority:** [`GET …`](…) → **22 axis · 22 measured** / 22·22·0."
    (re.compile(r" → \*\*\d+ ax(?:is|es) · \d+ measured\*\* / \d+·\d+·\d+\."), " — " + CANON_POINTER + "."),
    # "23 axes · 23 measured = 14 model scores + 8 fact cards. Quote live `totals.public_count`."
    (re.compile(r"\d+ ax(?:is|es) · \d+ measured = \d+ model scores \+ \d+ fact cards\. Quote live `totals\.public_count`\."),
     "Quote live `totals.public_count` with `totals.separation_public_count`."),
    # "The live 33-axis AI-governance board" -> "The live AI-governance board"
    (re.compile(r"\b([Tt]he live) \d+-axis "), r"\1 "),
]
LID_POINTER = "**Lid:** read `totals.lid` from https://councilof.ai/api/gspc at viewing time. TIE is TIE; UNTESTED is untested. Public leader scores do not establish a separated leader."


def scrub_line(line: str) -> str:
    """Return the line with an undated live-board count replaced by the canonical pointer (else unchanged)."""
    if TYPED_LID_PLAIN.match(line):
        return LID_POINTER.replace("**Lid:**", "Lid:")
    m = LIVE_COUNT_LINE.match(line)
    if m:
        return (m.group("lead") or "") + "Live board: GET https://councilof.ai/api/gspc — " + CANON_POINTER + "."
    for rx, repl in LIVE_COUNT_SPANS:
        line = rx.sub(repl, line)
    return line


# A dated managed block (e.g. "<!-- csoai-archive-by-axis:start 2026-10-06 -->") is a snapshot of that day:
# its counts are history, so nothing inside it is rewritten.
DATED_BLOCK_START = re.compile(r"^<!-- csoai-[\w-]+:start \d{4}-\d{2}-\d{2} -->")
DATED_BLOCK_END = re.compile(r"^<!-- csoai-[\w-]+:end \d{4}-\d{2}-\d{2} -->")


class DatedBlocks:
    """Line-by-line tracker: inside(line) is True for lines within a dated managed block (markers included)."""

    def __init__(self) -> None:
        self.depth = 0

    def inside(self, line: str) -> bool:
        if DATED_BLOCK_START.match(line):
            self.depth += 1
            return True
        if DATED_BLOCK_END.match(line):
            self.depth = max(0, self.depth - 1)
            return True
        return self.depth > 0


def scrub_text(text: str) -> str:
    """Apply scrub_line to every line outside dated managed blocks; idempotent."""
    blocks = DatedBlocks()
    return "\n".join(line if blocks.inside(line) else scrub_line(line) for line in text.split("\n"))
