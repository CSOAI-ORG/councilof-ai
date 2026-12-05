# E2 held-out site selection rule (public-trace predicates v0.3), written before any site is drawn

Pre-registration: docs/research/experiments-v2-prereg-20261202.md, block E2.
80 sites in three strata, plus 10 reserves per stratum. Sources are official lists. The URL of each organisation is the one the organisation itself declared to that source; nothing is guessed.

## Sources (read-only, default library User-Agent, no evasion)
- S1: CORDIS Horizon Europe projects bundle (European Commission), https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip, file organization.csv. Bundle sha256 is recorded in FREEZE.txt.
- S2: Open Source Initiative affiliate list, https://opensource.org/affiliates. Page sha256 is recorded in FREEZE.txt.

## Common filters
- The host is the registrable domain of the declared URL: the last two labels, or three for the listed two-part public suffixes such as co.uk.
- Excluded:
  - every registrable domain in the earlier held-out lists (runs 4d86112f, b4cb11b7 and 0864291f, held-out v2) and the 10 tuning domains;
  - the owner's own domains;
  - hosting and social platforms (linkedin, facebook, twitter/x, instagram, youtube, google, github, gitlab, wix, wordpress.com, blogspot, sites.google).
- One site per registrable domain.
- Run 1's 10 reserve sites were never fetched. They are not excluded by name because their list is not held locally.

## Strata
- A. Large EU companies: 40 sites plus 10 reserves.
  - Pool: S1 rows with activityType PRC (private for-profit), SME false, country in EU-27 and a non-empty organizationURL.
  - Order: by the number of distinct Horizon Europe projects, descending, ties broken by organisationID ascending.
  - Take sites in that order, at most 4 per country.
- B. Small and mid-size firms: 20 sites plus 10 reserves.
  - Pool: S1 rows with activityType PRC, SME true, EU-27 and a URL; distinct organisations.
  - Draw: random.Random(20261203).sample over the pool ordered by organisationID, then take in sample order, at most 3 per country.
- C. Open-source and non-profit: 20 sites plus 10 reserves.
  - Pool: every external link in the S2 affiliate grid.
  - Removed: OSI's own event sites (opensourcecongress.org, opentechresearch.org) and academic hosts (.edu, .ac.*, edu.* and any host containing "univ").
  - Draw: random.Random(20261203).sample over the pool sorted by host, taken in sample order.

## Use
- Reserves replace a site only when its entry page is unreachable in the recorded run, taken in reserve order within the same stratum.
- No site is fetched to make the selection.
- The run uses public-trace-predicates v0.3.0, unchanged after this freeze.
- Two blinded auditors (owner-assigned) label the fetched bytes before seeing results.

## Amendments, made before any site was fetched (3 Dec 2026, owner ruling of 3 Dec)
- A1. Ineligible declared URLs. A drawn row is skipped, and the next draw under the same order takes its place, when its declared URL is:
  - (a) an EU project website rather than the organisation's own site;
  - (b) the domain of a former name, a former parent or a predecessor of the organisation;
  - (d) the organisation is not a company (a research institute recorded as PRC);
  - (e) the organisation is a tuning organisation under another domain.
  Judgements are made from the declared host and the CORDIS name only, without fetching, by one reviewer. Each one is listed with its reason in ineligible_declared_urls.tsv, and the rows actually skipped are in e2_replacements.csv. The criteria were applied to every drawn row, reserves included, until no newly drawn row failed them.
- A2. Mixed SME flag. An organisation whose SME flag differs across its CORDIS participations (32 organisations) is excluded from strata A and B.
  - Reason: the draft rule did not say which participation decides, and the 2 Dec draft draw depended on the row order of the implementation (pandas versus the stdlib), so it could not be reproduced.
  - Consequence: the frozen draw is produced by select_sites.py (stdlib only) and replaces the unfrozen 2 Dec draft. Stratum B therefore differs from the draft, and the draft's ninth flagged row (spacetecpartners.eu) is not drawn at all.
