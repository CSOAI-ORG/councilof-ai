# Pass to TUI 1

> **Measured facts, each naming the endpoint or file that returns it.** Re-fetch before sending.
>
> - **Buyer's-eye x402 census (6 September 2026).** 316 eligible hosts probed. The archive classified
>   the immediate responses as **100 DELIVERED**, **213 REFUSED**, 2 NO_CHALLENGE and 1 MISMATCH.
>   **13 cases had a recorded transfer and an immediate HTTP 4xx response** (0.193 USDC).
>   A 5 December replay matched each transfer to the recorded payer, payee and amount.
>   Eventual delivery, recovery and refunds remain unobserved in the inspected records.
>   [December replay and interpretation](../../research/x402-buyer-reconciliation-2026-12-06/README.md).
>   Dataset: <https://huggingface.co/datasets/csoai/x402-settlement-census> — `summary-2026-09-06.json`.
>   *One attempted purchase per host, one moment: a single refusal is not a pattern. 1.3398 USDC spent, all of it ours.*
> - **Revenue.** The non-self-payer and `settled_usdc.count` figures previously
>   quoted here are historical observations. They were not refreshed for this clarification.
>   Re-read `/api/revenue` before a submission and report its observation date, qualifying payments
>   and exclusions.
> - **Hub cells.** `/api/hub-cards` → `counts`. These are **third-party models on the Hub, never our own
>   coverage** — the endpoint says so in its own `population` field.

```
KEY=2-of-3. Implement. No SIGNED until ceremony.
```

Click 1 is **locked: 2-of-3** (split keys; e.g. FROST / cb-mpc across nodes, later `did.json` `#board-attestation-2` only after ceremony).

Until those split keys **exist and verify**:

- Print **`STAMP=UNCHECKABLE`** for that path.
- **Do not print SIGNED.**

This does **not** un-sign the living board under `did:web:csoai.org#board-attestation-1` (already on `GET /api/gspc`). Do not mix the two keys. Do not laptop-sign. Do not mainnet-mint a GSPC grade.

No SIGNED on 2-of-3 until TUI 1 completes the ceremony and a stranger can verify.

