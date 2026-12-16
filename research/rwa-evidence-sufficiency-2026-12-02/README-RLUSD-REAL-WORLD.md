# RWA research — real RLUSD issuer/document/XRPL AccountRoot replay
**CSOAI · 2 December 2026 · unsigned, read-only evidence packet, not a canonical capsule**

## Real source observation
- Ripple's official [RLUSD issuer documentation](https://docs.ripple.com/products/stablecoin/developer-resources/rlusd-on-the-xrpl) states the Mainnet XRPL issuer **rMxCKbEDwqr76QuheSUMdEGf4B9xJ8m5De** and RLUSD currency hex **524C555344000000000000000000000000000000**. This is issuer-published information, not a signature or actual reserves examination.
- Ripple's [reserve transparency](https://ripple.com/products/stablecoin/transparency/) and [legal user terms](https://ripple.com/legal/stablecoin/) were separately read and SHA-256 pinned. The pages alone do NOT prove a specific accountant's report, legal applicability, every token's redemption rights or a contemporaneous bank reserve.
- Two public XRPL JSON-RPC endpoints, **xrplcluster.com** and **s1.ripple.com:51234**, responded to account_info **read-only RPC POSTs** for the same issuer at exactly one validated ledger index. First captured index **108708008**, ledger hash **8c3c83d39a9b089b288b82fe1fff8dc0a8ce9690e2fa848985835c033246c18c**, and selected AccountRoot fields matched across the two responses. That is bounded operator agreement, NOT independently verified network consensus, token supply, authorised title or settlement.
- Second M2 source observation index **108708024**: the published source byte hashes and selected account fields were the same. The correct Frozen→Fluid classification is **MONITOR_ROUTINE_LEDGER_PROGRESS_NO_REVIEW** and zero automatic H.I.M. calls. Ledger progress, changing HTML metadata and selected account-control changes have distinct review priorities. No automatic correction was published.

## Executable methods
- Python: rlusd_issuer_ledger.py; 36 deterministic negative-control tests. Requests only three fixed public official sites and two fixed read-only XRPL account_info RPCs. Never signs a transaction, accesses wallets, issues tokens, settles currency or stores participant records.
- Independent JavaScript: rlusd_receiver.mjs; 30 tests for exact issuer identity, currency, same-index AccountRoot and source SHA re-fetch. It refuses false SCITT receipts, invented owner rights, human mandates and GSPC admission.
- Actual archived source packet: rlusd-actual-issuer-accountroot.json. Separate later readback: rlusd-followup-source-diff.json. JS live replay: rlusd-js-live-replay.json. All are **unsigned**, time-bound research records.
- The first live Node replay reproduced all five source paths and scoped observations. A later HTTP source change or pruned old ledger should produce UNCHECKABLE/HOLD, not a fabricated match.

## Standards and architectural fit
RFC 9943 provides the SCITT Signed Statement/Transparency Service/Receipt architecture; RFC 9942 gives COSE Receipts. The Council's published **individual** draft-templeman-scitt-measurement-capsule-01 is a standards proposal, not an adopted RFC. This experiment emits **no actual Signed Statement, SCITT receipt, OTS or canonical JCS measurement capsule**. Admit evidence through the *existing* Venturi 0.2/0.3 and current GSPC owner after method/rights qualification, not by pretending plain JSON source hashes are a root ceremony.

Issuer source → same-ledger two-endpoint observation → applicable GSPC scope/Method → canonical capsule where authorised → original signer's signature/optional independent TS receipt where really registered → changed-source Claim Maintenance → institution-authenticated MEOK H.I.M. decision and separate actual effect witness. A capsule is an observation in an issuer-owned digital twin's **evidence thread**, not the twin's ledger or legal register.

FINOS CDM Tokenized Assets and ISO 20022/COBOL are potential *event and monetary representation* mapping targets, not ownership evidence. The historical BUIDL public Council reader separately remains unreconciled with its transfer agent. The 33 archived capsule count, 33 proposed voters and current 34 GSPC axes are different roles and may not be conflated.

## Run on public sources
Python 3.9+; Node 22+; no third-party packages or credential:

1. python3 -m unittest -v test_rlusd_issuer_ledger
2. node --test rlusd_receiver.test.mjs
3. python3 rlusd_issuer_ledger.py --live --out /tmp/my-public-issuer-source.json
4. node rlusd_receiver.mjs --report /tmp/my-public-issuer-source.json --live
5. python3 rlusd_issuer_ledger.py --live --baseline /tmp/my-public-issuer-source.json --out /tmp/my-later-source-diff.json

Review and release gates: independent external reproducer, permitted issuer legal-register and reserve/cash evidence, qualified legal applicability, bank-authorised human mandate, external effect receipt, Council measurement/signing reviewer, protected CI and real paid buyer acceptance. The existing RWA x402 preview/402 challenge is not a payment or fulfilled assurance service. No new always-on watcher or production action is introduced by this research draft.
