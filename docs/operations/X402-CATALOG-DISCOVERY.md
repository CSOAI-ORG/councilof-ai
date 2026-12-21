# x402 catalog discovery and readback

A payment challenge, validation result, catalog entry, settlement and delivered artifact are different observations. Check them separately. This procedure reuses the existing Council routes and merchant identity; it creates no second listing or payment rail.

## Which index is being checked

| Surface | Read path | What the result establishes |
| --- | --- | --- |
| Agentic Market / Coinbase CDP | `https://agentic.market/mcp` catalog tools and CDP merchant discovery | Search results or resources currently returned by this catalog |
| PayAI | `/api/x402-listing` | The PayAI rows observed by the bounded reader; absence is determinate only when `absence_determinate` is true |
| 402 Index | `/api/x402-listing-402index` | That catalog's observed rows, with its own health and listing fields |
| MCP Registry | Exact name/version GETs in [MCP registry publication](MCP-REGISTRY-PUBLICATION.md) | Published MCP metadata; it says nothing about Agentic Market membership or paid delivery |

These are separate indexes. A row in one does not establish a row in another. Do not add their counts together as customers or adoption.

## Dated readback — 20 December 2026

The following observations used public requests without a payment header. No payment or settlement was performed.

| Check | Observation | Limit |
| --- | --- | --- |
| Agentic Market MCP searches at 22:54–22:55 UTC | `Council of AI`: four unrelated results; `councilof.ai` and `CSOAI`: zero results | These named queries used limit 10, offset 0; no relevant service ID returned. This is not an exhaustive catalog census. |
| CDP merchant discovery at 23:07 UTC | `pagination.total: 0`, `resources: []` for the existing public receiving address | A complete response for this merchant query at that time; not a statement about every possible merchant identity |
| CDP validation of `/api/free-door` at 23:07 UTC | `valid: false`; the required amount check refused `0` against a minimum of `1000` atomic USDC units. `simulation.outcome` was still `accepted`; `index` was null. | The simulation field alone is insufficient. All required checks and `valid` must be considered. |
| CDP validation of `/api/evidence-bundle?obligation=article-50&bundle=1` at 23:07 UTC | `valid: true`, all 25 reported preflight checks passed, `simulation.outcome: accepted`, `index: null` | Discovery metadata accepted in a read-only simulation; no indexing, settlement or fulfillment was tested |
| PayAI reader at 23:06 UTC | Three Council rows observed: free-door, proof and evidence-bundle | `UNCHECKABLE`: 20,000 of 23,933 declared rows scanned over the 40-page bound; absence was not determinate |
| 402 Index reader at 23:06 UTC | 37 Council rows returned after scanning all 123 declared query results | Catalog observations only; the returned `domain_verified` fields were false |

The preserved [merchant readback](../../public/interop/x402/cdp-bazaar-discovery-readback-2026-12-20.json) uses the existing merchant-readback shape. The [free-door validation response](../../public/interop/x402/cdp-validate-free-door-2026-12-20.json) and [evidence-bundle validation response](../../public/interop/x402/cdp-validate-evidence-bundle-2026-12-20.json) retain the parsed public API responses. These are dated observations, not permanent eligibility declarations.

The zero amount is the free resource's real price. Its free equivalents at `/api/gspc` and `/root.json` remain available without a wallet or handshake. A catalog's minimum amount is not a reason to charge for those free records. The shared explanation in `_x402_discovery.ts` keeps the free-door response and the well-known manifest consistent about catalog-specific eligibility.

## Repeat the readiness check

The [official validation API](https://docs.cdp.coinbase.com/api-reference/v2/rest-api/x402-facilitator/validate-x402-endpoint) performs a read-only probe and simulated decision. It neither pays nor indexes the resource. The seller guide documents an unauthenticated call:

```sh
curl --fail-with-body --silent --show-error --max-time 30 \
  -X POST https://api.cdp.coinbase.com/platform/v2/x402/validate \
  -H 'Content-Type: application/json' \
  --data '{"resource":"https://councilof.ai/api/evidence-bundle?obligation=article-50&bundle=1","method":"GET"}'
```

Retain the observation time, requested URL and complete response. Require `valid: true`, no failed required preflight check, and `simulation.outcome: accepted`. Read `index` separately. Do not infer listing from a successful HTTP response, schema parse or simulation alone.

For Agentic Market MCP, initialize, inspect `tools/list`, then allow only the needed catalog tools. The live schema observed on 20 December contained `submit_feedback` with `readOnlyHint: false` alongside the catalog tools; the whole server must not be treated as read-only. Use `get_service` only for a relevant ID actually returned by search.

## Indexing and corrections

The [current Coinbase seller guide](https://docs.cdp.coinbase.com/x402/seller/get-discovered) states that there is no listing form. Indexing follows a successful CDP-facilitated settlement and metadata screening. It also states that resources without a settlement for 30 days are removed. Those rules explain possible non-discovery; they do not establish the reason for a particular missing record without further evidence.

Use the existing route, merchant identity and canonical description source in `functions/api/x402-descriptions.json`. Correct an observed schema, example or description defect there and re-run the validator before release. The paid evidence-bundle metadata passed this readback, so no new registration or duplicate endpoint was warranted.

A genuine authorized purchase can provide a settlement and delivery receipt. A self-payment, synthetic fixture or zero-value handshake must not be represented as a customer or independent demand. Check the facilitator's `EXTENSION-RESPONSES` result, then independently read the catalog after any authorized real settlement. `processing` is not confirmation of indexing. Never claim paid delivery from the unpaid checks in this document.
