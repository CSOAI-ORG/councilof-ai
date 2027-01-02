# Authority-bound paid response and restart research — 21 December 2026

## Changes and real execution

The existing authorized GitHub CLI on a physical Mac could write the SDK repository; its connector had rejected branch creation. The opt-in detached evidence verifier is now in [SDK draft PR #1](https://github.com/CSOAI-ORG/meok-sdk-python/pull/1), with real captured test receipt, optional cryptography extra, and eight negative assertions. The actual SDK checkout passed; both existing pre-commit and pre-push hooks separately passed 13 proxy-path unit tests (three live tests deselected each time). No credential or organization permission was changed and no SDK release was published.

A fresh two-device test used the archived product router and existing experimental encrypted capsule vault. The actual archived router's 22 native unit tests passed. A separately generated reviewer key on the second Mac signed only after checking the signed router manifest digest, the fixed public report digest, the actual router adapter and capsule. Deny/hold proposals and capsule replay were rejected. The first Mac settled one TEST unit via the x402 SDK and disposable private EVM contract, held seven negative cases and released the original 213-byte report once after checking both signatures. Challenge and response were relayed through Desktop Commander. The verifier checks the two signatures and the manifest binding; the runtime route execution is a recorded observation, not independently attested by the signature. The archived router is not the currently deployed product.

The existing shared paid-response source was inspected and an opt-in wrapper added in this draft at `functions/api/_x402_authority_gate.ts` with `scripts/test_x402_authority_gate.mjs`. It leaves existing callers and payment protocol unchanged. A missing, stale, denied or incorrectly bound injected current-authority decision withholds the prepared body and preserves confirmed settlement echo; it invokes no payment or provider. An accepted fixture delegates to the actual existing exact-byte retention helper. The 16 negative and one positive controls passed on Linux (Node 24.24.0), native M2 (Node 22.16.0) and native M4 (Node 24.22.1 from existing runtime). M4's default Node 26.0.0 failed before the assertions because it no longer supports the built-in transform mode used by the existing TypeScript module tests. No installation was performed. The injected reader in these source-level tests is synthetic and must not be used for real authorization. No route calls this new wrapper yet.

## Prior distributed persistence evidence (independently replayed in this session)

The recorded three-voter private test (two Macs and one Oracle Linux host) ran across separately labelled hosts, stopped/restarted all three processes, preserved 15 orders and refused 15 repeat reservations. The full private verifier independently passed against the recorded evidence in this session. A minimal public subset, `quorum-restart-evidence.json`, includes six signed management observations, three matching signed snapshots after restart and 15 signed duplicate holds. Signatures validate against captured TEST pins. Host labels, times and orchestration are reported observations, not independently verified host identities. The cluster was stopped after testing, not a continuously running production consensus service. The preceding LAN acceptance archive separately recorded 24 test controls and 11 offline tamper controls; its verifier and witness checks were independently rerun successfully. Full transcript remains private; the public evidence is limited to sanitized TEST records.

## Verify

From this directory:

```sh
node verify-spine-bound.cjs spine-bound-result.json
python3 verify-quorum-restart.py quorum-restart-evidence.json
```

Python verification requires cryptography. From repository root, use an existing compatible Node 22/24 runtime:

```sh
node --experimental-vm-modules scripts/test_x402_authority_gate.mjs
```

## Deployment boundary

No live payment, production route, hosted deployment, canonical grade change, customer release, independent human approval or public chain finality claim. The current-authority reader must be implemented against authenticated current consensus, pinned independent keys, revocation/expiry and transaction-specific settlement evidence; the candidate wrapper only binds the supplied trusted reader's result to exact prepared bytes. Reader cancellation is advisory; it must be read-only. KV retention is still non-atomic and may have unknown outcomes. Current policy freshness and actual production claim/consume atomicity are not proven. A read followed by delivery can race revocation. Whole gateway/chain cold recovery, legitimate concurrent delivery, real facilitator interoperability, key rotation, independent custody, restricted production staging authorization, and security review remain open. Hosted OpenShift's last observed state was Unauthorized. Keep the new module uncalled on live routes until those requirements pass. The private chain transactions are disposable identifiers, not commercial settlements.
