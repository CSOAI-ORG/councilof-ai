# Google for Startups Cloud — owner click pack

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

**Do not submit from an agent session.** Owner applies.

Official FAQ: https://cloud.google.com/startup/faq  
Apply: Google Cloud startup program (needs an 18-character **billing account ID**). Business email must match the public website domain **and** the billing-account email.

## Which tier is honest

| Tier | Public number | Bar | CSOAI |
|---|---|---|---|
| Start | up to ~$2,000 / 1 year | Digital-native, MVP, no institutional equity required | **Default.** We have a live site + mill. |
| Scale | up to $200,000 / 2 years | Institutional equity (pre-seed–Series A; Series A within 12 months), founded <10y, not already >$5k GCP credits | **GAP** unless Owner has a round we can link publicly. |
| Scale AI-first add-on | up to +$150,000 (cap ~$350,000) | Scale + AI-first | Same GAP. |

Do not apply as Scale with a fake SAFE. Start is SHIP-or-no.

## Form fields (paste)

| Field | Value |
|---|---|
| Legal name | CSOAI Ltd |
| Website | https://councilof.ai |
| Email | nicholas@csoai.org |
| Country | United Kingdom |
| Company number | 16939677 |
| GCP billing ID | (Owner pastes the 18-char ID — not git) |
| Product | Council OS: signed GSPC measurement board, browser verify, Hub mill |
| How we would use GCP | Optional replica of the public site + artifact store. Production today is Cloudflare Pages + mill GPUs elsewhere. Credits are not a claim we run the board on GCP. |
| Funding | None / bootstrapped |

## Short description

CSOAI Ltd measures general-purpose AI systems and publishes signed cards. We are a measurement body, not a notified body and not a certifier. Google Cloud credits, if granted at Start tier, are infrastructure — they are not a Google endorsement of any score.

## Do not write

Certification · notified body · Scale-tier numbers we did not qualify for · token.

