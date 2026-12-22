# Following an x402 purchase from payment to delivery

Council of AI research note, 6 December 2026. The observations below were collected on 5 December. Public purchase records and retained response bytes let a reviewer ask separate questions about a purchase. What terms were recorded, what transfer occurred, what came back to the buyer, and what changed later?

## Twenty-five purchases with an immediate error

Council’s 6 September census contains thirteen attempts with a settlement transaction hash and an immediate HTTP 4xx response. Their quoted amounts sum to 0.193 USDC. A later vet402 ledger extract contains twelve Base purchases on 28–30 November with settled status and an immediate HTTP 4xx, totalling 0.250 USDC.

Two public Base providers returned matching reduced receipts and canonical block references for all twenty-five. Each receipt had a unique canonical USDC transfer matching the recorded payer, payee and amount. The Council archive supplies those parties directly. For the recent twelve, the payer comes from vet402’s delivery export and the recipient from its individual purchase evidence pack. The stored observations put the blocks below both providers’ finalized heads. These are unsigned provider observations. [Council source](https://github.com/CSOAI-ORG/councilof-ai/blob/dbb87a755fdc33b4436d0e0db85302729e2c5b74/docs/product/x402-census/rounds/2026-09-06/settle.jsonl) · [vet402 methods](https://vet402.com/observatory/methodology)

Every selected receipt also contained a matching AuthorizationUsed event immediately before its Transfer in the original log order. The reviewed buyer records lacked a separately retained signed nonce for these twenty-five calls. The chain supplies the used nonce, while a buyer request reference would be needed to bind that nonce independently to the original HTTP request. Two separate PaidFor calls provided that additional comparison. Their independently recorded nonces each matched the appropriate event pair despite the same recipient and amount. [Published nonce check](https://github.com/x402-foundation/x402/issues/4367#issuecomment-7427254871) · [Pinned reference calls](https://github.com/sarmadahsan/paidfor-data/blob/aa6912c9cf4f3b0faed5c1b8a26107d06960e087/stress.json) · [ERC-3009](https://eips.ethereum.org/EIPS/eip-3009)

Eventual delivery, refunds and buyer acceptance remain unobserved for the twenty-five cases in the inspected sources. All twelve recent cases had a nonempty HTTP error body, ranging from 56 to 161 bytes. Twelve subsequent corrections confirmed settlement, about 43–44 minutes after the original response. The later exports retained that original response observation. A later publication time alone supplies no evidence of later receipt of goods. [Buyer export and corrections definitions](https://vet402.com/docs/api)

One source label especially needs care. PaidFor’s `resolved_late` describes classification after a background settlement check. Its documented rules can attach that flag to a settled purchase with no usable response. A late payment classification and a buyer’s later recovery require different evidence. [Author’s taxonomy](https://github.com/sarmadahsan/x402-audit/blob/849a46aed58e24e40558ec24a85ffafb87d1f13a/docs/taxonomy.md#L94-L105)

## Successful purchases supply comparison cases

Three separate Holistis purchases from x402toll.com cost 0.05 USDC each. Two Base providers agreed on the transfers to the recipient named in the signed checker records. Replaying the public buyer results reproduced all thirteen acceptance checks and all three external checker signatures. Two purchases preserved original response bytes. The first preserved the buyer’s reserialised JSON. These checks concern the published fields and arithmetic, with the recorded decisions produced automatically. [Buyer records](https://github.com/x402-foundation/x402/issues/2887#issuecomment-6928069893) · [External checker records](https://github.com/x402-foundation/x402/issues/2887#issuecomment-6928305549)

A separate arranged Base Sepolia purchase supplies both buyer and worker signatures over the same receipt. The receipt commits to a 114-byte request and a 192-byte result. Its named nonce and 1,000-unit test-USDC transfer matched the corresponding authorization and transfer events. The original participants and an outside contributor published their checks. [Buyer’s countersignature](https://github.com/x402-foundation/x402/issues/2887#issuecomment-7169662509) · [Outside verification](https://github.com/x402-foundation/x402/issues/2887#issuecomment-7170005883)

AgentBadge’s two public Sluzen testnet payments add an XRPL comparison. Both payer signatures verified locally. The server retaining the relevant ledger history reported that each transaction delivered 1,000 XRP drops to the stated recipient. The comparison server retained a later history window and could not return these older transactions. AgentBadge reported its HTTP result and replay behavior. The public records lacked the original call ID and buyer response bytes needed for an independent delivery check. [AgentBadge’s report](https://dev.to/spread2009/we-put-an-xrp-paywall-on-a-live-api-and-a-script-paid-it-with-real-money-3386) · [Versioned Sluzen SDK](https://registry.npmjs.org/@sluzen%2fsdk/2.2.0)

## Reproduce the evidence

Publication update, 7 December 2026. Two unsigned model-response JSON files carry an explicitly documented model-identifier redaction. Generated answers and signed fixtures retain their original values and bytes. The source digests and changed fields are listed in [the source inventory](PROVENANCE.md#public-model-metadata-redaction).

[Download the evidence ZIP](x402-purchase-evidence-2026-12-06.zip) · [Source and reuse inventory](PROVENANCE.md)

Archive: 267,778 bytes, 66 members, SHA-256 `7101cc4b2bd07a0ded29c5a0b164de7da04fff0fbcd74f7026582d4deba13418`. All 65 manifest entries and the top-level replay passed after fresh extraction. The private working-group proposal and prospective recruitment text are excluded.

The accompanying replication archive contains the source dates, revisions, checksums, reduced public records and offline programs. Extract it and run the following with Python 3.9 or later and the `cryptography` package installed.

```sh
python3 -B verify-purchases.py
```

The entry point compares the output of four replays with their saved results. The original synthetic exercises and historical daily comparisons have their own documented entry points. An SDK-specific recovery exercise uses the included, licensed Sluzen modules with an in-memory transport. That exercise covers recovery within a retained process.

## Return one resolved purchase

An outside buyer or issuer can contribute a redacted case linking its original accepted request, transaction reference, first HTTP result and later received result. A buyer-held digest, acceptance criterion or countersigned receipt gives a reviewer a way to check whether the promised result arrived. Include the source of the recovery record and whether any new charge occurred. The operator-return form in the archive records these fields.

The reviewed evidence establishes successful examples and unresolved examples. A publicly evidenced purchase in which a buyer first lost its paid response and later recovered the promised result remains the open case for this pilot. SAFE’s discussion also calls for a controlled, independently witnessed test of that sequence. [SAFE discussion](https://github.com/OpenSecureAIAlliance/wg-safe/issues/48#issuecomment-7335752512)

## Corrections and attribution

This interpretation narrows wording in Council’s September outreach and grant drafts that described the thirteen transfers as non-delivery without identifying the observation window. Their retained evidence supports an immediate HTTP error after funds movement. Council’s original records, vet402’s buyer records, PaidFor’s published nonce example, Holistis and the external checker contributions, and AgentBadge’s testnet account retain their own source identities and limits.

The source-linked archive documents reuse terms for the included extracts. Observations and conclusions remain scoped to their stated requests, dates and collection methods.

### Claim propagation scope

The 6 December source review retrieved all 53 default-branch files returned by the exact `0.193` code search at commit `3a014eb303fc02d9c11f80750d73e14942f6350c`. Twenty-seven reusable prose files contained the census claim and receive this bounded interpretation: 25 grant documents, the September press draft and the W1 buyer explanation. Seven historical or generated census records preserve their original bytes. Nineteen other matches concern unrelated numeric values. This is complete coverage of that search result, not a whole-repository or website claim audit.
