"""Cyber Resilience Act (Regulation (EU) 2024/2847, CELEX 32024R2847) public-trace predicates.

cra-13-cvd             Art 13(8) (coordinated vulnerability disclosure policy, Annex I Part II
                       point 5) and 13(17) (single point of contact for vulnerability reports):
                       an RFC 9116 security.txt, or a published CVD/reporting page.
cra-13-support-period  Art 13(19): end date of the support period incl. at least month and year.
cra-19-importer        Art 19(4): importer name, postal address and email/digital contact.

CRA Art 13 and Art 19 apply from 11 December 2027 (Art 71(2)); measurements before that
date observe voluntary/early publication only.

v0.2.0 (development data: held-out-v1 audit notes only):
  * cra-13-cvd path B never reads news/article pages (path tokens news/blog/press..., an article-length
    slug, og:type=article or a JSON-LD Article type), and a reporting phrase that lies inside link anchor
    text (footer/navigation "Vulnerability Disclosure Program") is not a statement;
  * cra-13-support-period binds a date to explicit end-of-support semantics: a sentence form
    (term + connector such as 'until', 'ends on', ':' + date) or a column form (an end-of-support column
    header; the date taken at that column's ordinal position in the first row). Bare EOL/LTS tags,
    'Supported Versions' and release/last-updated columns no longer bind a date.
"""
from __future__ import annotations

import datetime as _dt
import re
from urllib.parse import urljoin, urlsplit

from . import core, discovery
from .base import Predicate, decide
from .core import (DETECTED, NOT_DETECTED, UNREACHABLE, compile_class, decode_mailto, find_contacts, in_window,
                   is_self_link, rank_contacts, snippet)

SECURITY_ROLE = re.compile(r"secur|vuln|psirt|cert|csirt|disclos|bugbounty|bug-bounty|hackerone|bugcrowd|intigriti|yeswehack", re.I)

# ----------------------------------------------------------------------------- security.txt (RFC 9116)
_FIELD = re.compile(r"^([A-Za-z][A-Za-z0-9\-]*)\s*:\s*(.*?)\s*$")


