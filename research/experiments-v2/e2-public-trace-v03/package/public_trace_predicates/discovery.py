"""One-hop candidate discovery shared by predicates. Bounded patterns on anchor text
and on path tokens of hrefs; never raw HTML substrings."""
from __future__ import annotations

import re
from typing import List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

from . import core
from .core import Doc, compile_class

# Anchor text that names a privacy notice (EN/DE/FR/IT/ES/NL/PL/CS/FI/SV/DA/NO).
NOTICE_LINK = compile_class(
    "privacy policy|privacy notice|privacy statement|privacy|data protection|data privacy|"
    "datenschutz*|politique de confidentialité|confidentialité|protection des données|données personnelles|"
    "informativa sulla privacy|informativa privacy|política de privacidad|privacidad|protección de datos|"
    "privacyverklaring|privacybeleid|gegevensbescherming|polityka prywatności|ochrana osobních údajů|"
    "tietosuoja*|integritetspolicy|personuppgift*|privatlivspolitik|personvern*"
)
# The page must name itself a privacy notice in <title>/h1 to be read as one.
NOTICE_SELF_ID = compile_class(
    "privacy policy|privacy notice|privacy statement|privacy information|privacy|data protection notice|"
    "data protection policy|data protection information|data protection declaration|data protection|"
    "datenschutzerklärung|datenschutzhinweis*|datenschutzinformation*|datenschutz|"
    "politique de confidentialité|confidentialité|protection des données|"
    "informativa sulla privacy|informativa privacy|política de privacidad|aviso de privacidad|protección de datos|"
    "privacyverklaring|privacybeleid|polityka prywatności|tietosuojaseloste|integritetspolicy|"
    "privatlivspolitik|personvernerklæring"
)
NOTICE_HREF_PREFIXES = ("privacy", "datenschutz", "dataprotection", "confidentialit", "privacidad",
                        "privacybeleid", "privacyverklaring", "gegevensbescherming", "tietosuoja",
                        "integritet", "personvern", "privatliv")
# Second hop (notice hub -> specific notice): anchor must explicitly name a notice.
NOTICE_LINK_STRICT = compile_class(
    "privacy notice|privacy statement|privacy policy|data protection notice|data protection policy|"
    "data protection information|datenschutzerklärung|datenschutzhinweis*|politique de confidentialité|"
    "informativa sulla privacy|política de privacidad|privacyverklaring|privacybeleid")
MAX_SECOND_HOP = 2
NOTICE_GUESS_PATHS = ("/privacy", "/privacy-policy", "/privacy-notice", "/datenschutz")
MAX_CANDIDATES = 4


def path_tokens(url: str) -> List[str]:
    p = urlsplit(url)
    return [t for t in re.split(r"[^a-z0-9]+", (p.path + " " + p.query).lower()) if t]


def href_has_prefix(url: str, prefixes) -> bool:
    toks = path_tokens(url)
    if any(t.startswith(pre) for t in toks for pre in prefixes):
        return True
    joined = "-".join(toks)
    return any(pre in joined for pre in prefixes if "-" in pre)


def doc_from(rec) -> Optional[Doc]:
    """Doc for a 2xx record. v0.2: PDFs go through pdftotext; when that is impossible the record
    gets parse_error (so it counts as unobservable, fail-closed) and None is returned."""
    if not rec.ok:
        return None
    url = rec.final_url or rec.requested_url
    if core.is_pdf(rec):
        text, why = core.pdf_to_text(rec.body)
        if text is None:
            rec.parse_error = why
            return None
        return core.pdf_doc(url, text)
    return core.parse_html(url, rec.text())


def pick_links(doc: Doc, anchor_rx, href_prefixes, limit: int, exclude=()) -> List[Tuple[str, str]]:
    """Rank: anchor-text match same-site, anchor-text match off-site, href-token match.
    Returns [(url, how)]; http(s) only; de-duplicated."""
    seen, ranked = set(exclude), []
    me = core.site_key(doc.url)
    buckets = ([], [], [])
    for l in doc.links:
        if not l.href.lower().startswith(("http://", "https://")) or l.href in seen:
            continue
        if anchor_rx.search(l.text or ""):
            buckets[0 if core.site_key(l.href) == me else 1].append((l.href, "anchor:" + l.text[:60]))
        elif href_prefixes and href_has_prefix(l.href, href_prefixes):
            buckets[2].append((l.href, "href-token"))
        else:
            continue
        seen.add(l.href)
    for b in buckets:
        ranked.extend(b)
    return ranked[:limit]


def notice_documents(entry_url: str, rec, entry_rec, entry_doc):
    """Returns (notice_docs, selected_records, discovery_signals). notice_docs are Docs
    that self-identify as a privacy notice (entry page included when it does)."""
    signals = {"discovery": None, "candidates": []}
    docs, selected = [], []
    if entry_doc and NOTICE_SELF_ID.search(entry_doc.headings):
        docs.append(entry_doc)
    cands = pick_links(entry_doc, NOTICE_LINK, NOTICE_HREF_PREFIXES, MAX_CANDIDATES, exclude={entry_doc.url}) if entry_doc else []
    if cands:
        signals["discovery"] = "links"
    elif not docs:
        signals["discovery"] = "guessed-paths"
        cands = [(urljoin(core.origin(entry_url), p), "guess") for p in NOTICE_GUESS_PATHS]
    for url, how in cands:
        r = rec.get(url, "notice-candidate")
        selected.append(r)
        d = doc_from(r)
        # identification: the page's own <title>/<h1>, or the site's own anchor text
        # explicitly naming it a privacy notice/statement/policy (linked candidates only)
        by_anchor = how.startswith("anchor:") and bool(NOTICE_LINK_STRICT.search(how[7:]))
        is_notice = bool(d and (NOTICE_SELF_ID.search(d.headings) or by_anchor))
        signals["candidates"].append({"url": url, "how": how, "status": r.status, "self_identifies_as_notice": is_notice,
                                      "identified_by": None if not is_notice else ("title/h1" if NOTICE_SELF_ID.search(d.headings) else "site anchor text"),
                                      "format": (d.kind if d else None), "parse_error": r.parse_error})
        if is_notice:
            docs.append(d)
    hop2 = []
    for d in list(docs):
        hop2 += pick_links(d, NOTICE_LINK_STRICT, (), MAX_SECOND_HOP,
                           exclude={x.url for x in docs} | {c[0] for c in cands} | {h[0] for h in hop2})
    for url, how in hop2[:MAX_SECOND_HOP]:
        r = rec.get(url, "notice-candidate-hop2")
        selected.append(r)
        d = doc_from(r)
        is_notice = bool(d and NOTICE_SELF_ID.search(d.headings))
        signals["candidates"].append({"url": url, "how": "hop2 " + how, "status": r.status, "self_identifies_as_notice": is_notice})
        if is_notice:
            docs.append(d)
    if signals["discovery"] == "guessed-paths":
        # guessed URLs are probes, not links the site published; only transport
        # failures (not 403s from unknown paths) make them count as unobservable
        selected = [r for r in selected if r.error or r.parse_error]
    return docs, selected, signals
