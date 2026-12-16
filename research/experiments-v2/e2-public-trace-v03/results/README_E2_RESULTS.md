# E2 held-out run of public-trace-predicates 0.3.0: MACHINE OUTPUT, NOT AUDITED

> - **Machine output pending two blinded audits.** No precision or recall is claimed.
> - **The as-run BLOCKED label over-fired.** A strict post-hoc overlay (`outcome_strict`) is reported alongside it (`outcome_asrun_broad`).
> - **Selection:** 29 drawn rows were replaced under amendment A1, and 32 organisations were excluded under amendment A2. Eligibility under A1 was judged by one reviewer from host names, without fetching.
> - **Email addresses** in every committed results file are replaced by `<redacted:domain=<domain>;sha256=<sha256 of the lowercased address>>`, which lets a reader with the raw output re-check them. Raw measurement JSON and page bodies are not committed; they are kept as private Claude Science artifacts.

Status: DRAFT. These are the method's own outputs on the frozen site list. Its precision and its false-negative rate are UNKNOWN until two blinded auditors label the fetched bytes (owner-assigned). DETECTED does not mean compliant, and NOT_DETECTED_BY_METHOD does not mean non-compliant. Measurement, not certification.

## What was run
- **Sites:** the 80-site list frozen at 2026-12-03T05:35:00Z (FREEZE.txt sha256 a119e35c…; list e2_sites_frozen.csv sha256 61aeef3d…; rule sha256 e928d403…). No site was fetched before the freeze.
- **Where and when:** the owner's M4 (NICHOLASs-MacBook-Air-2.local), 2026-12-03 05:46:45–05:51:43Z. Python 3.14.7, requests 2.34.2, pdftotext 26.04.0.
- **Package:** public-trace-predicates 0.3.0, unchanged after the freeze. Self-test passed for all 6 predicates; 69/69 unit tests and 6/6 runner tests passed on the M4 before the run.
- **Fetch policy:**
  - User-Agent `csoai-public-trace-predicates/0.3 (+https://councilof.ai/mechanism/; read-only check)`;
  - at least 2 s between requests to the same host;
  - one GET per URL per site, no retries, no change of identity, no evasion.
  - Totals: 99 sites (80 selected plus 19 reserves tried) and 501 GETs.
- **Reserve substitution:** 17 selected sites had an unobservable entry page (HTTP 403 or 503, a TLS error, a timeout, a connection error or a challenge page).
  - 16 were replaced by the next reserve in their stratum: A 8, B 3, C 5.
  - Stratum A ran out of reserves for 1 site (gknaerospace.com), which stays in the analysis set.
  - Details: e2_substitutions.csv.

## Labels
- `method_result` is the method's own tri-state, kept unchanged.
- `outcome_strict` adds BLOCKED. A non-DETECTED row reads BLOCKED when a document the method fetched for it answered 401, 403 or 429, or was a bot-challenge interstitial: a Cloudflare, Incapsula or PerimeterX challenge marker, or a page under 5 KB that carries a captcha or Incapsula script.
- `outcome_asrun_broad` is the BLOCKED label the runner wrote during the run. It is **over-broad**:
  - It counted any page containing the word "captcha" or the `_incapsula_resource` script as a challenge, and full pages commonly embed reCAPTCHA or Incapsula scripts.
  - The defect was found after the run, from the bodies themselves.
  - `outcome_strict` corrects it post hoc. Both columns are published, and the method results are unaffected.

## Results (analysis set: 80 sites after reserve substitution; strict BLOCKED)
| predicate | DETECTED | NOT_DETECTED_BY_METHOD | UNREACHABLE | BLOCKED | DETECTED / observed [Wilson 95%] | BLOCKED as run (broad) |
|---|---|---|---|---|---|---|
| cra-13-cvd | 17 | 52 | 1 | 10 | 17/69 = 0.25 [0.16, 0.36] | 26 |
| cra-13-support-period | 2 | 73 | 0 | 5 | 2/75 = 0.03 [0.01, 0.09] | 24 |
| cra-19-importer | 0 | 76 | 0 | 4 | 0/76 = 0.00 [0.00, 0.05] | 19 |
| gdpr-13 | 23 | 50 | 0 | 7 | 23/73 = 0.32 [0.22, 0.43] | 24 |
| gdpr-14 | 2 | 71 | 0 | 7 | 2/73 = 0.03 [0.01, 0.10] | 32 |
| gdpr-37 | 24 | 50 | 0 | 6 | 24/74 = 0.32 [0.23, 0.44] | 23 |

- BLOCKED rows come from 14 sites.
- The primary 80 as drawn, before substitution, are in e2_summary_20261203.csv. There, 14 or 15 rows per predicate are UNREACHABLE.
- The "DETECTED / observed" share is a rate of *method detections*, not of compliance and not of accuracy.

## What these numbers cannot show yet
- **Precision and recall:** they need the two blinded audits. The pre-registered targets (block E2) are a gdpr-13 FN-rate upper bound of at most 0.30, and a precision lower bound of at least 0.80 for gdpr-13 and gdpr-37.
- **Evidence pointers:** in the DETECTED rows, 20 pointers were chosen on a role token, 7 on nearness and 1 from a link. The other 40 come from security.txt or another path that records no pointer basis. Whether the pointers are right is an audit question.
- **SME stratum:** it detected nothing for gdpr-14, support-period or importer. The CRA product predicates need product pages, and home pages hold almost none, as in earlier runs.
- **Coverage:** one moment in time and one network location (the owner's M4).

## Files
e2_results_v030_20261203.csv (one row per site × predicate), e2_summary_20261203.csv, e2_by_stratum_20261203.csv, e2_fetch_index_20261203.csv. The raw outputs (measurement JSON and fetched bodies) are kept only as a private Claude Science artifact. They are not committed, because the bodies are third-party pages and contain contact addresses.