def parse_security_txt(text: str) -> dict:
    """Minimal RFC 9116 parser. Handles CRLF, '#' comments and OpenPGP cleartext
    signatures (RFC 4880 §7, dash-escaping). Returns {field_lower: [values]}."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    signed = False
    if lines and lines[0].strip() == "-----BEGIN PGP SIGNED MESSAGE-----":
        signed = True
        i = 1
        while i < len(lines) and lines[i].strip():   # armor headers (Hash: ...)
            i += 1
        body = []
        for ln in lines[i + 1:]:
            if ln.strip() == "-----BEGIN PGP SIGNATURE-----":
                break
            body.append(ln[2:] if ln.startswith("- ") else ln)
        lines = body
    fields = {}
    for ln in lines:
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        m = _FIELD.match(ln)
        if m:
            fields.setdefault(m.group(1).lower(), []).append(m.group(2))
    return {"fields": fields, "pgp_signed": signed}


def parse_rfc3339(s: str):
    s = s.strip()
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[Tt ](\d{2}:\d{2}:\d{2})(\.\d+)?([Zz]|[+\-]\d{2}:\d{2})$", s)
    if not m:
        return None
    tz = "+00:00" if m.group(4) in ("Z", "z") else m.group(4)
    try:
        return _dt.datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}{tz}")
    except ValueError:
        return None


def assess_security_txt(rec) -> dict:
    """Checks the RFC 9116 MUSTs this method gates on (see README)."""
    out = {"url": rec.requested_url, "status": rec.status, "error": rec.error}
    if not rec.ok:
        return dict(out, conformant=False, why="not fetched with 2xx")
    ct = (rec.content_type or "").lower()
    html_like = core.looks_like_html(rec.body) or "html" in ct
    parsed = parse_security_txt(rec.text())
    f = parsed["fields"]
    contacts = [v for v in f.get("contact", [])]
    good_contacts = [v for v in contacts if re.match(r"^(mailto:\S+@\S+|https://\S+|tel:\+?[\d\-\s().]+)$", v, re.I)]
    expires = f.get("expires", [])
    exp_dt = parse_rfc3339(expires[0]) if len(expires) == 1 else None
    fetched = _dt.datetime.strptime(rec.fetched_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc)
    final_https = (rec.final_url or rec.requested_url).lower().startswith("https://")
    checks = {
        "text_plain": ct.startswith("text/plain"),
        "charset_utf8": "charset=utf-8" in ct.replace(" ", ""),
        "not_html": not html_like,
        "served_over_https": final_https,
        "contact_count": len(good_contacts),
        "contact_invalid_count": len(contacts) - len(good_contacts),
        "expires_count": len(expires),
        "expires": expires[0] if expires else None,
        "expires_parseable": exp_dt is not None,
        "expired_at_fetch": (exp_dt <= fetched) if exp_dt else None,
        "policy": f.get("policy", []),
        "pgp_signed": parsed["pgp_signed"],
    }
    gate = (checks["text_plain"] and checks["not_html"] and final_https and good_contacts
            and len(expires) == 1 and exp_dt is not None and exp_dt > fetched)
    return dict(out, conformant=bool(gate), checks=checks, contacts=good_contacts[:5])


# ----------------------------------------------------------------------------- CVD page
CVD_LINK = compile_class(
    "vulnerability disclosure|coordinated vulnerability disclosure|responsible disclosure|"
    "report a vulnerability|report vulnerabilit*|reporting vulnerabilit*|report a security issue|"
    "security vulnerabilit*|vulnerability reporting|security policy|bug bounty|psirt|product security|"
    "security advisories|security advisory|security\\.txt|schwachstelle*|sicherheitslücke*|"
    "divulgation coordonnée|signaler une vulnérabilité|vulnerabilità|vulnerabilidad*|kwetsbaarhe*|"
    "security contact|reporting security|security issues"
)
CVD_LINK_GENERIC = compile_class("security|security center|security centre|trust center|report a bug")
CVD_HREF = ("vulnerab", "responsible-disclosure", "coordinated-disclosure", "vuln-disclosure", "psirt", "bugbounty", "bug-bounty", "security-policy", "securitypolicy",
            "productsecurity", "product-security", "security-advisor", "security")
REPORT_PHRASE = re.compile("|".join([
    r"(?<![\w])(?:report(?:s|ed|ing)?|disclos(?:e|es|ed|ing|ure)|submit(?:s|ted|ting)?|notify(?:ing)?|"
    r"tell\s+us\s+about|found|discover(?:ed)?)\s+(?:[\w'’\-]+\s+){0,6}?(?:(?:potential|suspected|possible)\s+)?"
    r"(?:security\s+)?(?:vulnerabilit(?:y|ies)|security\s+(?:issue|bug|flaw|problem|weakness|hole)s?)(?![\w])",
    r"(?<![\w])vulnerabilit(?:y|ies)\s+(?:report(?:s|ing)?|disclosure)(?![\w])",
    r"(?<![\w])(?:schwachstelle|sicherheitslücke)\w*\s+(?:[\w\-]+\s+){0,4}?melden(?![\w])",
    r"(?<![\w])melden\s+sie\s+(?:[\w\-]+\s+){0,4}?(?:schwachstelle|sicherheitslücke)\w*",
    r"(?<![\w])signal(?:er|ez)\s+(?:une\s+|des\s+)?vulnérabilités?(?![\w])",
    r"(?<![\w])(?:kwetsbaarhe\w*\s+(?:[\w\-]+\s+){0,4}?melden|melden\s+van\s+(?:een\s+)?kwetsbaarhe\w*)",
    r"(?<![\w])reportar\s+(?:una\s+)?vulnerabilidad(?:es)?(?![\w])",
    r"(?<![\w])segnalare\s+(?:una\s+)?vulnerabilità(?![\w])",
]), re.I)
CHANNEL_TOKENS = ("hackerone", "bugcrowd", "intigriti", "yeswehack", "huntr", "security", "psirt", "report",
                  "disclos", "vulnerab", "submit", "form", "pgp", "gpg", "advisor")


ARTICLE_PATH_TOKENS = ("news", "blog", "blogs", "press", "newsroom", "article", "articles", "stories", "story",
                       "magazine", "insights", "podcast", "podcasts", "pressreleases", "press-releases")
ARTICLE_LD_TYPES = ("article", "newsarticle", "blogposting", "reportagenewsarticle", "analysisnewsarticle",
                    "opinionnewsarticle", "backgroundnewsarticle", "liveblogposting", "socialmediaposting")
ARTICLE_SLUG_WORDS = 8


def article_url(url):
    """News/article URL by path tokens or an article-length last path segment (>= 8 words)."""
    toks = discovery.path_tokens(url)
    if any(t in ARTICLE_PATH_TOKENS for t in toks):
        return "path token"
    last = [x for x in urlsplit(url).path.split("/") if x]
    if last and len([w for w in re.split(r"[-_+]+", last[-1]) if w]) >= ARTICLE_SLUG_WORDS:
        return "article-length slug"
    return None


def article_doc(doc):
    if (doc.og_type or "").lower().startswith("article"):
        return "og:type=" + doc.og_type
    for t in doc.ld_types:
        if t.lower() in ARTICLE_LD_TYPES:
            return "JSON-LD @type=" + t
    return None


def inside_anchor(doc, at):
    return any(l.offset <= at < l.end for l in doc.links if l.end > l.offset)


def cvd_page_hit(doc):
    contacts = [h for h in find_contacts(doc.text) if h[1] == "email"]
    for m in REPORT_PHRASE.finditer(doc.text):
        at = m.start()
        if inside_anchor(doc, at):
            continue  # v0.2: link text such as a footer "Vulnerability Disclosure Program" is navigation, not a statement
        near = rank_contacts(in_window(contacts, at, 500, 1500), at, SECURITY_ROLE)
        links = [l for l in doc.links if at - 500 <= l.offset <= at + 1500 and not is_self_link(l.href, doc.url)
                 and (l.href.startswith("mailto:") or discovery.href_has_prefix(l.href, CHANNEL_TOKENS))]
        role_links = [l for l in links if SECURITY_ROLE.search(decode_mailto(l.href))]
        # v0.3: an email naming the role wins; then a link naming the role; then the nearest email; then any link.
        if near and near[0][3] == "role_token":
            return {"at": at, "channel": "email", "value": near[0][2], "contact_offset": near[0][0],
                    "pointer_basis": "role_token", "snippet": snippet(doc.text, at)}
        if role_links:
            l = min(role_links, key=lambda x: abs(x.offset - at))
            return {"at": at, "channel": "link", "value": decode_mailto(l.href), "contact_offset": l.offset,
                    "pointer_basis": "role_token", "snippet": snippet(doc.text, at)}
        if near:
            return {"at": at, "channel": "email", "value": near[0][2], "contact_offset": near[0][0],
                    "pointer_basis": "nearest", "snippet": snippet(doc.text, at)}
        if links:
            l = min(links, key=lambda x: abs(x.offset - at))
            return {"at": at, "channel": "link", "value": decode_mailto(l.href), "contact_offset": l.offset,
                    "pointer_basis": "nearest", "snippet": snippet(doc.text, at)}
    return None


def fetch_security_txt(entry_url, rec):
    base = core.origin(entry_url)
    wk = rec.get(urljoin(base, "/.well-known/security.txt"), "security.txt")
    a = assess_security_txt(wk)
    tried = [wk]
    legacy = None
    if wk.observed_absent:  # RFC 9116 §3: legacy top-level location
        legacy = rec.get(urljoin(base, "/security.txt"), "security.txt-legacy")
        tried.append(legacy)
        la = assess_security_txt(legacy)
        if la["conformant"] or (legacy.ok and not core.looks_like_html(legacy.body)):
            a = dict(la, location="legacy /security.txt")
    a.setdefault("location", "/.well-known/security.txt")
    return a, tried


class Cra13Cvd(Predicate):
    METHOD_ID = "csoai.ptp.cra-13-cvd-securitytxt-or-policy"
    VERSION = "0.3.0"
    PROVISION_ID = "32024R2847:13"
    PROVISION_REF = "CRA Art 13(8) with Annex I Part II(5); Art 13(17)"
    TRACE_NAME = "published coordinated vulnerability disclosure contact (RFC 9116 security.txt or CVD page)"
    DESCRIPTION = ("Path A: /.well-known/security.txt (legacy /security.txt on 404) passing the gated RFC "
                   "9116 checks: text/plain, not HTML, HTTPS, >=1 Contact URI, exactly one Expires in RFC "
                   "3339 later than fetch time. Path B: up to 3 pages (security.txt Policy URLs, then "
                   "CVD-anchored links, news/article pages excluded) with a bounded vulnerability-reporting phrase "
                   "outside link anchor text and an email or reporting link within 500/1500 chars.")

    def fixture_cases(self):
        from . import fixtures as F
        return super().fixture_cases() + F.cra13_cvd_cases()

    def evaluate(self, entry_url, rec):
        st, st_recs = fetch_security_txt(entry_url, rec)
        entry = rec.get(entry_url, "entry")
        entry_doc = discovery.doc_from(entry)
        signals = {"security_txt": {k: st.get(k) for k in ("location", "status", "conformant", "checks", "contacts")},
                   "path_fired": None, "cvd_candidates": []}
        evidence = []
        if st["conformant"]:
            signals["path_fired"] = "A:security.txt"
            evidence.append({"url": st["url"], "kind": "security.txt", "contacts": st["contacts"],
                             "expires": st["checks"]["expires"]})
            return DETECTED, signals, evidence, None
        cands = []
        for p in (st.get("checks") or {}).get("policy", [])[:2]:
            if p.lower().startswith("https://"):
                cands.append((core.defrag(p), "security.txt Policy"))
        signals["excluded_articles"] = []
        if entry_doc:
            linked = discovery.pick_links(entry_doc, CVD_LINK, CVD_HREF, 6, exclude={c[0] for c in cands})
            linked += discovery.pick_links(entry_doc, CVD_LINK_GENERIC, (), 3, exclude={c[0] for c in cands} | {c[0] for c in linked})
            for url, how in linked:
                why = article_url(url)
                if why:
                    signals["excluded_articles"].append({"url": url, "how": how, "why": why})
                else:
                    cands.append((url, how))
        selected = []
        for url, how in cands[:3]:
            r = rec.get(url, "cvd-candidate")
            selected.append(r)
            d = discovery.doc_from(r)
            art = article_doc(d) if (d and how != "security.txt Policy") else None
            if art:
                signals["excluded_articles"].append({"url": url, "how": how, "why": art})
            hit = cvd_page_hit(d) if (d and not art) else None
            signals["cvd_candidates"].append({"url": url, "how": how, "status": r.status, "hit": bool(hit), "article": art})
            if hit:
                signals["path_fired"] = "B:cvd-page"
                evidence.append({"url": url, "kind": "cvd_page", "channel": hit["channel"],
                                 "value": hit["value"][:120], "pointer_basis": hit.get("pointer_basis"), "snippet": hit["snippet"]})
                return DETECTED, signals, evidence, None
        # entry page itself may carry the reporting instructions
        if entry_doc and not article_doc(entry_doc):
            hit = cvd_page_hit(entry_doc)
            if hit:
                signals["path_fired"] = "B:entry-page"
                evidence.append({"url": entry_doc.url, "kind": "cvd_page", "channel": hit["channel"],
                                 "value": hit["value"][:120], "pointer_basis": hit.get("pointer_basis"), "snippet": hit["snippet"]})
                return DETECTED, signals, evidence, None
        st_unobserved = [r for r in st_recs if r.unobserved]
        if entry.unobserved and st_unobserved:
            return UNREACHABLE, signals, evidence, "entry document and security.txt both unobservable"
        if entry.unobserved or st_unobserved or any(r.unobserved for r in selected):
            what = [r.requested_url + " -> " + str(r.unobserved_reason) for r in [entry] + st_recs + selected if r.unobserved]
            return UNREACHABLE, signals, evidence, "partial: " + "; ".join(what[:4])
        return NOT_DETECTED, signals, evidence, None


# ----------------------------------------------------------------------------- support period
SUPPORT_LINK = compile_class(
    "support period|end of life|end-of-life|end of support|eol|lifecycle|life cycle|product lifecycle|"
    "supported versions|release schedule|release cycle|security updates|lts|support policy|support lifecycle|"
    "lebenszyklus|cycle de vie|ciclo de vida|ciclo di vita|levenscyclus")
SUPPORT_LINK_GENERIC = compile_class("releases|downloads|versions|release notes")
_MONTHS = ("january|february|march|april|may|june|july|august|september|october|november|december|"
           "jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|"
           "januar|jänner|februar|märz|mai|juni|juli|oktober|dezember|"
           "janvier|février|mars|avril|juin|juillet|août|septembre|octobre|novembre|décembre|"
           "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|dicembre|"
           "enero|febrero|abril|mayo|junio|julio|septiembre|octubre|noviembre|diciembre|"
           "januari|februari|maart|mei|augustus|oktober")
MONTH_YEAR = re.compile(
    r"(?<![\w])(?:(?:\d{1,2}(?:st|nd|rd|th|\.)?\s+)?(?:" + _MONTHS + r")\.?,?\s+(?:\d{1,2},?\s+)?20\d\d"
    r"|20\d\d-(?:0[1-9]|1[0-2])(?:-\d{2})?"
    r"|(?:0?[1-9]|1[0-2])[/.]20\d\d"
    r"|\d{1,2}[./](?:0?[1-9]|1[0-2])[./]20\d\d)(?![\w])", re.I)
YEAR_ONLY = re.compile(r"(?<![\w\-/.])20\d\d(?![\w\-/.])")


# v0.2: explicit end-of-support semantics. Sentence form = term + connector immediately followed by a
# month+year date. Column form = an end-of-support column header (see support_column_hit).
_CONN = r"\s*(?::|–|—|=|\s(?:is|was|will\s+be|are|on|in|at|scheduled\s+for|planned\s+for|set\s+for|expected\s+(?:on|in))(?:\s+(?:on|in|for|at))?)\s*(?:the\s+)?(?:end\s+of\s+)?"
SUPPORT_SENTENCE = re.compile("|".join([
    r"(?<![\w])(?:end[-\s]?of[-\s]?(?:support|life|service\s+life|security\s+support|maintenance|standard\s+support|extended\s+support)|eol)"
    r"(?:\s+date)?(?:\s+(?:of|for)\s+(?:[\w.\-]+\s+){1,4}?)?" + _CONN,
    r"(?<![\w])(?:support(?:ed)?|security\s+(?:support|updates|fixes|patches)|maintenance|maintained|updates|patches)\s+"
    r"(?:(?:is|are|will\s+be|is\s+provided|are\s+provided|will\s+be\s+provided|provided|available|continues?|runs?)\s+)?"
    r"(?:until|through|till|ending|ends?\s+(?:on|in)|end\s+(?:on|in)|ends?:)\s+(?:the\s+)?(?:end\s+of\s+)?",
    r"(?<![\w])support\s+period\s+(?:[\w\-]+\s+){0,4}?(?:ends?|until|through|:)\s*(?:on\s+|in\s+)?(?:the\s+)?",
    r"(?<![\w])reach(?:es|ed)?\s+(?:its\s+)?(?:end[-\s]?of[-\s]?(?:life|support)|eol)\s+(?:on|in)\s+(?:the\s+)?",
    r"(?<![\w])(?:supportzeitraum|support|unterstützung|sicherheitsupdates|wartung)\s+(?:endet|läuft)\s+(?:\w+\s+){0,2}?(?:am|im|bis|zum)?\s*",
    r"(?<![\w])(?:supportende|support-ende|ende\s+des\s+supports)\s*(?::|am|im|ist)?\s*",
    r"(?<![\w])(?:unterstützt|gepflegt)\s+bis\s+(?:zum\s+)?",
    r"(?<![\w])(?:fin\s+(?:du|de)\s+support|fin\s+de\s+vie|fin\s+de\s+(?:la\s+)?maintenance)\s*(?::|le|en|au)?\s*",
    r"(?<![\w])(?:pris\s+en\s+charge|maintenu|supporté)\s+jusqu['’](?:au|en|à)\s*",
    r"(?<![\w])(?:fine\s+del\s+supporto|supportato\s+fino\s+al?|fin\s+del\s+soporte|soportado\s+hasta|einde\s+van\s+(?:de\s+)?ondersteuning|ondersteund\s+tot)\s*(?::|il|el|op)?\s*",
]), re.I)
# Column headers that name an end-of-support date, and other date-column headers (release, updated ...).
EOS_HEADER = compile_class(
    "end of security support|end of standard support|end of extended support|end of support|end of life date|end of life|"
    "projected eol|eol date|eol|security support ends|support ends|support end date|support end|supported until|"
    "end of maintenance|maintenance ends|supportende|ende des supports|fin du support|fin de support|fin de vie|"
    "fine del supporto|fin del soporte|einde van ondersteuning|einde ondersteuning")
DATE_HEADER_OTHER = compile_class(
    "first released|first release|initial release|release date|latest release|last release|last updated|released|"
    "published|ga date|general availability|start date|active support start|maintenance start|"
    "erscheinungsdatum|veröffentlicht|date de sortie|fecha de lanzamiento|data di rilascio")
EOS_DESCRIPTOR_AFTER = re.compile(r"[\s)\]]*(?:versions?|status|branches|products|kernels|"
                                  r"policy|policies|dates|information|notice|software)(?![\w])", re.I)
GAP_VERB = re.compile(r"(?<![\w])(?:is|was|were|are|will|has|have|had|announced|means|reaches|reached|no\s+longer)(?![\w])|[.!?;]\s", re.I)
COLUMN_GAP_MAX = 200


def date_tokens(text, a, b):
    """Dates in text[a:b] in order: (start, end, value, month_year). Year-only tokens are included
    (so column ordinals stay right) but flagged month_year=False."""
    out, spans = [], []
    for m in MONTH_YEAR.finditer(text, a, b):
        out.append((m.start(), m.end(), m.group(0), True))
        spans.append((m.start(), m.end()))
    for m in YEAR_ONLY.finditer(text, a, b):
        if not any(s <= m.start() < e for s, e in spans):
            out.append((m.start(), m.end(), m.group(0), False))
    return sorted(out)


def support_sentence_hit(doc):
    for m in SUPPORT_SENTENCE.finditer(doc.text):
        d = MONTH_YEAR.match(doc.text, m.end())
        if d:
            return {"at": m.start(), "date": d.group(0), "binding": "sentence", "snippet": snippet(doc.text, m.start())}
    return None


def support_column_hit(doc):
    """An end-of-support header followed (<= 200 chars, no verbs or sentence breaks in between) by
    date cells. k = number of other date-column headers before it in the header run; the date at
    ordinal k of the first row is the end-of-support date and must have month+year."""
    t = doc.text
    for m in EOS_HEADER.finditer(t):
        if t[max(0, m.start() - 1):m.start()] in ("[", "(") or t[m.end():m.end() + 1] in ("]", ")"):
            continue  # status tag "[EOL]" or abbreviation "(EOL)"
        if EOS_DESCRIPTOR_AFTER.match(t, m.end()):
            continue  # "EOL Versions", "end-of-life policy": a descriptor, not a date column
        dates = date_tokens(t, m.end(), m.end() + 400)
        if not dates or dates[0][0] - m.end() > COLUMN_GAP_MAX:
            continue
        if GAP_VERB.search(t, m.end(), dates[0][0]):
            continue
        prev = [d for d in date_tokens(t, max(0, m.start() - 150), m.start())]
        run_start = prev[-1][1] if prev else max(0, m.start() - 150)
        k = len(list(DATE_HEADER_OTHER.finditer(t, run_start, m.start())))
        if k >= len(dates):
            continue
        d = dates[k]
        if not d[3]:
            continue
        return {"at": m.start(), "date": d[2], "binding": f"column (date ordinal {k})", "snippet": snippet(t, m.start())}
    return None


def support_hit(doc):
    """(hit, year_only_count). Sentence form first, then column form."""
    hit = support_sentence_hit(doc) or support_column_hit(doc)
    year_only = 0
    if not hit:
        for m in list(SUPPORT_SENTENCE.finditer(doc.text)) + list(EOS_HEADER.finditer(doc.text)):
            if YEAR_ONLY.match(doc.text, m.end()) or YEAR_ONLY.search(doc.text, m.end(), m.end() + 40):
                year_only += 1
    return hit, year_only


class Cra13SupportPeriod(Predicate):
    METHOD_ID = "csoai.ptp.cra-13-support-period-end-date"
    VERSION = "0.3.0"
    PROVISION_ID = "32024R2847:13"
    PROVISION_REF = "CRA Art 13(19)"
    TRACE_NAME = "published support-period end date with at least month and year"
    DESCRIPTION = ("Entry page and up to 3 lifecycle/support-anchored links; a month+year date (names in 6 "
                   "languages, ISO yyyy-mm, mm/yyyy, dd.mm.yyyy) bound to explicit end-of-support semantics: "
                   "term + connector + date in one sentence, or the date at an end-of-support column's ordinal "
                   "position. Bare EOL/LTS tags, 'supported versions', release and last-updated dates do not bind. "
                   "Year-only dates are counted as a signal but do not detect.")

    def fixture_cases(self):
        from . import fixtures as F
        return super().fixture_cases() + F.cra13_support_cases()

    def evaluate(self, entry_url, rec):
        entry = rec.get(entry_url, "entry")
        entry_doc = discovery.doc_from(entry)
        if entry_doc is None:
            r, why = decide(False, entry, [])
            return r, {}, [], why
        docs, selected = [entry_doc], []
        cands = discovery.pick_links(entry_doc, SUPPORT_LINK, ("lifecycle", "eol", "end-of-life", "support-period",
                                                                "supported-versions"), 3,
                                     exclude={entry_doc.url})
        cands += discovery.pick_links(entry_doc, SUPPORT_LINK_GENERIC, (), 3, exclude={entry_doc.url} | {c[0] for c in cands})
        for url, how in cands[:3]:
            r = rec.get(url, "support-candidate")
            selected.append(r)
            d = discovery.doc_from(r)
            if d:
                docs.append(d)
        signals = {"documents_read": [d.url for d in docs], "year_only_mentions": 0}
        for d in docs:
            hit, yo = support_hit(d)
            signals["year_only_mentions"] += yo
            if hit:
                ev = [{"url": d.url, "kind": "support_end_date", "date": hit["date"], "binding": hit["binding"], "snippet": hit["snippet"]}]
                return DETECTED, signals, ev, None
        r, why = decide(False, entry, selected)
        return r, signals, [], why


# ----------------------------------------------------------------------------- importer
IMPORTER = compile_class(
    "importer|imported by|importiert von|importiert durch|importeur|importateur|importé par|importatore|"
    "importato da|importador|importado por|geïmporteerd door|importer of record|eu importer|"
    "importer in the eu|importer details|importer information")
IMPORTER_LINK = compile_class(
    "importer|product safety|safety information|product safety information|gpsr|manufacturer information|"
    "responsible person|herstellerinformation*|produktsicherheit|sécurité des produits|sicurezza del prodotto|"
    "seguridad del producto|productveiligheid")


def importer_hit(doc):
    contacts = find_contacts(doc.text)
    for m in IMPORTER.finditer(doc.text):
        at = m.start()
        win = in_window(contacts, at, 0, 500)
        postal = [h for h in win if h[1] == "postal"]
        digital = [h for h in win if h[1] in ("email", "web")]
        if postal and digital:
            from .gdpr import LEGAL_ENTITY
            ent = LEGAL_ENTITY.search(doc.text, at, at + 300)
            return {"at": at, "postal": postal[0][2], "digital": digital[0][2],
                    "entity_form": ent.group(0) if ent else None, "snippet": snippet(doc.text, at, 160)}
    return None


class Cra19Importer(Predicate):
    METHOD_ID = "csoai.ptp.cra-19-importer-contact"
    VERSION = "0.3.0"
    PROVISION_ID = "32024R2847:19"
    PROVISION_REF = "CRA Art 19(4)"
    TRACE_NAME = "importer name with postal address and digital contact on a product page"
    DESCRIPTION = ("Input page plus up to 2 importer/product-safety-anchored links; a bounded importer "
                   "term followed within 500 chars by a postal address (street+number within 200 chars "
                   "of a postcode) and an email or web address.")

    def fixture_cases(self):
        from . import fixtures as F
        return super().fixture_cases() + F.cra19_cases()

    def evaluate(self, entry_url, rec):
        entry = rec.get(entry_url, "entry")
        entry_doc = discovery.doc_from(entry)
        if entry_doc is None:
            r, why = decide(False, entry, [])
            return r, {}, [], why
        docs, selected = [entry_doc], []
        for url, how in discovery.pick_links(entry_doc, IMPORTER_LINK, ("importer", "gpsr", "product-safety"), 2,
                                             exclude={entry_doc.url}):
            r = rec.get(url, "importer-candidate")
            selected.append(r)
            d = discovery.doc_from(r)
            if d:
                docs.append(d)
        signals = {"documents_read": [d.url for d in docs]}
        for d in docs:
            hit = importer_hit(d)
            if hit:
                ev = [dict({"url": d.url, "kind": "importer_contact"}, **{k: v for k, v in hit.items() if k != "at"})]
                return DETECTED, signals, ev, None
        r, why = decide(False, entry, selected)
        return r, signals, [], why
