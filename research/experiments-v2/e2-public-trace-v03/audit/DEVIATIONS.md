# E2 blinded audit: deviations from ANALYSIS_PLAN.md and AUDIT_PROTOCOL.md

Record every change made after the first audit sitting starts: date (UTC), what changed, why, who decided.

| date (UTC) | change | reason | decided by |
|---|---|---|---|
| 2026-12-05 (before any audit; no auditor assigned) | AUDIT_PROTOCOL.md version 2: auditors label the fetched bytes of 3 Dec 2026 from private per-auditor bundles instead of the live sites. The 3-click rule, live retries, VPN and cookie-banner rules are replaced by "all pages in the site's bundle count"; UNREACHABLE/BLOCKED are judged from the bundle; evidence URL = the page's final URL from the bundle index; the independence statement adds "no visit to the live sites" and "bundle kept private and deleted". | Owner ruling: removes the time gap between machine run and audit, so both judge identical bytes. | owner |
| 2026-12-05 (same) | ANALYSIS_PLAN.md version 2: the question, human labels, third-reader procedure and limits are rewritten for fetched bytes. S4 becomes an evidence-URL consistency check, because it should equal primary recall under this design. Added BUNDLE_MANIFEST.md and BUNDLE_MANIFEST_FILES.csv. | Follows from the ruling above. | owner (ruling); Claude Science (wording) |
| 2026-12-05 (same) | The worst-case UNRESOLVED clause in the decision rule is kept (it was previously open to being struck before audits). | Owner ruling. | owner |
