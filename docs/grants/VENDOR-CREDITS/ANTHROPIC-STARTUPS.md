# Anthropic Claude for Startups — owner click pack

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

**Do not submit from an agent session.** Owner applies from the Claude Console.

Official: https://claude.com/programs/startups  

Public facts (page + FAQ, 2026-08): apply with a Claude **Console** org (not the consumer app), company email, website, short product description. Credits are first-party API only (not Bedrock / Vertex). Amount is not a public constant — do not type $25k unless Anthropic prints it on the form.

**Eligibility tension (leave it on the form, do not paper over it):**
- Marketing: “Venture backed? Apply for free credits and priority rate limits.”
- FAQ: “Do I need VC funding? No.”
- Third-party writeups often add “institutional equity, founded <4 years, not previously credited.”

CSOAI Ltd is a 2026 UK company. If we are **not** institutional-equity-backed, apply honestly as a measurement startup and accept Start-tier / researcher-access if that is what comes back. **Do not invent a round.**

Fallback (safety research, not the startup form): External Researcher Access — https://support.claude.com/en/articles/9125743 — ~$1,000 API credits if accepted.

## Form fields (paste)

| Field | Value |
|---|---|
| Company | CSOAI Ltd |
| Website | https://councilof.ai |
| Email | nicholas@csoai.org |
| Console org | (Owner: create/use the company org; personal Gmail org is the wrong door) |
| Founded | UK Companies House 16939677 (2026) |
| Funding | Bootstrapped / none — do not write a seed round that does not exist |
| What you are building | Signed, re-verifiable measurement of AI systems. Not a competing model lab. |

## Short description

We measure other people’s models against frozen banks and publish Ed25519 cards a stranger can verify. Claude API (if credited) is for harness glue and site agents — not as an Inspect/model-judge scorer, and not as a claim that Anthropic graded the board. Empty cells stay empty.

## Do not write

GPAI Code · we certify · Inspect scorer · model-as-judge as the grade · 2,410 stickers.

