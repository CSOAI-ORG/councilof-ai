"""Shared machinery for public-trace predicates (csoai.public-trace-measurement/0.1; package v0.2.0).

Measurement only. A predicate reports whether a bounded, documented pattern was
observed in the public bytes it fetched. It never states compliance or
non-compliance. Output wording: DETECTED / "not detected by method <id>" /
UNREACHABLE. No model grading anywhere; stdlib + requests only.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlsplit, urlunsplit

SCHEMA = "csoai.public-trace-measurement/0.1"
DETECTED = "DETECTED"
NOT_DETECTED = "NOT_DETECTED_BY_METHOD"
UNREACHABLE = "UNREACHABLE"
RESULTS = (DETECTED, NOT_DETECTED, UNREACHABLE)

MAX_BYTES = 3_000_000
TIMEOUT = (10, 25)  # connect, read (seconds)
OBSERVED_ABSENT_STATUSES = (404, 410)  # an HTTP answer that is itself an observation
NO_CONTENT_STATUSES = (202, 204)       # v0.3: 2xx answers that carry no representation of the resource

DISCLAIMER = (
    "Measurement of public web traces only. DETECTED means the documented pattern was "
    "observed in the fetched bytes; NOT_DETECTED_BY_METHOD means this method did not "
    "observe it (the trace may exist elsewhere, behind JavaScript, in another language "
    "or on a page the method did not visit). Neither is a legal finding, a compliance "
    "or non-compliance statement, a certification or a grade. counsel_confirmed=false."
)


def utcnow() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------- fetch
@dataclass
class FetchRecord:
    requested_url: str
    final_url: Optional[str] = None
    status: Optional[int] = None
    content_type: Optional[str] = None
    sha256: Optional[str] = None
    bytes: int = 0
    truncated: bool = False
    fetched_at: str = field(default_factory=utcnow)
    error: Optional[str] = None
    redirects: List[str] = field(default_factory=list)
    role: str = ""
    body: bytes = b""
    parse_error: Optional[str] = None   # v0.2: set when a 2xx body could not be turned into text (e.g. PDF, no extractor)

    @property
    def ok(self) -> bool:
        return self.error is None and self.status is not None and 200 <= self.status < 300

    @property
    def observed_absent(self) -> bool:
        """The server answered and said the resource does not exist."""
        return self.error is None and self.status in OBSERVED_ABSENT_STATUSES

    @property
    def empty_body(self) -> bool:
        """v0.3: a 2xx answer with no bytes, or only whitespace (e.g. a bot challenge answering 202 with 0 bytes)."""
        return self.ok and not self.body.strip()

    @property
    def unobserved(self) -> bool:
        """Neither content nor an explicit absence: transport error, 401/403/429/5xx...
        v0.2: also a 2xx body the method could not read (parse_error), e.g. a PDF it could not extract.
        v0.3: also 202/204 and any 2xx with an empty body. The method saw nothing, so it cannot say NOT_DETECTED."""
        return ((not self.ok and not self.observed_absent) or bool(self.parse_error)
                or (self.ok and self.status in NO_CONTENT_STATUSES) or self.empty_body)

    @property
    def unobserved_reason(self) -> Optional[str]:
        if not self.unobserved:
            return None
        if self.error:
            return self.error
        if self.parse_error:
            return self.parse_error
        if self.ok and self.status in NO_CONTENT_STATUSES:
            return f"HTTP {self.status} carries no content"
        if self.empty_body:
            return f"HTTP {self.status} with an empty body"
        return f"HTTP {self.status}"

    def text(self) -> str:
        cs = "utf-8"
        m = re.search(r"charset=([\w\-]+)", self.content_type or "", re.I)
        if m:
            cs = m.group(1)
        try:
            return self.body.decode(cs, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "requested_url": self.requested_url,
            "final_url": self.final_url,
            "status": self.status,
            "content_type": self.content_type,
            "sha256": self.sha256,
            "bytes": self.bytes,
            "truncated": self.truncated,
            "fetched_at": self.fetched_at,
            "redirects": self.redirects,
            "error": self.error,
            "parse_error": self.parse_error,
        }


class HttpFetcher:
    """requests-based fetcher. Default library User-Agent (not spoofed). One GET per
    URL per fetcher instance (memoised), body capped at MAX_BYTES, redirects followed."""

    def __init__(self, timeout=TIMEOUT, max_bytes=MAX_BYTES):
        import requests  # local import keeps hermetic tests independent of network stack

        self.session = requests.Session()
        self.timeout = timeout
        self.max_bytes = max_bytes
        self._cache: Dict[str, FetchRecord] = {}

    def get(self, url: str) -> FetchRecord:
        if url in self._cache:
            return self._cache[url]
        rec = FetchRecord(requested_url=url)
        try:
            r = self.session.get(url, timeout=self.timeout, stream=True, allow_redirects=True)
            buf = bytearray()
            for chunk in r.iter_content(65536):
                buf.extend(chunk)
                if len(buf) > self.max_bytes:
                    rec.truncated = True
                    buf = buf[: self.max_bytes]
                    break
            r.close()
            rec.final_url = r.url
            rec.status = r.status_code
            rec.content_type = r.headers.get("Content-Type")
            rec.redirects = [h.url for h in r.history]
            rec.body = bytes(buf)
        except Exception as e:  # requests.RequestException and decode errors
            rec.error = f"{type(e).__name__}: {str(e)[:240]}"
        rec.fetched_at = utcnow()
        rec.bytes = len(rec.body)
        rec.sha256 = sha256_hex(rec.body) if rec.error is None else None
        self._cache[url] = rec
        return rec


class StubFetcher:
    """Hermetic fetcher for fixtures. pages: url -> (status, content_type, body:str).
    Any host ending in '.invalid' (RFC 2606) raises a connection error. Unknown URLs 404."""

    def __init__(self, pages: Dict[str, Tuple[int, str, str]]):
        self.pages = pages
        self._cache: Dict[str, FetchRecord] = {}

    def get(self, url: str) -> FetchRecord:
        if url in self._cache:
            return self._cache[url]
        rec = FetchRecord(requested_url=url)
        host = urlsplit(url).hostname or ""
        if host.endswith(".invalid"):
            rec.error = "StubConnectionError: name resolution failed (fixture)"
        else:
            status, ctype, body = self.pages.get(url, (404, "text/html; charset=utf-8", "<h1>Not Found</h1>"))
            rec.final_url, rec.status, rec.content_type = url, status, ctype
            rec.body = body if isinstance(body, bytes) else body.encode("utf-8")
            rec.bytes = len(rec.body)
            rec.sha256 = sha256_hex(rec.body)
        self._cache[url] = rec
        return rec


# --------------------------------------------------------------------------- targets
def normalise_target(target: str) -> str:
    """'example.com' -> 'https://example.com/'. URLs are kept (fragment dropped)."""
    t = target.strip()
    if not re.match(r"^https?://", t, re.I):
        t = "https://" + t
    p = urlsplit(t)
    path = p.path or "/"
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, ""))


def origin(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def defrag(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, p.path or "/", p.query, ""))


def site_key(url: str) -> str:
    """Crude registrable-domain key: last two labels (last three for co.uk-style
    ccTLD second levels). Used only to prefer same-site candidate links."""
    host = (urlsplit(url).hostname or "").lower()
    labels = host.split(".")
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in {"co", "com", "org", "ac", "gov", "net"}:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


# --------------------------------------------------------------------------- HTML -> visible text
_SKIP = {"script", "style", "noscript", "template", "svg", "iframe", "object", "canvas"}
_BLOCK = {"p", "div", "br", "li", "ul", "ol", "tr", "td", "th", "table", "section", "article",
          "header", "footer", "nav", "main", "aside", "h1", "h2", "h3", "h4", "h5", "h6",
          "address", "dd", "dt", "dl", "form", "blockquote", "pre", "hr", "title", "option"}


@dataclass
class Link:
    href: str          # absolute, defragmented (or mailto:)
    text: str          # visible anchor text
    offset: int        # character offset of the anchor in Doc.text
    end: int = -1      # v0.2: character offset where the anchor text ends in Doc.text


@dataclass
class Doc:
    url: str
    text: str                       # visible text, whitespace collapsed, original case
    headings: str                   # <title> + h1 text (page self-identification)
    links: List[Link]
    blocks: List[int] = field(default_factory=list)    # v0.2: offsets of block-element boundaries
    og_type: str = ""                                   # v0.2: <meta property="og:type">
    ld_types: List[str] = field(default_factory=list)  # v0.2: JSON-LD "@type" values
    kind: str = "html"                                  # "html" | "pdf"


class _Visible(HTMLParser):
    def __init__(self, base: str):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.parts: List[str] = []
        self.len = 0
        self.skip = 0
        self.links: List[Link] = []
        self._a: Optional[Tuple[str, int, List[str]]] = None
        self._h = 0
        self.heads: List[str] = []
        self.blocks: List[int] = []
        self.og_type = ""
        self._ld = False
        self.ld_buf: List[str] = []

    def _emit(self, s: str):
        self.parts.append(s)
        self.len += len(s)

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "meta":
            a = dict(attrs)
            if (a.get("property") or a.get("name") or "").lower() == "og:type":
                self.og_type = (a.get("content") or "").strip()
        if tag in _SKIP:
            self.skip += 1
            if tag == "script" and "ld+json" in (dict(attrs).get("type") or "").lower():
                self._ld = True
            return
        if self.skip:
            return
        if tag in _BLOCK:
            self._emit(" \n ")
            self.blocks.append(self.len)
        if tag in ("title", "h1"):
            self._h += 1
        if tag == "a":
            href = (dict(attrs).get("href") or "").strip()
            if href.lower().startswith("mailto:"):
                # inline the address so proximity rules can see it (documented in README)
                addr = href[7:].split("?")[0]
                self._emit(f" <{addr}> ")
                self._a = ("mailto:" + addr, self.len, [])
            elif href and not href.lower().startswith(("javascript:", "#", "tel:", "data:")):
                self._a = (defrag(urljoin(self.base, href)), self.len, [])

    def handle_startendtag(self, tag, attrs):
        if tag.lower() in _SKIP:
            return
        self.handle_starttag(tag, attrs)
        if tag.lower() == "a":
            self.handle_endtag("a")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in _SKIP:
            self.skip = max(0, self.skip - 1)
            if tag == "script":
                self._ld = False
            return
        if self.skip:
            return
        if tag == "a" and self._a is not None:
            href, off, txt = self._a
            self.links.append(Link(href=href, text=re.sub(r"\s+", " ", "".join(txt)).strip(), offset=off, end=self.len))
            self._a = None
        if tag in ("title", "h1"):
            self._h = max(0, self._h - 1)
        if tag in _BLOCK:
            self._emit(" \n ")
            self.blocks.append(self.len)

    def handle_data(self, data):
        if self.skip:
            if self._ld:
                self.ld_buf.append(data)
            return
        self._emit(data)
        if self._a is not None:
            self._a[2].append(data)
        if self._h:
            self.heads.append(data)


def parse_html(url: str, html_text: str) -> Doc:
    p = _Visible(url)
    try:
        p.feed(html_text)
        p.close()
    except Exception:
        pass
    raw = "".join(p.parts)
    out, mapping, prev_space = [], [], False
    for ch in raw:  # collapse whitespace, keep an offset map so link offsets stay valid
        mapping.append(len(out))
        if ch.isspace():
            if not prev_space:
                out.append(" ")
            prev_space = True
        else:
            out.append(ch)
            prev_space = False
    text = "".join(out)
    mp = lambda o: mapping[o] if o < len(mapping) else len(text)
    links = [Link(l.href, l.text, mp(l.offset), mp(l.end) if l.end >= 0 else -1) for l in p.links]
    ld = re.findall(r'"@type"\s*:\s*\[?\s*"([A-Za-z]+)"', "".join(p.ld_buf))
    return Doc(url=url, text=text, headings=re.sub(r"\s+", " ", " ".join(p.heads)).strip(), links=links,
               blocks=sorted(set(mp(b) for b in p.blocks)), og_type=p.og_type, ld_types=ld)


# --------------------------------------------------------------------------- PDF -> text (v0.2)
PDFTOTEXT_CANDIDATES = ("/opt/homebrew/bin/pdftotext", "/usr/local/bin/pdftotext", "/usr/bin/pdftotext")
_PDF_INFO: Dict[str, Optional[str]] = {}


def pdftotext_path() -> Optional[str]:
    if "path" not in _PDF_INFO:
        p = shutil.which("pdftotext") or next((c for c in PDFTOTEXT_CANDIDATES if os.path.exists(c)), None)
        _PDF_INFO["path"] = p
    return _PDF_INFO["path"]


def _pypdf():
    try:
        import pypdf  # optional dependency (v0.3)
        return pypdf
    except Exception:
        return None


def pdf_extractor_info() -> str:
    """'pdftotext <version>', 'pypdf <version>' or 'absent'. Recorded in every method block: PDF results depend on it."""
    v = _pdftotext_info()
    if v != "absent":
        return v
    pp = _pypdf()
    return f"pypdf {getattr(pp, '__version__', 'unknown-version')}" if pp else "absent"


def _pdftotext_info() -> str:
    if "version" not in _PDF_INFO:
        p = pdftotext_path()
        v = "absent"
        if p:
            try:
                r = subprocess.run([p, "-v"], capture_output=True, text=True, timeout=10)
                m = re.search(r"pdftotext version ([\w.\-]+)", (r.stderr or "") + (r.stdout or ""))
                v = "pdftotext " + (m.group(1) if m else "unknown-version")
            except Exception as e:  # pragma: no cover
                v = f"absent ({type(e).__name__})"
        _PDF_INFO["version"] = v
    return _PDF_INFO["version"]


def is_pdf(rec: FetchRecord) -> bool:
    ct = (rec.content_type or "").lower()
    return "application/pdf" in ct or rec.body[:5] == b"%PDF-"


def pdf_to_text(body: bytes) -> Tuple[Optional[str], Optional[str]]:
    """(text, None) or (None, reason). Uses the external pdftotext (poppler) if present; never
    guesses. Paragraph breaks (blank lines) are kept as block boundaries by the caller."""
    p = pdftotext_path()
    if not p:
        pp = _pypdf()
        if not pp:
            return None, "pdf not parsed: neither pdftotext nor pypdf is available on this host"
        try:
            import io
            reader = pp.PdfReader(io.BytesIO(body))
            pages = [(pg.extract_text() or "") for pg in reader.pages[:60]]
            text = "\n\n".join(pages)
            if not text.strip():
                return None, "pdf not parsed: pypdf extracted no text (scanned or image-only PDF)"
            return text, None
        except Exception as e:
            return None, f"pdf not parsed: pypdf {type(e).__name__}"
    fd, path = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(body)
        r = subprocess.run([p, "-enc", "UTF-8", "-q", path, "-"], capture_output=True, timeout=60)
        if r.returncode != 0:
            return None, f"pdf not parsed: pdftotext exit {r.returncode}"
        return r.stdout.decode("utf-8", errors="replace"), None
    except Exception as e:
        return None, f"pdf not parsed: {type(e).__name__}"
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def pdf_doc(url: str, text: str) -> Doc:
    """Doc from pdftotext output: whitespace collapsed; blank-line paragraph breaks become blocks;
    headings = the first 300 characters (a PDF has no <title>/<h1> this method trusts); no links."""
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n|\f", text)]
    out, blocks = "", []
    for p in paras:
        if not p:
            continue
        if out:
            out += " "
            blocks.append(len(out))
        out += p
    return Doc(url=url, text=out, headings=out[:300], links=[], blocks=blocks, kind="pdf")


# --------------------------------------------------------------------------- sentences (v0.2)
_SENT_END = re.compile(r"[.!?;](?=\s+[\"“„(]?[A-ZÄÖÜÉ0-9])")
_ABBREV = re.compile(r"(?:(?<![\w])[A-Za-z]|S\.A|B\.V|N\.V|Inc|Ltd|Co|Corp|No|Nr|Art|St|Dr|Mr|Mrs|Ms|e\.g|i\.e|etc|vs|approx|Abs|Str|bzw|ca)$")


def sentence_bounds(doc: Doc, at: int, cap: int = 400) -> Tuple[int, int]:
    """Start/end offsets of the sentence around `at`: bounded by sentence punctuation (not after a
    common abbreviation or legal-form dot), by block-element boundaries, and by `cap` chars."""
    t = doc.text
    a, b = max(0, at - cap), min(len(t), at + cap)
    start = a
    for m in _SENT_END.finditer(t, a, min(len(t), at + 4)):   # endpos past `at` so the look-ahead can see it
        if m.start() >= at:
            break
        if not _ABBREV.search(t[max(0, m.start() - 8):m.start()]):
            start = m.end()
    end = b
    for m in _SENT_END.finditer(t, at, b):
        if not _ABBREV.search(t[max(0, m.start() - 8):m.start()]):
            end = m.start() + 1
            break
    for o in doc.blocks:
        if start < o <= at:
            start = o
        elif at < o < end:
            end = o
            break
    return start, end


def looks_like_html(body: bytes) -> bool:
    head = body[:1024].lstrip().lower()
    return head.startswith(b"<!doctype") or b"<html" in head or b"<head" in head or b"<body" in head


def is_html_response(rec: FetchRecord) -> bool:
    ct = (rec.content_type or "").lower()
    return "html" in ct or (not ct and looks_like_html(rec.body))


# --------------------------------------------------------------------------- bounded patterns
L = r"(?<![\w])"
R = r"(?:s|es|ed|ing)?(?![\w])"


def compile_class(alternatives: str, flags=re.I) -> "re.Pattern":
    """Bounded alternatives (port of presence-v2 compileClass). Every alternative gets a
    left word boundary; a right boundary (+ s/es/ed/ing) unless it ends with '*'
    (explicit stem). ' ' matches any whitespace run, '-' matches hyphen/space/nothing.
    Everything else is literal."""
    parts = []
    for a in [x.strip() for x in alternatives.split("|") if x.strip()]:
        stem = a.endswith("*")
        body = a[:-1] if stem else a
        rx = ""
        for ch in body:
            if ch == " ":
                rx += r"\s+"
            elif ch == "-":
                rx += r"[-\s]?"
            else:
                rx += re.escape(ch)
        lead = L if re.match(r"\w", body) else ""
        tail = "" if stem or not re.search(r"\w$", body) else R
        parts.append(lead + rx + tail)
    return re.compile("(?:" + "|".join(parts) + ")", flags)


EMAIL = re.compile(r"(?<![\w.%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![\w-])")
EMAIL_OBF = re.compile(r"(?<![\w])[a-z0-9._%+-]{1,64}\s?[\[\(]\s?at\s?[\]\)]\s?[a-z0-9-]{1,63}(?:\s?(?:[\[\(]\s?dot\s?[\]\)]|\.)\s?[a-z0-9-]{1,63})+", re.I)
EMAIL_CF = re.compile(r"\[email(?:\s|&#160;|\u00a0)protected\]", re.I)  # v0.3: Cloudflare email-protection placeholder
CA_POSTCODE = re.compile(r"(?<![\w])[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z]\s?\d[ABCEGHJ-NPRSTV-Z]\d(?![\w])")
FR_CEDEX = re.compile(r"(?<![\w])\d{5}\s+[A-ZÀ-Ý][\w'\-]+(?:\s+[A-Za-zÀ-ÿ'\-]+){0,3}\s+cedex(?:\s+\d{1,2})?(?![\w])", re.I)
WEB_ADDR = re.compile(r"(?<![\w@./])(?:https?://|www\.)[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", re.I)
# Postcode + capitalised city (DE/FR/IT/ES/NL/AT/BE/DK...), optional country prefix (D-80333).
POSTCODE_CITY = re.compile(r"(?<![\w\-])(?:[A-Z]{1,2}-)?\d{4,5}(?:\s?[A-Z]{2})?\s+[A-ZÄÖÜÉÈÀ][A-Za-zÀ-ÿß'\-]{2,}")
UK_POSTCODE = re.compile(r"(?<![\w])[A-Z]{1,2}\d[A-Z\d]?\s\d[A-Z]{2}(?![\w])")
US_ZIP = re.compile(r"(?<![\w])(?:A[LKZR]|C[AOT]|DE|DC|FL|GA|HI|I[DLNA]|K[SY]|LA|M[EDAINSOT]|N[EVHJMYCD]|O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[TA]|W[AVIY]),?\s\d{5}(?:-\d{4})?(?![\w])")
_STREET_WORD = (r"(?:[\wÀ-ÿß\-]*(?:straße|strasse|str\.|weg|platz|allee|gasse|damm|ufer|laan|straat|gracht|plein|kade|vej|gade|markt|steenweg|dreef|kaai|plaats)"
                r"|street|st\.|road|rd\.|avenue|ave\.|boulevard|blvd\.?|lane|drive|place|square|suite|rue|chemin|quai|via|viale|piazza|corso|calle|avenida|plaza|paseo|rua|ulica|ul\.)")
STREET_NUMBER = re.compile(
    r"(?<![\w])(?:" + _STREET_WORD + r"\s{0,2}\d{1,4}[a-zA-Z]?(?![\w])"               # Hauptstraße 5 / Via Roma 1 (via+name below)
    r"|" + _STREET_WORD + r"\s+(?:[A-ZÀ-Ý][\wÀ-ÿ'\-]+\s+){1,3}\d{1,4}[a-zA-Z]?(?![\w])"   # Via Roma 1 / Calle Mayor 3
    r"|\d{1,4}[a-zA-Z]?,?\s+(?:[\wÀ-ÿ'\-]+\s+){0,3}" + _STREET_WORD + r"(?![\w]))",     # 12 Baker Street / 5 rue de la Paix
    re.I,
)


def find_contacts(text: str) -> List[Tuple[int, str, str]]:
    """Contact-detail hits as (offset, kind, matched text); kinds: email, postal, web.
    postal = a street+number match within 200 chars of a postcode(+city) match."""
    hits = [(m.start(), "email", m.group(0)) for m in EMAIL.finditer(text)]
    hits += [(m.start(), "email", m.group(0)) for m in EMAIL_OBF.finditer(text)]
    hits += [(m.start(), "email", m.group(0)) for m in EMAIL_CF.finditer(text)]
    hits += [(m.start(), "web", m.group(0)) for m in WEB_ADDR.finditer(text)]
    streets = list(STREET_NUMBER.finditer(text))
    codes = (list(POSTCODE_CITY.finditer(text)) + list(UK_POSTCODE.finditer(text)) + list(US_ZIP.finditer(text))
             + list(CA_POSTCODE.finditer(text)) + list(FR_CEDEX.finditer(text)))
    for s in streets:
        for c in codes:
            if abs(c.start() - s.start()) <= 200:
                a, b = sorted((s.start(), c.end()))
                hits.append((a, "postal", text[a:min(b, a + 160)]))
                break
    return sorted(hits)


def in_window(hits, centre: int, before: int, after: int, kinds=None):
    return [h for h in hits if centre - before <= h[0] <= centre + after and (kinds is None or h[1] in kinds)]


def rank_contacts(hits, centre: int, role_rx=None):
    """v0.3 evidence pointer: among contacts already inside the window, prefer one whose value carries
    the role (e.g. security@, dpo@, privacy@), then the nearest one to the term. Returns a list of
    (offset, kind, value, basis) in that order."""
    def key(h):
        role = bool(role_rx and role_rx.search(h[2]))
        return (0 if role else 1, abs(h[0] - centre), h[0])
    out = []
    for h in sorted(hits, key=key):
        out.append((h[0], h[1], h[2], "role_token" if role_rx and role_rx.search(h[2]) else "nearest"))
    return out


def is_self_link(href: str, doc_url: str) -> bool:
    """A link that points back at the page itself (table of contents, '#top', the same URL)."""
    return defrag(href) == defrag(doc_url)


def decode_mailto(href: str) -> str:
    """mailto:security%40python.org -> mailto:security@python.org"""
    from urllib.parse import unquote
    return unquote(href) if href.lower().startswith("mailto:") else href


def snippet(text: str, at: int, radius: int = 110) -> str:
    a, b = max(0, at - radius), min(len(text), at + radius)
    return ("…" if a else "") + text[a:b].strip() + ("…" if b < len(text) else "")


# --------------------------------------------------------------------------- result
class SelfTestFailed(RuntimeError):
    """Raised when the discriminating self-test fails: the predicate refuses to measure."""


def method_block(pred) -> dict:
    """source_sha256 = sha256 over the source of core, base, discovery, fixtures and the
    predicate's own module, joined by newlines, in that order."""
    import importlib
    import inspect
    import sys

    srcs = []
    for modname in (__name__, "public_trace_predicates.base", "public_trace_predicates.discovery",
                    "public_trace_predicates.fixtures", pred.__class__.__module__):
        mod = sys.modules.get(modname) or importlib.import_module(modname)
        try:
            srcs.append(inspect.getsource(mod).encode("utf-8") if mod else b"")
        except (OSError, TypeError):
            srcs.append(b"")
    return {
        "id": pred.METHOD_ID,
        "version": pred.VERSION,
        "source_sha256": sha256_hex(b"\n".join(srcs)),
        "description": pred.DESCRIPTION,
        "pdf_extractor": pdf_extractor_info(),
    }


def build_result(pred, target, result, signals, evidence, fetches, started, reason=None, self_test=None):
    assert result in RESULTS
    mid = f"{pred.METHOD_ID}@{pred.VERSION}"
    statement = {
        DETECTED: f"{pred.TRACE_NAME}: detected by method {mid}",
        NOT_DETECTED: f"{pred.TRACE_NAME}: not detected by method {mid}",
        UNREACHABLE: f"{pred.TRACE_NAME}: not observable, target unreachable for method {mid}",
    }[result]
    return {
        "schema": SCHEMA,
        "predicate": {
            "provision_id": pred.PROVISION_ID,
            "provision_ref": pred.PROVISION_REF,
            "trace": pred.TRACE_NAME,
        },
        "method": method_block(pred),
        "input": target,
        "result": result,
        "statement": statement,
        "reason": reason,
        "signals": signals,
        "evidence": evidence,
        "fetches": [f.to_dict() for f in fetches],
        "started_at": started,
        "finished_at": utcnow(),
        "self_test": self_test,
        "counsel_confirmed": False,
        "disclaimer": DISCLAIMER,
    }
