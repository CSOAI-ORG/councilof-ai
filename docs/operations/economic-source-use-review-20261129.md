# Economic source collection: scoped use review

Observed 29 November 2026. This change holds automatic FRED collection and
identifies the existing context collector in its request headers.

## FRED automatic collection hold

The [current FRED terms](https://fred.stlouisfed.org/legal/), summarized Section II,
restrict use connected with software, machine-learning or AI development/training.
The full terms also set service-use and third-party-content conditions. The
collector's existing `UNCHECKABLE` license and pending human rights review do not
resolve the intended use.

`fetch("fred-unemployment")` therefore raises the typed
`SOURCE_TERMS_REVIEW_REQUIRED` error before invoking curl. Capture and the retained
metadata receipt preserve that fixed reason. The source stays in the existing
seven-source denominator as `UNCHECKABLE`; its digest, observation time and counts
are null, and it prepares no review candidate. No source values are included.

Offline parsers and fixture replay remain available. Historical receipts are
unchanged; the hold does not redetermine their status. The six other source routes
continue with their existing scopes and `UNMEASURED` boundaries.

Before re-enabling, an accountable human must record the exact source, fields,
purpose and permitted use, review the applicable current terms and any required
permission, and identify the approved scope. Re-enabling requires a reviewed code
change; there is no runtime override. This hold is not a finding of a past breach.

## Identifying the context collector

The [ONS fair-use policy](https://www.ons.gov.uk/help/fair-use-policy) and
[bot guidance](https://developer.ons.gov.uk/bots/) require an identifying user agent
and contact. Context requests now include the fixed versioned
`CSOAI-economic-qualification/0.1` identity, the existing
[company contact page](https://councilof.ai/auth.md), and its company role contact.
No account or credential is added. The byte, redirect and timeout budgets remain
unchanged, with no retries.

## IMF remains a separate use-specific review

The [IMF data terms](https://www.imf.org/en/about/copyright-and-terms) permit data
reuse subject to conditions and separately address potential commercial reuse,
automated bulk access and LLM training. The existing bounded 18-point API scope
does not by itself establish bulk access or training. The IMF route is unchanged;
human review must assess the actual intended use and applicable conditions.
