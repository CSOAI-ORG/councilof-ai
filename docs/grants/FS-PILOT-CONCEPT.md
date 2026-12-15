# FS measurement pilot — concept (not a notified body)

> **Measured facts, each naming the endpoint or file that returns it.** Re-fetch before sending.
>
> - **Buyer's-eye x402 census (6 September 2026).** 316 eligible hosts probed. The archive classified
>   the immediate responses as **100 DELIVERED**, **213 REFUSED**, 2 NO_CHALLENGE and 1 MISMATCH.
>   **13 cases had a recorded transfer and an immediate HTTP 4xx response** (0.193 USDC).
>   A 5 December replay matched each transfer to the recorded payer, payee and amount.
>   Eventual delivery, recovery and refunds remain unobserved in the inspected records.
>   [December replay and interpretation](../research/x402-buyer-reconciliation-2026-12-06/README.md).
>   Dataset: <https://huggingface.co/datasets/csoai/x402-settlement-census> — `summary-2026-09-06.json`.
>   *One attempted purchase per host, one moment: a single refusal is not a pattern. 1.3398 USDC spent, all of it ours.*
> - **Revenue.** The non-self-payer and `settled_usdc.count` figures previously
>   quoted here are historical observations. They were not refreshed for this clarification.
>   Re-read `/api/revenue` before a submission and report its observation date, qualifying payments
>   and exclusions.
> - **Hub cells.** `/api/hub-cards` → `counts`. These are **third-party models on the Hub, never our own
>   coverage** — the endpoint says so in its own `population` field.

**Status:** draft. Not a bid. Not a DIGITAL-2026 sector fit. Do not send.

Method: DOI [10.5281/zenodo.21991104](https://doi.org/10.5281/zenodo.21991104).

CSOAI Ltd (UK 16939677) is an independent **measurement** body. We measure public AI surfaces. We are **not** a notified body, not Annex VII, not a conformity-assessment authority, and not a certifier.

## What this is

A **financial-services measurement pilot**: run the existing frozen GSPC banks against **named public** FS AI surfaces (chat, copilot, disclosure pages). Emit **one** Ed25519 card per measured id. Three states only: VALID, INVALID, UNMEASURED/UNCHECKABLE.

Live board remains `GET https://councilof.ai/api/gspc`. The seven financial / labour / reserve cells stay **UNMEASURED** until a frozen bank exists. Firmographics (Santander, JPMorgan, …) are public names, not a claim we measured that firm’s production models.

## What this is not

- Not a notified body, not a certificate of conformity, not “Art 50 certified”.
- Not a 23rd axis. Art 50 / C2PA sit in `bindings.json` until a card verifies (CR-012). HMAC ≠ C2PA.
- Not DIGITAL-2026-AI-DATA-10. That fiche names agri / environment / manufacturing / healthcare / energy. A bank chatbot **fails sector fit** for that call. Use `docs/grants/DIGITAL-2026-AI-DATA-10/` for that call, with a healthcare or energy public surface.
- Not a token, bond, or XRPL grade. Devnet hashes are pointers.
- Not filling empty cells. Not 2,410 Hub stickers.

## Output if the owner runs it

One Hub or domain id at a time, same banks as the mill. Card stamp is **UNCHECKABLE** until FROST 2-of-3 (`#board-attestation-2`). No laptop sign.

Owner decides whether to run it. TUI 4 does not mail supervisors, banks, or Brussels from this note.

