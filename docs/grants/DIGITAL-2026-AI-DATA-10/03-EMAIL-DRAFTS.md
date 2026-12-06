# Email drafts — Owner sends. TUI 4 does not send as Council.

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

Off-list unless they already CCd a list. No `scitt@ietf.org`. No token. No “we implement VRO.” No company number on standards lists (grant mail may name CSOAI Ltd).

Do not send until Owner reads CALL-CONFIRMED (50% not 75%; UK eligibility GAP).

---

## 1. Tiago Pinto — coordinator ask

**To:** (Owner fills — donttrustverify.pt)  
**Subject:** DIGITAL-2026-AI-DATA-10 — measurement + your OTS rail; would you coordinate?

Tiago,

CSOAI publishes a signed measurement board (22 slots, 15 measured, 7 empty) and Ed25519 cards that strangers verify without trusting us. We are not a certifier.

DIGITAL-2026-AI-DATA-10-COMPLIANCE (Digital Europe) closes **1 October 2026, 17:00 Brussels**. Lump sum, **50%** (this topic is not 75% SME). Open-source systems required. Minimum **three beneficiaries in three eligible countries**.

Your public work — OpenTimestamps onto Bitcoin — is the time-anchor we do **not** have (`tsa.status: err` on our kernel). The join is **OTS on `content_id`**, not XRPL (our two hashes are **devnet** Payment + CredentialCreate pointers).

Would you consider **coordinator**, with CSOAI as measurement partner if the UK is eligible as a DEP beneficiary (we have not confirmed that)? Concept note attached. A 48-hour call this week would tell us whether to assemble PICs or stop.

We will not submit until you or another eligible partner confirms coordination.

Nicholas Templeman  
Council of AI · nicholas@csoai.org

---

## 2. Emek Can Doğru — Conarium LoI

**To:** (Owner fills)  
**Subject:** DIGITAL-2026-AI-DATA-10 — Conarium receipts as a named second rule

Emek,

We pin Conarium MIT at `dogrucanemek-alt/conarium` `22055ea1…`. Receipts stay **yours**: `preimage_rule: conarium-v0.1`. They do not merge into GSPC card-v1.

If you can join as a partner (Turkey’s DEP association must be checked for **beneficiary** vs associated), we need a **letter of intent** stating: Conarium provides an offline-verifiable Ed25519 receipt layer; CSOAI dispatches by named rule; no silent format merge.

We are assembling a Digital Europe COMPLIANCE proposal. Coordinator is not assumed. Concept note attached.

Nicholas Templeman  
nicholas@csoai.org

---

## 3. Joel Hillier — standards advisor (map only)

**To:** [address removed]  
**Subject:** DIGITAL-2026-AI-DATA-10 — VRO as a map, not an implementation

Joel,

We read `draft-hillier-certisyn-ai-governance-verified` as a governance-attestation profile (VRO, eight control areas, Art 14/50). **We have not implemented VRO.**

Possible map (not a grade): jail/art5 ↔ Art 50 disclosure; care/governance ↔ Art 14 oversight. Financial GSPC cells stay UNMEASURED.

Would Certisyn join as **standards advisor** (likely associated partner — US entities typically cannot take DEP funds)? Separately: if an interop report is deposited, do you want CSOAI named, and may we send exact map wording for your review before anyone files it?

No session ask. Concept note attached.

Nicholas Templeman  
nicholas@csoai.org

---

## 4. Fraunhofer SIT — research partnership

**To:** (Owner fills — Birkholz / SCITT contact, not a spray at scitt@)  
**Subject:** DIGITAL-2026-AI-DATA-10 — GSPC cards as payload for a future SCITT TS

We publish Ed25519 measurement cards and a board stamp (`#board-attestation-1`). Spine lists `scitt` as a **package name**. We have **no Transparency Service** and no `POST /entries`.

RFC 9943 / SCRAPI is your architecture. Join point: register **existing card bytes**, not a new format. We do not claim to run a TS.

Would Fraunhofer SIT consider a research partner role on DIGITAL-2026-AI-DATA-10 (DE is eligible)? Concept note attached. Coordinator not assumed.

Nicholas Templeman  
nicholas@csoai.org

