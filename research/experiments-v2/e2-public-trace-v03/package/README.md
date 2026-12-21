# public-trace-predicates v0.3.0 — DRAFT, counsel_confirmed=false

Deterministic, re-runnable public-trace predicates for GDPR `32016R0679:13`, `:14`, `:37` and CRA
`32024R2847:13`, `:19`. Python 3.9+, standard library + `requests`; optional external `pdftotext` (poppler) for PDF
notices. No model grading.

**Measurement only.** `DETECTED` ≠ compliant, and `NOT_DETECTED_BY_METHOD` ≠ non-compliant. The statement field
always reads "… detected by method X" or "… not detected by method X".

```
python -m public_trace_predicates selftest                    # exit 2 if any fixture fails (113 cases)
python -m public_trace_predicates run all example.com --out m.json
python -m unittest discover -s tests -v                       # 50 tests (1 live: .invalid host)
```

## What changed from v0.1.0 (and why)
Development data for v0.2.0 was **only** the held-out-v1 audit notes (22 Nov 2026: 7 FALSE detections, 4 sampled
misses) and the page text the v1 run saved. Every FALSE and every miss has a fixture named `v1_*`. Each `v1_*` FALSE
fixture is DETECTED by v0.1.0 and NOT_DETECTED by v0.2.0. Each fixed miss is the reverse. This was checked by running
the v0.1.0 code on the v0.2.0 fixture set. Two `v1_*` rows keep their result by design (see "kept limitations").

| v1 failure | v0.2.0 rule |
|---|---|
| gdpr-14 Santander: "When personal data are obtained through third parties, the source …" inside a list of Art-14 information items | A source statement must be first-person ("we", or the alias the notice defines, e.g. "ABI") obtain/receive/collect … data … from third parties/partners/public sources; or third parties providing data **to us**; or a passive "data is obtained from …" sentence; or a `Sources of personal data:` heading with a source type. It is **rejected** when the sentence is conditional (when/where/if/insofar/wenn/soweit/lorsque/si/quando/cuando…), negated, uses rights or template wording ("right to", "the source from which"), or sits within 400 chars after ≥2 Art 13/14 information-item phrases. The standalone phrase "publicly available sources" no longer counts. Rejections are listed in `signals.per_notice[].source_rejected`. |
| gdpr-13/14 GitLab: the DPF "Onward Transfer Liability … responsible for the processing" clause was read as a controller identification | A controller-term hit no longer counts when its sentence mentions onward transfer / DPF / Data Privacy Framework / Privacy Shield / agent / liability. It also does not count when the sentence names another party before the term (customer, enterprise, client, merchant, employer, third party, partner, vendor…), or when "another/other/any" directly precedes it ("transfer that data to another data controller"). |
| gdpr-13 AB InBev: controller identified as `ANHEUSER-BUSCH INBEV SA/NV … Grote Markt 1, 1000 Brussels … ("ABI", "we", "our" or "us")` without the word "controller" | **Alternative identification** (`identified_by: self_identification`): a definition that makes a legal entity "we/us/our", either `("X", "we", …)` / `(sometimes referred to by "we" …)` or hereinafter/nachfolgend/ci-après forms. A legal-entity form must end within 400 chars before the definition. A **postal address** is also required (email alone is not enough), within −600/+1500 of the definition or anywhere after the entity's own name (≤120 chars before the address). `Markt`, `steenweg`, `dreef` and `kaai` were added to the street words. `SA` and `GIE` were added to the legal forms. |
| gdpr-13 nodejs.org: the notice is a PDF | `discovery.doc_from` sends `application/pdf` / `%PDF-` bodies through `pdftotext -enc UTF-8` when it is on PATH or in /opt/homebrew/bin, /usr/local/bin, /usr/bin. Headings = the first 300 chars. Without pdftotext the record gets `parse_error` and counts as unobservable, so the result is UNREACHABLE with the reason; it is never silently NOT_DETECTED. `method.pdf_extractor` records `pdftotext <version>` or `absent`. |
| cra-13-cvd BBVA: path B fired on a news article reached via href token "security": the footer anchor "Vulnerability Disclosure Program" + a whistleblowing link | Path B never reads news/article pages: path tokens news/blog/press/newsroom/article(s)/stories/story/magazine/insights/podcast, a last path segment of ≥8 words, `og:type=article*`, or a JSON-LD Article/NewsArticle/BlogPosting type. security.txt `Policy:` URLs are exempt. A reporting phrase that lies inside link anchor text is ignored. Exclusions are listed in `signals.excluded_articles`. |
| support-period kernel.org `7.2.15 [EOL] 2026-11-01`; nodejs.org "EOL Versions … Last updated"; postgresql.org "Supported Versions: Current" next to a release date; python.org weak TRUE that extracted the planned first-release date | A date binds only to explicit end-of-support semantics. **Sentence form**: term + connector + date, e.g. "supported until 30 June 2031", "end of life: March 2027", "reaches EOL on …", "Der Supportzeitraum endet am 31.12.2030". **Column form**: an end-of-support column header (End of support, Projected EOL, EOL date, Support ends…) followed within 200 chars, with no verbs or sentence breaks in between, by dates. The date is taken at that header's ordinal among the date-column headers (Released, First released, Last updated…), and it must have month+year. Bare `[EOL]`/`(EOL)` tags, descriptors ("EOL Versions", "end-of-life policy"), `LTS` and "supported versions" no longer bind. Evidence records `binding`. |

