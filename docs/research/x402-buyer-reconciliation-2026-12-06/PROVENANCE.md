# Source and reuse inventory

Prepared 6 December 2026. This packet preserves the original measurements and signed record bytes from the Council research kit whose SHA-256 is 7e768f009e34660472e149772c0e4ffcf5715c1ad698c55398d4a6476a4994eb. It adds publication context and a source inventory. Every bundled file appears in SHA256SUMS.

## Components and source terms

| Component | Origin and included material | Reuse basis documented in the source |
|---|---|---|
| Top-level replay, synthetic fixtures, analyst summaries and adapters | Council of AI research work. The synthetic nine-case experiment used Council-operated MEOK inference and local test keys. The reconciliation exercise has 56 synthetic cases. | The input kit includes no standalone licence for Council-authored code. Council owns the publication decision for its own contribution. A hosting repository can specify applicable terms. |
| Council census extracts | Original Council JSONL records for two days, reduced daily tables, selected settlement records and source references. The derived work retains the dataset credit and marks reductions. | The Council dataset card declares CC BY 4.0. Source references and the licence URL are carried in the period and follow-up READMEs. |
| Melchiorre Oliva x402-measure records | Two unmodified signed observation files, signature files and index public key at revision 507328eabd960d31fd9e1c22fb9a52dc690617e9. | The upstream repository declares MIT. Its original licence is included at extension/signed-census/inputs/publisher/LICENSE. |
| vet402 data | Selected factual purchase fields, reduced aggregate tables, correction events, source hashes and references. Raw private buyer response bodies are absent from the supplied extract. | The source declares CC BY 4.0. Attribution, transformation descriptions and source dates appear in extension/periods/README.md and extension/followup/README.md. |
| Sluzen SDK 2.2.0 | Two exact published JavaScript modules with pinned hashes and a minimal module-loading package declaration for the local recovery exercise. | The publisher's Vectis ISC licence accompanies the modules at extension/operator/sluzen-2.2.0/LICENSE. |
| Public buyer/checker examples | Minimal exact structured data used for cryptographic and arithmetic verification. It includes signed receipts, public keys, buyer-posted request and result data and the declared acceptance criteria. The five saved comment excerpts consist of necessary JSON or Base64 blocks. | A general licence for the quoted public discussion records was not stated in the retrieved material. The packet identifies the authors and exact original comment URLs. These records support reproduction of the reported checks. Permission for broader reuse should come from their authors. |
| AgentBadge XRPL examples | Two historical signed transactions publicly referenced in the operator's article, selected ledger fields and archived server coverage. | Public ledger facts and the minimal signed transaction bytes required for local verification are credited to the original operator and XRPL sources. General reuse of the article is governed by its publisher's terms. The article text is not bundled. |
| PaidFor reference calls and classification notes | Two selected factual call records with published nonces and references, plus a summary of the producer's classification rules. | Original repository revisions and the independent reviewer comment are linked. The packet assigns no new licence to those upstream records. |
| Base and XRPL provider observations | Reduced responses to historical read-only ledger queries, including block, log and observed finality fields. | These are unsigned provider observations. Endpoint names and retrieval times identify provenance. Cryptographic verification of a signed transaction and provider-reported chain inclusion have different evidence requirements. |

## Original public sources

- Council of AI, x402 Settlement Census, CC BY 4.0. [Dataset](https://huggingface.co/datasets/csoai/x402-settlement-census) · [Pinned daily records](https://huggingface.co/datasets/csoai/x402-settlement-census/tree/fca62a377e0a0cde8ace44cb59e7f40758c16d50/dry)
- Melchiorre Oliva, x402-measure. [Pinned source and licence](https://github.com/meloliva14/x402-measure/tree/507328eabd960d31fd9e1c22fb9a52dc690617e9)
- vet402 Inc., vet402 Observatory. [Methods and data definitions](https://vet402.com/observatory/methodology) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Vectis, Sluzen SDK 2.2.0. [Versioned npm record](https://registry.npmjs.org/@sluzen%2fsdk/2.2.0)
- Holistis, hheskihoran and babyblueviper1, publicly shared purchase records. [Buyer records](https://github.com/x402-foundation/x402/issues/2887#issuecomment-6928069893) · [External checker](https://github.com/x402-foundation/x402/issues/2887#issuecomment-6928305549) · [Countersigned receipt](https://github.com/x402-foundation/x402/issues/2887#issuecomment-7169662509)
- Paul Spread, AgentBadge operator account. [Public article and transaction references](https://dev.to/spread2009/we-put-an-xrp-paywall-on-a-live-api-and-a-script-paid-it-with-real-money-3386)
- PaidFor, selected public comparison calls and classification source. [Pinned data](https://github.com/sarmadahsan/paidfor-data/blob/aa6912c9cf4f3b0faed5c1b8a26107d06960e087/stress.json) · [Classification rules](https://github.com/sarmadahsan/x402-audit/blob/849a46aed58e24e40558ec24a85ffafb87d1f13a/docs/taxonomy.md)

## Publication edits

The public copy omits the unsent working-group invitation and prospective partner/recruitment wording. Its README names the public evidence purpose and clarifies that the twelve recent transfer matches were later extended with buyer-source payer and payee fields. The operator-return form remains a blank template with a field for permission to attribute or publish a future return. The executable analyses, expected results, signed records and third-party notices retain their exact bytes. The two model-response files below carry an explicit metadata redaction.

The original weekend brief is a separate internal document with private correspondence references. It is outside this packet. Public source links in this packet can be used for a research report and independent replay.

## Public model metadata redaction

On 7 December 2026, Council replaced twenty occurrences of an internal model identifier with the literal `[redacted internal model identifier]` across two public JSON derivatives. In `replay/model-answers.json`, the changed fields are `expected_model` and the `raw_response.model` metadata field in each of nine cases. The same ten fields are changed under `live_model_text` in `x402-pilot-evidence.json`.

The generated answer text, prompts, case IDs, grades, timestamps, sampling parameters, token counts, endpoint, wallets and numerical observations retain their original values. Both files are unsigned model-response records. All signed fixtures and third-party signed observations retain their original bytes. The label `raw_response` now contains redacted model metadata, so these two published files are derivatives of the captured responses. The redaction does not identify or authenticate the underlying model.

Council retains the unredacted source archive privately. Its SHA-256 is `927a890cec669bc980429ba666c0b9f6c2b44c7535d0999e80a853ccc77daab0`. The original `replay/model-answers.json` SHA-256 is `6c37a63dd000882e000dd3c654edf5e637406c5daf8cfaadc527ce5122dba229`. The original `x402-pilot-evidence.json` SHA-256 is `0013a5961b7359eacf08bcd34bc4022486f4b9b6811e0c56b80090ad4016e675`. The archive's refreshed `SHA256SUMS` binds every published derivative. The correction concerns metadata disclosure and preserves the reported observations.

## Reproduction boundaries

Run `python3 -B verify-purchases.py` with Python 3.9+ and cryptography installed for the historical purchase checks. The published SDK recovery exercise uses Node 18+ and the bundled modules. Folder READMEs specify further commands.

The offline checks compare retained source extracts. The original source manifests identify full-source hashes and dates. Some rolling export populations are represented by reductions, so a corpus-wide absence claim remains a dated collection observation. Archived RPC responses allow reproduction of the analysis under their recorded fields. They supply no independently authenticated proof of blockchain inclusion. The source data can support a narrow reported conclusion while leaving the buyer's eventual outcome open.
