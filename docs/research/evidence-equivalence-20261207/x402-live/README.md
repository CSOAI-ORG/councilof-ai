# Live x402 HTTP-envelope observation — 7 December 2026

This is a one-time unpaid observation, not a sale, protocol certification, settlement or independent buyer acceptance. Reuses the existing x402-http-envelope/draft-2 measurement implementation in the @csoai/x402 0.2.0 GitHub release. The release archive matched its published checksum before execution. No new comparator was built.

At 02:46 UTC, three exact same-origin GET resources listed as assembly in the live Council catalogue were requested once (no redirect, no retries, no payment). The catalogue listed 32 resources; these three are the declared test population, not a representative sample or full catalogue census.

- Three HTTP 402 responses were observed.
- 3/3 availability and 3/3 core v2 header readability checks passed under the existing proposed method.
- All three had core terms in both header and body; 0 header/body core-term conflicts.
- All three advertised resource URLs matched the request exactly.
- Payment, authorization, usable option, fulfillment, delivery, settlement, buyer acceptance and continued uptime remain unmeasured.

The saved raw response body bytes are linked by capture-meta.json. The exact body text and raw Payment-Required header are in live-captures.json. All three saved body/header digests recomputed. The observed result replayed byte-identically using the release command.

Reproduce from this directory: obtain the release archive and verify its SHA-256 against release-SHA256SUMS from https://github.com/CSOAI-ORG/councilof-ai/releases/tag/x402-v0.2.0; extract the archive into release/; run:

    node release/package/bin/observe-captures.mjs live-captures.json > replay-result.json
    cmp result.json replay-result.json

capture.mjs is the bounded collector; running it again creates NEW observations, not the original historical replay. It requests no payment. Preserve the original files and treat a changed challenge as a new event.

An initial invocation used the wrong binary filename and failed before replay; the actual release has bin/observe-captures.mjs. No additional network requests were necessary to repair that invocation. This is an unsigned first-party research report, not GSPC board admission.