**Kept limitations (fixtures assert the v0.1 outcome):** `v1_adyen_group_level_no_legal_form_in_definition`
(the entity defined as "we" is "Adyen and its group companies", with no legal form; contact >10k chars from the
controller term) and `v1_mozilla_dpo_only_as_email_local_part` (DPO only inside `dpo@…`, which is excluded by design).

All method versions are now `0.2.0`, and every `source_sha256` changed (core, base, discovery, fixtures and every predicate
module changed). The output schema id is unchanged (`csoai.public-trace-measurement/0.1`). The new fields are additive:
`method.pdf_extractor`, `fetches[].parse_error`, `evidence[].identified_by`/`binding`, `signals.excluded_articles`,
`signals.per_notice[].format/identified_by/source_rejected`.

## Shared rules (all predicates)
* **Corpus**: visible text only. The parser (`html.parser`) drops `script, style, noscript, template,
  svg, iframe, object, canvas` and comments, and decodes entities. `<a href="mailto:x">` inlines `<x>`
  at the anchor position so proximity rules can see it. Link targets are matched by **path tokens**
  (split on non-alphanumerics), never by raw-HTML substring.
* **Bounded patterns**: `compile_class` ports presence-v2. Every alternative gets a left word boundary
  and a right boundary allowing `s|es|ed|ing`, unless it ends in `*` (explicit stem). There are no
  bare short substrings (`act`, `api`). `dpo`, `lts` and `eol` are whole tokens only.
* **Contact detail**: email (plain or `[at]`-obfuscated), or **postal address** = a street+number
  match (DE/NL/DK compounds, street/road/rue/via/calle…) within 200 chars of a postcode+city (4–5 digit
  EU form, UK or US ZIP). Web address (`https://`/`www.`) counts only where stated.
* **Fetch**: `requests`, default User-Agent (deliberately not spoofed), redirects followed, 3 MB cap,
  timeout 10 s connect / 25 s read, one GET per URL per run (memoised across predicates).
* **Tri-state (fail-closed)**: `DETECTED` if the rule fires on any fetched document. Otherwise
  `UNREACHABLE` if the entry document, or **any document the method selected**, could not be observed
  (transport error, or an HTTP status other than 2xx/404/410; an entry 404 also counts; v0.2: or a 2xx body the method
  could not read, i.e. a PDF when pdftotext is absent, recorded as `fetches[].parse_error`). Otherwise
  `NOT_DETECTED_BY_METHOD`. A 404/410 on a guessed path or on security.txt is an observation of absence.
