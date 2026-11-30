# Offer — xrpl-asset-evidence

> One page. Derived from live probes (https://councilof.ai); full description: docs/product/xrpl-asset-evidence.md.
> Prices are quoted at the 402 door — never here.

| fact | value |
|---|---|
| free preview | HTTP 200 · 4063 B |
| paid door | HTTP 402 (settle unlocks) |
| deliverable | DELIVERABLE — free preview answers with real bytes. Advertised. |

## What you receive
The artefact described in docs/product/xrpl-asset-evidence.md: signed cards, assembled server-side from
already-signed evidence — never a manufactured grade. Verification is free forever
((https://councilof.ai/gspc-verify); every leaf checks against the public root.

## Ask
Request the free preview now; the paid artefact follows at the 402 with the price in the
door. Owner approves the send; I do not mass-send.

## Pinned Multi-Purpose Token observations

The unsigned preview accepts an exact XRPL MPT issuance ID and validated ledger hash:

```
/api/rwa/evidence?preview=1&mpt_issuance_id=<48-hex-issuance-id>&ledger_hash=<64-hex-ledger-hash>
```

The response reports the ledger entry, issuer account, flags, asset scale and outstanding amount in atomic units. Two distinct peer responses must agree. A conflicting response or insufficient validated observations holds the result. The preview records observed ledger state. Legal share-class identity, ownership, settlement and off-chain reconciliation each require separate evidence. The preview accepts no payment and issues no signature.
