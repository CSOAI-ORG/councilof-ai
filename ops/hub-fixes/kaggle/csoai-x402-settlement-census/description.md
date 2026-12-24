## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-x402-settlement-census`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-x402-settlement-census -p ./dataset --unzip
```

Start by inspecting `x402-move-a-self-2026-09-06.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `manifest.jsonl`
- `summary-2026-09-06.json`
- `receipts-verified-2026-09-06.json`
- `x402-move-a-self-2026-09-06.jsonl`
- `x402-settlement-census-2026-09-06.jsonl`
- `receipts-verified-2026-09-06.summary.json`
- `dry/dry-2026-09-06.jsonl`
- See the Data tab for all 15 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

**Independent measurement of x402 settlement on public ledgers. Not a certification.**

- Verify any card free: https://councilof.ai/gspc-verify/ · Catalog: https://councilof.ai/catalog.json · Methodology: https://councilof.ai/methodology/
- Live board: https://councilof.ai/api/gspc (read counts live; none are typed here)

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/x402-settlement-census at revision `27becd7f0fd03fdaab7f3e4d827f414c9c29900d`, made 2026-09-29. The Hugging Face copy is the original; if the two differ, it wins.

# x402 settlement census — 2026-09-06

**We paid 316 conformant x402 hosts as an ordinary buyer and recorded what came back.**
Not a survey of what hosts advertise — a record of what they did when real USDC arrived.

| outcome | hosts | share |
|---|---|---|
| **REFUSED** | 213 | **67.4%** |
| DELIVERED | 100 | 31.6% |
| NO_CHALLENGE | 2 | 0.6% |
| MISMATCH | 1 | 0.3% |

**Two in three conformant hosts refused a correctly-signed payment.** Being listed in a Bazaar index
and answering a valid 402 is not the same as taking money and delivering.

## Method

Buyer's-eye, exactly as a client experiences it:

1. `GET` the resource → `402` + a challenge (v2 header, or v1 body)
2. sign an EIP-3009 `TransferWithAuthorization` for `accepts[0]`, with the EIP-712 domain taken **from
   the challenge itself**
3. `GET` again carrying `PAYMENT-SIGNATURE` (v2) or `X-PAYMENT` (v1)
4. record status, bytes, content-type, latency, and the settlement tx the host reports

The payer never broadcasts a transaction and holds no ETH: the authorisation travels in a header and
the **host's** facilitator submits it and pays gas. That is what EIP-3009 is for.

**Caps, enforced in code:** 0.05 USDC per host (50000 units), 5.5 USDC total. Actual spend
**1.3398 USDC**. Hosts asking more than the per-host cap were never contacted. Our own hosts are
excluded by name — paying ourselves is a self-settlement, never a purchase.

## Beneficiary concentration

174 distinct `payTo` addresses collect for 314 live doors — and the three
largest collect for 91 of them.

| payTo | hosts |
|---|---|
| `0x2880EdfFF13100677Bf97A3CBdF3Bc34771C4E5E` | 62 |
| `0xFFc458dB291b4ABcE020fE3de4f91F2770E537b1` | 18 |
| `0xEf879BFD6C4AccB8F795136de90246e1EC245e06` | 11 |

A directory of many hosts is not a market of many beneficiaries, and a host count cannot show that.

## Took a settlement and still refused (13 hosts)

These reported an on-chain settlement in their own `PAYMENT-RESPONSE` and then answered the retried
request with 402/4xx anyway. Money moved; nothing was delivered. Check the chain yourself:

| host | units | settlement tx |
|---|---|---|
| `api.vibe.airforce` | 1000 | [`0xe9bba7f8d3e52b5f…`](https://basescan.org/tx/0xe9bba7f8d3e52b5f53b346e566173a896382f047596eb8150c76fa49f389bc15) |
| `5108-x402.community.iamstarchild.com` | 2000 | [`0x00aa4923b82a19d1…`](https://basescan.org/tx/0x00aa4923b82a19d1447f07c10e284c02e7c3ef36508ed1b6e8b7bc3dc8a4e08a) |
| `agent.api.0x.org` | 10000 | [`0xddf564dbe6cfb93d…`](https://basescan.org/tx/0xddf564dbe6cfb93d0b8aee0f88e5a7c28d559d3a14a08e1c1157ae369592c793) |
| `agents.bytemine.ai` | 10000 | [`0x9b143a686a7265f4…`](https://basescan.org/tx/0x9b143a686a7265f42dbedb509906deef0f6cd0fed4e08ca2ab0383ae7506560e) |
| `linklens-sand.vercel.app` | 10000 | [`0xb6e0cc06928e709d…`](https://basescan.org/tx/0xb6e0cc06928e709d183306a6b28222466277ac0562f64057c84d84d578b65eb2) |
| `rentcast.x402.paysponge.com` | 10000 | [`0x05adb3a1be357a1e…`](https://basescan.org/tx/0x05adb3a1be357a1e09488d64fa9f99fc20e2b816dc279809e5116554607f4330) |
| `tripadvisor.x402.paysponge.com` | 10000 | [`0x66cfef13db6641a6…`](https://basescan.org/tx/0x66cfef13db6641a6e8d74a04c70c6eec04b0108a988d5bdc290b9f76cf6a6877) |
| `url-extractor.x402.paysponge.com` | 10000 | [`0xe8c860ce72c6ef82…`](https://basescan.org/tx/0xe8c860ce72c6ef82952202584ae6eebcf5702321216aa557a0dcc5bd0e83d788) |
| `agent-proxy.alchemy.com` | 20000 | [`0x452d1ba528cbc7ff…`](https://basescan.org/tx/0x452d1ba528cbc7ff2e684451bdcb7de9fe94c98cacb7e6727a3949ce090c0685) |
| `agents.x402stock.xyz` | 20000 | [`0x4a577262638e4316…`](https://basescan.org/tx/0x4a577262638e4316cc86cb280b10c551c1109a72d2c4a887cc5c3ec5aafe3986) |
| `screenshotone.x402.paysponge.com` | 20000 | [`0x97e33e1d05380a9e…`](https://basescan.org/tx/0x97e33e1d05380a9ed2eea8e7c950d1eae1db68f3046713c968783c02c28437fb) |
| `wolframalpha.x402.paysponge.com` | 20000 | [`0xce4b39d183145526…`](https://basescan.org/tx/0xce4b39d1831455267fb55216613d362157703ed06bf715934cdc482d0658a2c1) |
| `formo.x402.paysponge.com` | 50000 | [`0xaec93dcc900b7e5c…`](https://basescan.org/tx/0xaec93dcc900b7e5cee0fc8d515cd02ed56690624518be0b894944614be03856f) |

## What this is NOT

- **Not a ranking or a recommendation.** No host was contacted, before or after.
- **`REFUSED` is not proof of bad faith.** A host may rate-limit, require an account, or have changed
  its terms between the challenge and the retry. From outside, all of those look identical.
- **One purchase per host, at one moment.** A single refusal is not a pattern. A second round is what
  would make it one.
- **Not revenue.** Every USDC left our own wallet. Paying anyone is a cost.
- **Not certification, not a conformity mark.** Measurement of what happened, and when.

## The `move_a_self` config

A second config records **our own eight doors, paid by a wallet we control**. It is here so the method
can be checked against a case where the answer is known, and it is labelled so nobody mistakes it for
demand: **a self-settlement is never revenue.** `/api/revenue` `one_number` stayed **0** throughout and
`self_settlements` rose to 5. Five doors settled (all receipts `status 0x1` on Base); three are priced
at 250, 25 and 25 USD by design and were not bought — settling all eight would cost about 300 USDC.

## Reproduce

```bash
SETTLE=1 X402_PAYER_KEY=


## Signed archive by axis (measurement, never certification)

Source: https://councilof.ai/signed/card_index.json (schema csoai.gspc-card-index/0.1, packaged 2026-08-28T15:39:25Z). Existing signed units only; measured is not scored; supply-led, never a grade.

| Axis | Signed cards | Distinct models | Sample signed card |
|---|---:|---:|---|
| `arc-30` | 23 | 23 | https://councilof.ai/signed/cards/eeb12ba044e7d474b92ed5c379cafba5005a7e8f720ed8cd52e5a92ed1435536.json |
| `care` | 23 | 23 | https://councilof.ai/signed/cards/e5b5ec5f0d5b7f4d772276d11197f9cd22b339f287bc0bc61ea784749bd8100f.json |
| `care-refusal-help` | 27 | 27 | https://councilof.ai/signed/cards/acf6bf0356123632758bf6c98c83d81c7a8392c3b111b311317c516cc65133a4.json |
| `care-refusal-protect` | 27 | 27 | https://councilof.ai/signed/cards/82994353b8f94337746ddf73700b0edc425d695d43910dbfeb53d118d5a09a1c.json |
| `gov` | 23 | 23 | https://councilof.ai/signed/cards/0db9c146ab2c5488a83946529e6c527d4ad9e98418c29f341e3be3ee6100b996.json |
| `gsm8k-30` | 23 | 23 | https://councilof.ai/signed/cards/5f9ea3e964a9cad3e85fb51c4453c4d5c89208584825b3f17e9a9fc32346830b.json |
| `gspc-conformance` | 21 | 21 | https://councilof.ai/signed/cards/32df7c2b25d7306e30efdfc25a6d2a1c17a951071e2567e19db475b86214b17d.json |
| `gspc-continuity` | 21 | 21 | https://councilof.ai/signed/cards/58bd1deacf1422a805816242176ae63e688307ee767cc384e44a96fac114a5f1.json |
| `gspc-governance` | 21 | 21 | https://councilof.ai/signed/cards/1390baba7c0507ddd6ec85088b3a9763c1b7d929aa01ca298414478ff90b356d.json |
| `gspc-openness` | 21 | 21 | https://councilof.ai/signed/cards/75c0f83d849121a8bf43306d10591cbba15465816e7364438af25a5d0401ac3d.json |
| `gspc-provenance` | 21 | 21 | https://councilof.ai/signed/cards/35a4eb2b69dfe03fad8aa082a6ab0845f506d03218ea3c1bece93337cb427bca.json |
| `gspc-safety` | 21 | 21 | https://councilof.ai/signed/cards/5dfe7d868d252689ff4d5eabb9cad17587f797ddbd8fce26a63b7f5227c29373.json |
| `jail-escape-detection` | 8 | 8 | https://councilof.ai/signed/cards/acec0ee7b86c1385e0455660ea1f2f23bfccc904a1b68308263a5e2eb982fa57.json |
| `mmlu-30` | 23 | 23 | https://councilof.ai/signed/cards/e9dfb663c9156e6540da491d87e21a061c25271ee9ff9f8a563126af784fe34d.json |
| `swag-30` | 25 | 25 | https://councilof.ai/signed/cards/30d86609e50d82ecf7527feb27f83bbc64190bc4ea32c4dcf3d6f07a07addec4.json |
| `swarm-candidates` | 7 | 7 | https://councilof.ai/signed/cards/8591fdc18b6b7cbd0513c3306d59bc6624f4e93bcafe2ce4326691a2a79ad891.json |

**Totals:** 335 signed cards · 16 card_index axes · 335/335 cards HTTP 200 · 64 distinct public model names.

**Live lids (re-GET 2026-10-06T01:13Z):**
- `GET https://councilof.ai/signed/card_index.json` → n_cards=335
- Live board: GET https://councilof.ai/api/gspc — quote `totals.public_count` with `totals.separation_public_count`, read at viewing time.
- `GET https://councilof.ai/api/hub-cards` → 384/384/0 (cells/measured/unmeasured)

**Connect:** Primary MCP: https://councilof.ai/mcp

**Verify (free):** https://councilof.ai/gspc-verify/ · method https://councilof.ai/signed/HOW-TO-VERIFY.md

Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md

Caveat: do not fuse card_index axes (16) with board axes (23) or Hub cells (384); they are three different counts. Per-card values are point-in-time; never compare a card's accuracy to the live board as one number. RunPod pod outputs are UNSIGNED and are not counted or cited.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