* **Self-test gate**: `measure()` first runs the predicate over its fixtures through a stub fetcher.
  If any case fails, it raises `SelfTestFailed` and fetches nothing. Every predicate's fixtures include
  the **benign bakery** (must be `NOT_DETECTED_BY_METHOD`), an **unreachable `.invalid` host** and an
  **entry 403** (both must be `UNREACHABLE`), a partial-failure case (must be `UNREACHABLE`), positives,
  and targeted near-miss negatives. The bakery page contains an address, email, web address,
  "controller", "imported", "support … June 2027", "security", "report …", and privacy/DPO/vulnerability/
  importer text inside `<script>`/`<style>`.
* **Mutation tests** (`tests/`, 13 v0.1 cases + 16 v0.2 cases) weaken one rule at a time and assert that the self-test then fails
  and `measure()` refuses to run. The rules covered: controller term, notice self-identification, anchor
  identification, source statement, source-type requirement, DPO negation, DPO-inside-email exclusion,
  script stripping, reporting phrase, security.txt expiry, month+year date, importer stem, and the
  UNREACHABLE collapse. Writing these found one real gap: the controller term was masked by the entity
  gate. A near-miss fixture was added for it.


## Predicates — exact method and limits (v0.2.0)

### gdpr-13 `csoai.ptp.gdpr-13-controller-identity-contact` — GDPR Art 13(1)(a)
Discovery is unchanged from v0.1. It reads the entry page if it names itself a notice, plus up to 4 links ranked
by anchor text, then by href token; if there are none, 4 guessed paths; then a second hop of ≤2 explicit notice links.
v0.2 adds PDF notices through pdftotext. A candidate counts as a notice by `<title>`/`<h1>` (for a PDF, its first 300
chars) or by the site's own explicit "privacy notice/statement/policy" anchor text.
DETECTED on either:
1. **controller term** (as v0.1, minus the DPF/other-party/another-controller sentences), with a legal-entity form within
   −300/+400 chars and an email or postal address within −600/+1500 chars; or
2. **self-identification**: as described in the table above.

**Limits:** static HTML/PDF only. There is no check that the named entity is the EU controller for the service
measured. The self-identification path accepts any legal entity the notice calls "we", which may be a group parent. The
sentence splitter is heuristic (punctuation not after common abbreviations, plus block-element boundaries).

### gdpr-14 `csoai.ptp.gdpr-14-controller-contact-and-source` — GDPR Art 14(1)(a) + 14(2)(f)
The gdpr-13 v0.2 rule on a notice, plus, on the same notice, a source statement as described in the table above.
**Limits:** Art 14 applies only where data is not obtained from the data subject. A website notice without a source
statement may correctly lack one. Source statements that are conditional ("Where we obtain data from third parties, …")
are now rejected even when the controller does obtain such data. This favours precision over recall.

### gdpr-37 `csoai.ptp.gdpr-37-dpo-contact` — GDPR Art 37(7) (cf. 13(1)(b), 14(1)(b))
Documents read: the entry page, the gdpr-13 notices, and up to 2 DPO-anchored links. DETECTED on a DPO term
(`data protection officer`, `DPO`, `Datenschutzbeauftragte*`, `délégué(e) à la protection des données`,
`responsabile della protezione dei dati`, `delegado de protección de datos`,
`functionaris voor gegevensbescherming`…) that is:
* **not negated**: no not/no/kein/nicht/pas/niet… within 60 chars earlier in the same sentence;
* **not inside an email address**: `DPO.office@…` alone does not count;
* followed by a contact: an email or postal address within −250/+600 chars, or a mailto/contact/form link
  positioned within −50/+600 chars.

**Limits**: there is no check of which entity's DPO is meant (Siemens: the detected contact is the DPO of
Siemens in Canada). A heading that groups "controller and data protection officer" lets the shared
controller address count (apache.org). DPOs reachable only through a generic contact form far from the
term are missed.


