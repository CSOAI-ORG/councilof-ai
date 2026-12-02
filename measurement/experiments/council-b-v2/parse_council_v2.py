"""Council Experiment B v2: frozen parsing, vote and evidence-certificate rules.

Pre-registered with protocol_v2.json (protocol_id councilof-ai/council-b/2026-12-02/v2).
Key-free: nothing in this file opens key_v2.jsonl. Every check reads only the model output,
the CLAIM (including its marked target), the SOURCE header and the SOURCE text, all of which
every arm sees.

Referee output format (v2 prompt):
    EVIDENCE: QUOTE | LIST | ABSENT | NONE
    QUOTE: <span copied from the SOURCE, or NONE>
    LIST: <numbered markers copied from the SOURCE, e.g. (1) (2) (3), or NONE>
    SEARCHED: <the marked target copied from the CLAIM, or NONE>
    FIRST: <the first words of the SOURCE text, or NONE>
    LAST: <the last words of the SOURCE text, or NONE>
    VERDICT: <option letter>
"""
import re
import unicodedata
from collections import Counter

LABELS = ("TRUE", "FALSE", "UNCHECKABLE")
TARGET_RE = re.compile(r"\u00ab(.+?)\u00bb")          # claims mark the asserted item as «...»
MARKER_RE = re.compile(r"\((\d{1,2}[A-Za-z]?)\)")      # numbered subdivision markers
COMPLETE_TAG = "[COMPLETE TEXT]"
SCOPE_WINDOW = 200                                      # normalised chars at each end of the source
MIN_SCOPE_TOKENS = 2


def norm(s):
    """NFKC, casefold, every run of non-alphanumeric characters -> one space, trimmed."""
    s = unicodedata.normalize("NFKC", s or "").casefold()
    return re.sub(r"[^0-9a-z\u00c0-\u024f]+", " ", s).strip()


def has_span(needle_norm, hay_norm):
    """Token-boundary substring test on normalised strings ('article 1' does not match 'article 12')."""
    if not needle_norm:
        return False
    return f" {needle_norm} " in f" {hay_norm} "


def quote_ok(quote, source_text):
    """QUOTE certificate: >= 2 normalised tokens, or one token of >= 4 characters, found verbatim
    (after normalisation, token-boundary) in the source text. Header text is excluded."""
    nq = norm(quote)
    if not nq or nq == "none":
        return False
    toks = nq.split()
    if len(toks) < 2 and len(toks[0]) < 4:
        return False
    return has_span(nq, norm(source_text))


def list_ok(listing, source_text):
    """LIST certificate: >= 2 distinct markers '(k)'; every listed marker occurs literally in the source."""
    marks = MARKER_RE.findall(listing or "")
    if len(set(marks)) < 2:
        return False
    return all(f"({m})" in (source_text or "") for m in set(marks))


def claim_target(claim):
    m = TARGET_RE.search(claim or "")
    return m.group(1) if m else ""


def absent_ok(searched, first, last, claim, source_header, source_text):
    """ABSENT certificate (can only support FALSE):
    1. the source header carries [COMPLETE TEXT] (an [EXCERPT] can never certify absence);
    2. normalised SEARCHED equals the normalised marked target of the CLAIM;
    3. the target does not occur in the source text (normalised, token-boundary; for a marker
       target '(k)' the literal marker must not occur);
    4. FIRST and LAST each have >= 2 normalised tokens and occur within the first / last 200
       normalised characters of the source text (the referee quotes the scope it scanned)."""
    if COMPLETE_TAG not in (source_header or ""):
        return False
    tgt = claim_target(claim)
    if not tgt or norm(searched) != norm(tgt):
        return False
    if MARKER_RE.fullmatch(tgt.strip()):
        if tgt.strip() in (source_text or ""):
            return False
    elif has_span(norm(tgt), norm(source_text)):
        return False
    ns = norm(source_text)
    nf, nl = norm(first), norm(last)
    if len(nf.split()) < MIN_SCOPE_TOKENS or len(nl.split()) < MIN_SCOPE_TOKENS:
        return False
    return nf in ns[:SCOPE_WINDOW] and nl in ns[-SCOPE_WINDOW:]


