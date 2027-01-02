# Split authority on two machines — 21 December 2026

## Result

Desktop Commander executed separate disposable test signers on two physical Apple Silicon Macs. The operator key existed in M2 process memory. The reviewer key was generated locally on M4 in a mode-0600 test file. Only public keys, a signed challenge and a signed response were relayed through the authorized Desktop Commander session. No production signing keys or live wallets were used. This is split test key custody with a centrally relayed transport, not independently administered human approval or multi-host consensus.

M2 ran the pinned x402 exact EVM SDK with the existing disposable test contract and confirmed one transfer of one TEST unit. It held a release with payment alone or a duplicated operator signature. M4 verified the operator signature and pinned digest, encrypted and opened the existing local experimental capsule with its vault and confirmed local replay rejection. It then signed the precise challenge bytes. M2 verified both distinct signatures, the exact report digest, time limit and exclusive local spent record, releasing the 213-byte report once. Seven M2 hold controls, three M4 reviewer negative controls and one M4 capsule replay control passed. The signed input includes a chain, contract code hash, payer/payee, payment nonce, order, resource digest, action, audience, expiry and both key fingerprints.

Separately the previously pending M4 v3 recovery run completed successfully. All three platforms (native M2, native M4 and local Red Hat UBI Linux on M2) now have observed v2 and v3 passes.

## Verify

```sh
node verify-split.cjs split-authority-result.json
```

This checks two distinct Ed25519 signatures on the same bytes and recorded invariants. It does not independently attest physical key custody, real settlement, trusted time or the truth of the measurement. The EVM transaction hash is from a disposable loopback chain only. The challenge and result contain public, test-only identifiers. The signed report explicitly declares authority false.

## Reproduce

Use the existing package.json and Test-events.sol in this directory. M2: install pinned direct dependencies, use Node 22+ and run split-authority.cjs. Before running, replace the hardcoded disposable reviewer public key with a fresh locally generated M4 test public key. M4: install cryptography in an isolated environment, place the matching test reviewer private key (PEM mode 0600) at split-reviewer/reviewer.pem; never transfer it to M2. Relay the emitted challenge object as split-reviewer/challenge.json and the independently observed operator public-key SHA-256 as split-reviewer/operator-pin.txt. Run python split-reviewer/review.py, which imports the existing experimental vault and reads report.json. Relay only review.json to the fresh M2 split-run directory named in its console output, using an atomic file rename. Never run this with live wallets or production authority. Result files are fresh each run; the test intentionally expires. The captured source and result are available next to this report.

## SDK integration candidate

The existing MEOK Python SDK package source was fetched and loaded with a new offline research verifier module. Its test function ran against the real recorded two-device receipt and eight negative checks. The module pins both external public keys and expected challenge digest, takes an explicit verification time, does not call a network, and cannot authorize a live release. The package's existing HMAC protocol is preserved. GitHub refused branch creation in the SDK repository (403 integration permission), so the tested candidate is attached here with its original test. No SDK distribution or production route was changed. Run the test in a checkout of the SDK with cryptography installed by copying the candidate into meok_sdk/research_authority.py and test into tests/test_research_authority.py, then copy split-authority-result.json to tests/fixtures/split-authority-result.json.

## Remaining gates

The prior archived product router package was not located in the current local scratch path or indexed repo search. The local capsule uses the existing research vault, not an authenticated production M3C/MEOK/SovOS release path. The signers use a shared trusted orchestration channel; no direct peer networking, independent key custodians, persistent multi-host quorum, authenticated live revocation, durable distributed atomic commit, external facilitator interoperability or public-chain finality has been verified. The existing proof is an isolated engineering experiment and no production deployment occurred.