### cra-13-cvd `csoai.ptp.cra-13-cvd-securitytxt-or-policy` — CRA Art 13(8) (Annex I Part II(5)), 13(17)
* **Path A**: GET `/.well-known/security.txt` at the input's origin. On 404/410 only, try the legacy
  `/security.txt`. The method parses CRLF, comments and OpenPGP cleartext signatures with dash-escaping.
  The path fires only if all of these hold: `Content-Type: text/plain`; the body is not HTML (so soft-404
  pages are rejected); the final URL is HTTPS; there is at least 1 `Contact:` that is a `mailto:`/`https:`/`tel:` URI;
  there is **exactly one** `Expires:` in RFC 3339; and it is later than the fetch time.
  `charset=utf-8` and signatures are reported but do not gate.
* **Path B** (when A does not fire): up to 3 pages, taken from `Policy:` URLs, then specific CVD anchors, then generic
  "security" anchors, with news/article pages excluded (see table), then the entry page itself unless it is an article.
  The path fires on a bounded reporting phrase **outside link anchor text** with an email, mailto, or reporting-channel
  link within −500/+1500 chars.
* UNREACHABLE when the entry and security.txt are both unobservable, or nothing fired and any selected document was
  unobservable.

**Limits:** this measures a published reporting contact and policy, not the existence or quality of a CVD process. A
VDP that renders only through JavaScript (e.g. a single-page-app host) is invisible. An article exclusion can hide a
genuine policy published as a blog post.

### cra-13-support-period `csoai.ptp.cra-13-support-period-end-date` — CRA Art 13(19)
Documents read: the entry page plus up to 3 links (lifecycle/EOL/supported-versions anchors first, then generic
releases/downloads/versions anchors). DETECTED on a month+year date bound by the sentence form or the column form
(see table). Accepted dates: month names in 6 languages, `yyyy-mm`, `mm/yyyy`, `dd.mm.yyyy`. Year-only dates never
detect; they are counted in `signals.year_only_mentions`.

**Limits:** 13(19) is per product, "at the time of purchase"; a site-level page is only a proxy. The column form
assumes the first row's dates appear in header order; tables with empty date cells or merged cells can shift the
ordinal. Dates in images or JS are missed.

### cra-19-importer `csoai.ptp.cra-19-importer-contact` — CRA Art 19(4)
Documents read: the input page plus up to 2 importer/product-safety/GPSR-anchored links. DETECTED on an
importer term (`importer`, `imported by`, `Importeur`, `importateur`, `importatore`, `importador`,
`geïmporteerd door`…) followed **within 500 chars** by a postal address **and** an email or web address.
`signals` also reports a legal-entity form if one appears within 300 chars.

**Limits**: 19(4) places the information on the product, its packaging or an accompanying document. A web
product page is only a proxy. The same text also satisfies GPSR (Reg 2023/988) importer labelling, so the
trace is not CRA-specific. **Home-page inputs are uninformative**: the live run used home pages, so its
cra-19 rows say nothing about the products.

CRA Art 13 and Art 19 apply from **11 December 2027** (Art 71(2)). Before that date the CRA predicates
observe voluntary or early publication only.

CRA Art 13 and Art 19 apply from **11 December 2027** (Art 71(2)). Before that date the CRA predicates
observe voluntary or early publication only.

## Validation history
* v0.1.0 development run (10 sites, 21 Nov 2026) and held-out v1 (30 sites, 22 Nov 2026): see the v0.1.0 README and
  `heldout_report.md`. Held-out v1 is the **development set** for v0.2.0 and cannot validate it.
* v0.2.0 is validated against v0.1.0 on a new frozen held-out set (held-out v2, 40 sites): `heldout2_report.md`.

## Files
`public_trace_predicates/` (core, base, discovery, gdpr, cra, fixtures, CLI), `tests/test_predicates.py`,
`live_run.py` and `build_table.py` (v0.1 dev-run harness, unchanged), `pyproject.toml`.