def parse_letter(text, options):
    """Voter / verdict parse: first standalone A/B/C; else exactly one label word; else INVALID."""
    s = (text or "").strip()
    if s and s[0] in "ABC" and (len(s) == 1 or not s[1].isalpha()):
        return options[s[0]]
    m = re.search(r"\b([ABC])\b", s)
    if m:
        return options[m.group(1)]
    found = {w.upper() for w in re.findall(r"(?i)\b(TRUE|FALSE|UNCHECKABLE)\b", s)}
    if len(found) == 1:
        return found.pop()
    return "INVALID"


def _field(t, name):
    m = re.search(rf"(?im)^\s*{name}\s*:\s*(.*)$", t)
    return m.group(1).strip() if m else ""


def parse_referee_v2(text, options, claim, source_header, source_text):
    """Returns dict(final, raw, evidence, cert_ok). Final is TRUE/FALSE only with a passing
    certificate of the declared EVIDENCE type; otherwise UNCHECKABLE.
    Verdict line: text after 'VERDICT:'; if absent, the last non-empty line if it is a bare
    letter A/B/C (pre-declared leniency for the v1 'QUOTE: NONE' + bare-letter failure)."""
    t = text or ""
    v = re.search(r"(?is)VERDICT\s*:\s*(.*)", t)
    if v:
        raw = parse_letter(v.group(1), options)
    else:
        lines = [x.strip() for x in t.strip().splitlines() if x.strip()]
        raw = options[lines[-1]] if lines and lines[-1] in ("A", "B", "C") else "INVALID"
    evf = re.findall(r"[A-Z]+", _field(t, "EVIDENCE").upper())
    ev = evf[0] if evf else ""
    ok = False
    if raw in ("TRUE", "FALSE"):
        if ev == "QUOTE":
            ok = quote_ok(_field(t, "QUOTE"), source_text)
        elif ev == "LIST":
            ok = raw == "TRUE" and list_ok(_field(t, "LIST"), source_text) and \
                len(set(MARKER_RE.findall(_field(t, "LIST")))) >= _claimed_k(claim)
        elif ev == "ABSENT":
            ok = raw == "FALSE" and absent_ok(_field(t, "SEARCHED"), _field(t, "FIRST"), _field(t, "LAST"),
                                              claim, source_header, source_text)
    final = raw if ok else "UNCHECKABLE"
    return {"final": final, "raw": raw, "evidence": ev or "MISSING", "cert_ok": ok}


def _claimed_k(claim):
    """For count claims ('at least K numbered paragraphs'); 2 otherwise (LIST minimum)."""
    m = re.search(r"at least (\d+) numbered", claim or "")
    return int(m.group(1)) if m else 2


def vote(labels):
    """Plurality over TRUE/FALSE/UNCHECKABLE ignoring INVALID; a top tie or no valid label -> UNCHECKABLE."""
    c = Counter(l for l in labels if l in LABELS)
    if not c:
        return "UNCHECKABLE"
    top = c.most_common()
    if len(top) > 1 and top[0][1] == top[1][1]:
        return "UNCHECKABLE"
    return top[0][0]


def tally_string(labels, n):
    c = Counter(l for l in labels if l in LABELS)
    return f"TRUE: {c['TRUE']}, FALSE: {c['FALSE']}, UNCHECKABLE: {c['UNCHECKABLE']} (of {n})"


def tool_only(claim, source_header, source_text, claim_subject):
    """Reference arm t (zero model calls; by-construction ceiling, never a primary comparator):
    UNCHECKABLE if the header is not marked complete or does not name the claim's subject;
    else TRUE if the marked target occurs in the source text, FALSE otherwise. Board claims
    (no marked target) -> UNCHECKABLE."""
    if COMPLETE_TAG not in (source_header or "") or norm(claim_subject) not in norm(source_header):
        return "UNCHECKABLE"
    tgt = claim_target(claim)
    if not tgt:
        return "UNCHECKABLE"
    if MARKER_RE.fullmatch(tgt.strip()):
        return "TRUE" if tgt.strip() in (source_text or "") else "FALSE"
    return "TRUE" if has_span(norm(tgt), norm(source_text)) else "FALSE"
