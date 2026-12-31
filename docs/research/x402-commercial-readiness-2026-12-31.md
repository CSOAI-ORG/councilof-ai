# x402 commercial readiness: the 11 January lapse, and who can find the doors (31 December 2026)

Self-run diagnostic on this repository and on public indexes. Unsigned. Not a GSPC
measurement. It changes no board row, no signed file and no price. Every figure below was
read today from the code or from a live index, not carried from memory.

Two questions, because they are the two halves of a sale: **what does a door cost**, and
**can a buyer find it**.

## 1. The launch campaign lapses on 11 January 2027

`X402_LAUNCH_CAMPAIGN` (`csoai-launch-30d-20260911`) prices six existing-data doors at
$0.02. Ruling #16 extended `ends_at` to `2027-01-11T00:00:00Z` so the standard amount
could apply **once the paid route had been proven with a stranger**. Its own words: "0-1
independent payers so far, so letting the standard amounts apply would raise the Art 50
door about 2,500-fold and the evidence bundle about 25,000-fold before the paid route had
been proven with a single stranger."

That condition is now met. `GET /api/revenue` records **4 distinct non-self payers** and
**5 non-zero settlements** all time. So the extension's stated purpose has been served, and
the lapse is live business rather than a hypothetical.

What changes at midnight UTC on 11 January, derived from `_skus.ts` rather than typed:

| door | to 10 Jan | from 11 Jan | factor |
|---|---:|---:|---:|
| `issuance:reserve` | $0.02 | $0.02 | no change |
| `request_attestation:per_request` | $0.02 | $0.02 | no change |
| `receipts_batch:per_batch` | $0.02 | $0.10 | ×5 |
| `art50_marking_evidence:pack` | $0.02 | $25.00 | ×1,250 |
| `provider_diff_feed:history_batch` | $0.02 | $25.00 | ×1,250 |
| `evidence_bundle:bundle` | $0.02 | $250.00 | ×12,500 |

Two doors do not move, because a campaign that offers the standard price is not a campaign
and the builder already labels those `STANDARD`. Four move, and nothing has to be deployed
for it to happen: the builder compares `now` against `ends_at` on every challenge.

`functions/api/_x402_campaign_lapse.test.ts` pins this. It drives the production builder
through its own injectable clock (`X402_PROMO_NOW`) at one second either side of `ends_at`
and asserts each door's amount, its `pricing_basis`, its `campaign_id`, and that the
challenge stays well-formed enough for an off-the-shelf client to pay after the lapse. It
asserts arithmetic, never a price: every expected figure is resolved from `_skus.ts` at run
time, so changing a band changes the test's expectations with it. It guards the mechanism,
not any amount.

**Nothing here recommends a price.** Whether the campaign lapses or is extended again is an
owner decision about money. What this removes is the possibility of being surprised by it.

A buyer is not surprised either: `csoai_pricing.normal_amount_atomic` has carried the
standard amount in every challenge throughout the campaign, so the price after the lapse
has been published all along.

### The recurring tiers have no door

Reading which `(sku, tier)` pairs any endpoint actually charges found ten. None of them is
an annual tier. These exist in the price table and are charged by nothing:

| sku and tier | price |
|---|---:|
| `receipts_batch:base_yr` | $10,000 / year |
| `enterprise_rail:base_yr` | $10,000 / year |
| `provider_diff_feed:partner_feed_yr` | $5,000 / year |
| `issuance:recompute_yr` | $1,000 / year |
| `evidence_bundle:recompute_yr` | $1,000 / year |

Outside `_skus.ts` the only reference to any of them in the whole of `functions/` is a test
asserting that `partner_feed_yr`'s label reads `ESTIMATE`. So every purchasable door is a
per-request artefact, and the only products shaped like recurring revenue are price-list
entries a buyer cannot reach. That is a plainer explanation for the absence of recurring
revenue than either the rail or the campaign, and it is the one thing on this page that is
engineering rather than a decision.

## 2. Who can find the doors

The estate's own published population read for this (`/api/pop/x402-bazaar`) states `n:
null`, `state: INDEXED`, `as_of: 2026-09-17` — unmeasured, and three and a half months
stale. Rerunning the estate's own instrument, `scripts/interop/x402-bazaar-audit.py`, today:

| index | scanned | ours found | declared doors indexed |
|---|---:|---:|---|
| PayAI facilitator discovery | 26,327 | **7** | 7 of 32 |
| Coinbase CDP x402 Bazaar | 60,013 | **0** | **0 of 32** |

So the doors are discoverable in the smaller index and, on today's read, in none of the
larger one. Two qualifications, both the instrument's own:

- **Absence is not determinate.** Offset pagination over a live index is not a
  transactional snapshot, so a multi-page read can establish presence but never definitive
  absence. `absence_determinate: false` is recorded on the CDP reading.
- The seven PayAI listings carry `service_name: null` and `tags: null`. They are present
  but unnamed and untagged, so an agent browsing by name or by tag does not meet them even
  though the row exists.

### Why the published read has been unmeasured since September

The audit's CDP read fails whenever the index's declared total shrinks mid-walk. Today:
`ValueError: requested offset 60012, response reported 60000` after 601 pages. The guard
exists to catch pagination drift, but on a 60,000-row index that churns while being read it
will fire often, and it converts a completed 601-page walk into `UNCHECKABLE` — which is
how a dedicated single-source run can observe 60,013 rows while the combined run reports it
could not read the index at all. Both happened today, minutes apart.

That is a defect in the instrument, not in the index, and it is why nobody can currently
say whether the largest x402 index lists these doors. The faithful repair is to degrade a
shrinking total to a partial read — scanned count kept, `population_complete: false`,
`absence_determinate: false`, which the reading already carries — rather than discarding
the walk. It is not made here: it changes a measurement instrument, and that belongs in its
own change with its own test.

## What this does not establish

- Not revenue. A 402 is not a settlement, a listing is not demand, and none of these
  figures is a payment.
- Not a price recommendation. The lapse table is arithmetic from the committed bands.
- Not a definitive absence from the Coinbase index, for the reason given above.
- The PayAI and CDP readings are a single day's read of a live view.
