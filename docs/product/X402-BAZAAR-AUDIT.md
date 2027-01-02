# x402 Bazaars — what each index holds for us

DERIVED by `scripts/interop/x402-bazaar-audit.py`. Never hand-edited; regenerate it.

There are two indexes. Presence in one says nothing about the other. A listing proves
distribution only — never settlement, revenue, demand, or certification.

Our current 402 builder declares `maxTimeoutSeconds` as **300**.

## PayAI

- `https://facilitator.payai.network/discovery/resources`
- scanned **26327 of 26327** advertised rows
- ours: **7** listings
- manifest coverage: **6 of 32** doors indexed; **2** current, **4** stale, **26** unseen (absence indeterminate)
- limitation: the index is a mutable offset-paginated view, not a transactional snapshot; multi-page reads cannot prove absence

Stale manifest doors: `https://councilof.ai/api/request-attestation`, `https://councilof.ai/api/proof`, `https://councilof.ai/api/rwa/evidence`, `https://councilof.ai/api/receipts/batch`

Unseen in this mutable read (not proof of absence): `https://councilof.ai/api/coverage-evidence`, `https://councilof.ai/api/discover/chainlink`, `https://councilof.ai/api/discover/ondo`, `https://councilof.ai/api/discover/ondo-ousg`, `https://councilof.ai/api/signed-data-feed`, `https://councilof.ai/api/wrapper`, `https://councilof.ai/api/wrapper/changes`, `https://councilof.ai/api/wrapper/asset/usdc`, `https://councilof.ai/api/wrapper/asset/usdt`, `https://councilof.ai/api/wrapper/asset/dai`, `https://councilof.ai/api/art50/marking-evidence`, `https://councilof.ai/api/feeds/provider-diff`, `https://councilof.ai/api/measurement/fresh-capsule`, `https://councilof.ai/api/pop/stablecoins`, `https://councilof.ai/api/pop/swift`, `https://councilof.ai/api/pop/xrpl`, `https://councilof.ai/api/pop/x402-bazaar`, `https://councilof.ai/api/pop/mcp-registry`, `https://councilof.ai/api/pop/a2a`, `https://councilof.ai/api/pop/ots-proofs`, `https://councilof.ai/api/pop/layer0`, `https://councilof.ai/api/pop/corrections`, `https://councilof.ai/api/pop/claim-watch`, `https://councilof.ai/api/ras/mcp-probe`, `https://councilof.ai/api/ras/x402-check`, `https://councilof.ai/api/ras/supply`

| resource | last updated | x402 | serviceName | tags | amount | maxTimeout |
|---|---|---|---|---|---|---|
| `https://councilof.ai/api/eunomia-data` | 2026-09-07T04:58:50.159Z | v2 | — | — | 20000 | 600 **(stale)** |
| `https://councilof.ai/api/evidence-bundle` | 2026-10-27T00:43:46.015Z | v2 | — | — | 10000 | 300 |
| `https://councilof.ai/api/free-door` | 2026-12-14T22:44:02.070Z | v2 | — | — | 0 | 300 |
| `https://councilof.ai/api/proof` | 2026-11-06T03:18:10.124Z | v2 | — | — | 20000 | 600 **(stale)** |
| `https://councilof.ai/api/receipts/batch` | 2026-09-07T04:59:01.499Z | v2 | — | — | 100000 | 600 **(stale)** |
| `https://councilof.ai/api/request-attestation` | 2026-09-07T04:58:46.448Z | v2 | — | — | 20000 | 600 **(stale)** |
| `https://councilof.ai/api/rwa/evidence` | 2026-09-07T04:58:54.445Z | v2 | — | — | 20000 | 600 **(stale)** |

## Coinbase CDP

- `https://api.cdp.coinbase.com/platform/v2/x402/discovery/resources`
- status: **UNCHECKABLE** — `ValueError: requested offset 60012, response reported 60000`
- no presence or absence conclusion is drawn from this failed read

