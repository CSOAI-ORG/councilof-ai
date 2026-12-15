# Join the agent discovery fabric - bounded Council evidence preflight

Research and publication-review candidate, 15 December 2026. This does not
claim endorsement or membership acceptance from Google, Linux Foundation,
Red Hat, AI Catalog, W3C or a regulator.

## Source comparison

- Published AI Catalog v0.9 release candidate:
  https://ai-catalog.io/spec/ . Producers of this RC use specVersion "0.9";
  final 1.0 has not yet been published as of this review.
- ARD federated discovery proposal v0.91:
  https://github.com/ards-project/ard-spec/blob/main/spec/ard.md
- Google's 14 December 2026 announcement:
  https://developers.googleblog.com/connecting-the-agentic-web-with-ard-and-ai-catalog/
- OWASP ASI04 agent supply-chain trust:
  https://genai.owasp.org/agentic-applications-2026/asi04-agentic-supply-chain-vulnerabilities/
- OpenTelemetry GenAI conventions:
  https://opentelemetry.io/docs/specs/semconv/gen-ai/

Council already serves /.well-known/ard.json and /.well-known/ai-catalog.json.
At 03:23 UTC on 15 December, bounded unauthenticated GETs found all 15
URL-based listed references reachable with HTTP 200, including duplicates
between catalogs. Inline POST metadata was not called. This proves only HTTP
reachability, not model execution, authority, signature truth or adoption.

Both live manifests declared specVersion "1.0", whereas the published
AI Catalog RC requires "0.9". The narrow proposed source change corrects
exactly that label, preserving existing entries and URLs. This version
correction is a publication candidate, not a released change.

One catalog entry carries a legacy singular trustManifest field. It is not
the same as the RC trustManifests array and is not independently verified.
This preflight leaves historical information unchanged, reports the problem,
and claims ZERO independently cryptographically verified signatures.
Its formal migration requires review of signer, subject digest, source
licensing, JCS handling and verification instructions before release.

## Reproduce locally with no network

    node --test scripts/discovery/catalog-v09-preflight.test.mjs
    node scripts/discovery/catalog-v09-preflight.mjs

The bounded stdlib-only checker validates the declared RC version, Council
URN namespace, distinct IDs, type shape, data or URL references and selected
unsafe URL classes. Deliberate malformed fixture refusals are tested.
It is not a full JSON Schema, canonical JSON, signature, DNS rebinding,
source-freshness, MCP protocol or A2A invocation conformance suite.

## Join, do not rebuild

Adopt AI Catalog and ARD for resource discovery; MCP and A2A for calls;
agentgateway / Red Hat for isolation and policy enforcement; OpenTelemetry
for spans. Council's candidate differentiation is independent measurement
of mandate at effect time, revocation, descriptor drift, actual receiving-
system state, delivery-vs-settlement, correction provenance and source age.
That hypothesis needs held-out evaluation against existing alternatives.

Open source is not automatically CC0. The ARD repository uses Apache-2.0.
AI Catalog documentation/code and OWASP materials have their own licence
terms. Do not bundle third-party source text, datasets, weights or incidents
without checking reuse rights, privacy and attribution.
