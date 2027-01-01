# AI Catalog 0.9 RC compatibility and independent trust seam

15 December 2026, *research and migration HOLD*. This work is an
independently reproducible diagnostic. It does NOT change either live catalog,
claim Google or AI Catalog adoption, certify agent identity, verify a signature,
or activate an unknown tool.

## Authority of sources

- Published AI Catalog release-candidate specification:
  https://ai-catalog.io/spec/ ; current advertised version 0.9.
- Source repository: https://github.com/Agent-Card/ai-catalog
- Agentic Resource Discovery proposal v0.91:
  https://github.com/ards-project/ard-spec/blob/main/spec/ard.md
- 14 Dec Google announcement:
  https://developers.googleblog.com/connecting-the-agentic-web-with-ard-and-ai-catalog/
- OpenTelemetry GenAI conventions, existing native trace substrate:
  https://opentelemetry.io/docs/specs/semconv/gen-ai/
- OWASP ASI04 (tools and skills as third-party supply-chain inputs):
  https://genai.owasp.org/agentic-applications-2026/asi04-agentic-supply-chain-vulnerabilities/

## Live observations

On 15 Dec at 03:23 UTC, two Council manifests and 15 URL-bearing
references answered HTTP 200. The 15 URL references contain overlaps.
No listed POST was sent and no tool invocation, signature or authorized
effect was proven. Current published manifests declare version 1.0.

The official current AI Catalog specification is a version 0.9 RC.
A first experiment corrected the two version strings to 0.9 and passed
17 newly authored syntactic tests locally. The *existing full-tree*
Council checker at scripts/layer0/ai_catalog.py and its vendored schema
scripts/layer0/vendor/ai-catalog.schema.json still explicitly implement
the earlier 1.0 contract, including the singular trustManifest field.
Its tests were not present in the first isolated sparse-checkout prepush.
Full GitHub PR gates exposed the incompatibility.

**Correction:** The public manifests remain unchanged in this PR.
The diagnostic now holds their 1.0 version as a migration gap and tests
a 0.9-labeled candidate only *in memory*. This is not proof that changing
the version label alone makes the document conformant to the release
candidate; the v0.9 trustManifests array, signature object, canonical
JSON/JCS, release coverage and publisher authority need separate analysis.
The preflight reports ZERO independently verified signatures.

## Local bounded reproduction

    node --test scripts/discovery/catalog-v09-preflight.test.mjs
    node scripts/discovery/catalog-v09-preflight.mjs
    node scripts/discovery/catalog-v09-preflight.mjs --enforce

The first command should pass all synthetic tests; the second prints
an explicit HOLD status without making network requests, and the strict
third command is expected to exit non-zero while the existing 1.0
manifests still need a reviewed migration. This checks no real protocol
transport or registered resource execution.

## Migration acceptance

1. Pin the authoritative AI Catalog 0.9 RC spec revision and confirm ARD
   compatibility, rather than treating future 1.0 as an alias.
2. Update the existing Layer 0 schema/checker and its conformance-level
   fixtures together with the public manifest producer. No parallel
   persistent validator or replacement policy authority.
3. Treat legacy singular trustManifest as historic metadata, not verified
   signed manifest. Migrate to the normative 0.9 trustManifests semantics
   only with owner-reviewed signer scope, subject digest, provenance and
   actual cryptographic/JCS verification. Do not fabricate a signature.
4. Run the existing source-inventory/board/CI rules and outside consumer
   compatibility tests; no automatic protected master merge.
5. Keep declared discovery, actual use, authority, invocation,
   independent recipient effect, payment and correction as separate facts.

## Join instead of reimplement

Use ARD and AI Catalog for discovery, agentgateway/Red Hat for runtime
control, MCP and A2A for native protocol, OpenTelemetry for trace data.
Council's candidate measurement problem is whether the *current* human
authority, exact action, tool descriptor revision and actual receiving
system effect can be independently proven together, especially after
revocation, delayed memory poisoning, malicious tool metadata changes,
unknown settlement or stale source claims. Competitors have parts of
this; differentiate only after held-out independent reproduction.
Do not conflate open-source availability with CC0 reuse rights.
