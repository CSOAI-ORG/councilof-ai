# Local settlement acknowledgement recovery — 21 December 2026

Research only. No production payment, live wallet, public blockchain, canonical measurement, deployment, or independent human approval. This extension addresses a specific failure window identified in the existing local distributed-authority experiment: a payment or refund settles, then the gateway exits before recording the acknowledgement.

## Reproduce

Node 22+, npm, disposable local disk space. Direct package versions are pinned; transitive dependency lock is not included. In this directory run:

```sh
npm install --ignore-scripts --no-audit --no-fund
node reconcile.cjs
```

The harness starts a private loopback Ganache chain, compiles a TEST-only contract and makes fresh disposable EIP-712 authorizations using @x402/evm's ExactEvmScheme. It creates local intents before payment, kills the worker at explicit post-confirmation checkpoints, and restarts independent worker processes. Reconciliation reads matching events, checks contract code, chain ID, amount and settlement mapping. The separate authority/delivery fixture determines whether the refund can proceed; a payment is not permission to disclose or refund. The replay uses explicit exit codes, not a power-loss test. The chain itself remains running; the journal is local to this harness.

## Recorded result

M2 Apple Silicon, Darwin arm64, Node 22.16.0, npm 10.9.2: four payment exits (73), one refund exit (74), one confirmed refund reconciled twice, zero extra refund transactions, three held cases (unknown grant, delivered, wrong evidence binding), one unpaid case, and final TEST balances of 97 payer / 3 recipient. Four transfers of one TEST unit and one refund occurred. Transaction hashes are receipts on an ephemeral private test chain only and cannot be looked up on a public explorer. The raw JSON is retained as result-m2.json.

## Boundaries

The test contract is not a drop-in ERC-20 or audited facilitator; it is an EIP-3009-shaped fixture. Authority and delivery state are trusted local fixtures, not independently signed distributed state. There is no verified atomic link between consensus withdrawal and refund; competing workers, chain reorg, chain/RPC loss, journal tampering, crash during intent creation, permanent disk loss, and production integration remain untested. The initial execution used actual Node processes and EVM transactions; it makes no new cryptographic primitive, unhackability, or legal/commercial compliance claim.

Official reference: https://eips.ethereum.org/EIPS/eip-3009 and https://github.com/x402-foundation/x402/blob/main/specs/schemes/exact/scheme_exact_evm.md
