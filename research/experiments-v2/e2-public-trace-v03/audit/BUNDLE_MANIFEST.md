# E2 blinded audit: bundle manifest (private bundles, hashes only)

The two auditor bundles hold the **fetched bytes of 3 Dec 2026** for the 80 analysis-set sites (owner ruling, 5 Dec 2026).

- They are kept **only as private Claude Science artifacts**, and are never committed or uploaded, because they contain third-party pages with contact details.
- This file and BUNDLE_MANIFEST_FILES.csv let anyone holding a bundle check that it is the one the analysis plan refers to.

## Bundles

| bundle | sha256 | bytes | tar entries | Claude Science artifact |
|---|---|---|---|---|
| e2_audit_bundle_auditor_1.tar.gz | `f47939e5765cc2fc96082790cf536c489bf3a64032a8f38d78c4c54a061c0d05` | 18467161 | 1257 | eafca824-9714-44ab-b823-00ef52df9ac5 (version 0c8028a7-b81d-46c3-96c3-74a11db40344) |
| e2_audit_bundle_auditor_2.tar.gz | `2e23c5c83726d32dbb208fa62c3021cf24ef8d7d8a02d418f7694247053230d2` | 18467178 | 1257 | 957af912-35d6-48f6-b498-819adc6a9bb3 (version 96a46c19-6bc4-48b7-944b-599efb69de9b) |

- bundle_1_sha256: `f47939e5765cc2fc96082790cf536c489bf3a64032a8f38d78c4c54a061c0d05`
- bundle_2_sha256: `2e23c5c83726d32dbb208fa62c3021cf24ef8d7d8a02d418f7694247053230d2`
- raw_outputs_tar_sha256: `7e3462ca337c9001aba1c6bd2288635391328698657f3919de41b6e5b8866045` (private source, e2_raw_outputs_20261203.tar.gz)
- builder_sha256: `0e1c9c8006ba2d733c577932aaeea44e35d2008c1ffe3da6d65b412ef2bcdaa6` (build_bundles.py, private artifact 30238dc6-f1f1-4288-a8da-6ea4ac0c9240)
- audit_protocol_in_bundles_sha256: `28936d11b6dd1d7c67247c03a32abb72218370e9155a6eab8c248d995760b36c`
- sheet_1_blank_sha256: `20620564f2aab13d90cc8b4024bab99f999ec30fa79430e8bfd160833ebedfb6`
- sheet_2_blank_sha256: `a38982fd91ec823a4a22545ccc62d574884141aa6694639cb4bbcbd35637f482`

## Contents

- **Sites and requests:** 80 sites, 461 fetch requests and 374 distinct page bodies. Every request for these 80 sites returned a body (some are error or challenge pages); statuses are in each site's index.
- **Folders:** each folder `sites/<site_key>/` uses the same opaque `site_key` as the sheets.
  - It holds `index.html`/`index.txt` (requested and final URL, HTTP status, content type, size, truncation, fetch time, transport error).
  - It holds `pNN.view.html` (scripts, frames, forms, refreshes and network loads removed or blocked) and `pNN.txt` (visible text with link targets, plus text from embedded JSON page data; PDF text via pypdf 7.1.0).
  - `raw/` holds the exact fetched bytes.
- **Not included:** the method's fetch roles, challenge flags, parse notes, measurement JSON and every machine label. File names carry no predicate names.
- **Email addresses** in the pages are left intact; auditors need them to judge a DPO contact.
- **Differences between the bundles:** they hold identical `sites/` folders. Only `README_BUNDLE.txt` (row order) and the enclosed sheet differ.
- **Checking a page:** `BUNDLE_MANIFEST_FILES.csv` lists, per request, the site_key, the local file id, the requested URL and the body sha256. The sha256 equals the `raw/` file and the committed `results/e2_fetch_index_20261203.csv`.
- **Reproducing:** the builder is deterministic (fixed tar mtimes, gzip mtime 0). Re-running it on the same raw tar and audit folder gives byte-identical bundles. **Verified with the final builder on 2026-12-08 03:31Z**: build_bundles.py artifact version 439d468a (sha256 0e1c9c80…), the only version, which produced bundle versions 0c8028a7 and 96a46c19. Two independent rebuilds into temporary folders matched both saved bundles' sha256 exactly; the temporary builds were then deleted.
