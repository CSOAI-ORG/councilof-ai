# Source-pinned privacy-minimised XRPL mirror candidate

Research/owner-review utility only. Reuses the existing Council outside-address classifier and its current allowlist to fail closed. This does not replace the existing publisher, signer, source-rights review or privacy governance.

## Purpose
The two publisher-owned 100-row XRPSCAN token-ranking snapshots contain a contact email embedded within one record's `meta.token.desc`. The public root candidate's mirror differs from the previous master mirror and cannot pass the old exact-byte exception. A one-line allowlist re-pin is not a complete privacy solution.

This tool takes an **operator-supplied exact SHA-256** of the raw input file, checks 100-row shape, removes email addresses **only** from free-text token descriptions, scans the entire resulting derivative using the existing Council outside-address guard, and emits a separate audit record. Any other location with an outside address or a changed source digest causes a HOLD.

The output is **derived public data**, not a verbatim mirror. The audit includes the exact original source digest and derived digest, count and redacted JSON pointers—but never the actual contact string.

## Reproduction
```bash
python3 -m unittest -v scripts/privacy/test_derive_xrpscan_public.py
python3 scripts/privacy/derive_xrpscan_public.py \
  --input PATH_TO_AUTHORISED_SOURCE \
  --expected-sha256 EXACT_RAW_SOURCE_SHA256 \
  --out PRIVATE_STAGING/derived.json \
  --audit PRIVATE_STAGING/audit.json
```

The test uses only generated fictional examples and never publishes any raw source, derived mirror or personal contact. Private staging is mandatory until source rights, retention, publisher/custody authority and remeasurement are reviewed.

## Actual replay — 10 December 2026
- Master snapshot source SHA-256 `44af049df2d4ac8f14e456ab237e40ef895c4983356a93037fc946a22231d1ee`, 100 records: one description contact redacted; derived SHA-256 `1ddccb112f6ad500ada483047f77f4e61685bdab405e5c1cc80a6123fce1ec94`.
- Pending root snapshot source SHA-256 `cc685851098d30dad1dbfea5cd6adceef1b5f8042952dc0de4ba7f5876580cdd`, 100 records: one description contact redacted; derived SHA-256 `4f7fd5340e810973719948356a8c6c4d47ed183b2146569420a77d5f40a1540e`.
- Eight synthetic, negative and refusal tests passed on a Council-owned computer. The original source files were read and left unchanged during the derivation.

## Release hold
Do **not** merge a new public mirror, rewrite historical source hashes, allowlist a person's address, assert source equivalence, replace root witness files or deploy from this tool. The existing root and qualified signing owner must determine whether any newly derived, attribution-labelled output is authorised as a new source version; recompute all affected provenance references and signed Merkle commitments, and satisfy the protected 14-day source-freshness, privacy, root/OTS and release gates. Existing historical receipts must remain separately verifiable.

**No production change, signed root, Bitcoin timestamp or legal clearance has been performed.**

## Upstream licence and consent gate — checked 10 December 2026

The primary XRPScan [API introduction](https://docs.xrpscan.com/api-documentation/introduction) identifies its API licence as **Creative Commons Attribution-NonCommercial-ShareAlike 4.0** and states that permissions for use beyond that scope, including commercial use, must be obtained separately. Its [terms of service](https://docs.xrpscan.com/help/terms-of-service), effective 1 July 2025, restrict automated site scraping and bulk commercial reproduction or redistribution without prior written consent. An API subscription or a public HTTP response is **not by itself documented permission** to publish a derived 100-row dataset inside Council's commercial offering. These source terms require qualified rights review; this research branch does not interpret or approve a licence.

**Hard admission gate:** do not call `derive_xrpscan_public.py` in a public publisher or include the resulting data in publicly served archives unless a documented licence grant or another properly reviewed rights basis exists for this specific use. For legal/contractual approval, record source product and endpoint, use case, territory, redistribution and commercial conditions, allowable transformations, attribution obligations, retention/deletion treatment, a dated permission source and reviewing human. Protect all third-party contact details regardless of any licence permission. Using exact original and derivative hashes proves provenance, not permission or accuracy.

If rights are not obtained, stop reproducing this third-party dataset and redesign the Council snapshot around independently obtained XRPL ledger observations and minimal metadata the Council is authorised to retain, with explicit source, licence, method, freshness, limitations and no material copied from XRPScan beyond its permitted scope. This is **not** a licence or source-rights clearance.
