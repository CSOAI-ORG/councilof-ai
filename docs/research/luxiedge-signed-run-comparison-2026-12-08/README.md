# What the LuxiEdge study receipts distinguish

On 7 December 2026 LuxiEdge returned three sets of signed inference records for Council of AI’s fixed 32-prompt governance workload. LuxiEdge reported two runs on an RTX 3090 and one on an RTX 4090. This 8 December comparison asks a narrower question. Could a reader distinguish those reported runs from the signed messages alone?

## Results

All 96 entries in the three study directories verified under the study’s designated key. They contain **64 distinct signed envelopes**. In the two RTX 3090 directories, all 32 corresponding signed payloads and envelopes match byte for byte. For each 3090–4090 comparison, the device model is the only differing signed field in each of the 32 pairs. The signed commitments to input tokens, output tokens and per-step fingerprints match across all three directories.

| Pair in the delivered archive | Comparable jobs | Same three commitments | Identical signed envelopes |
|---|---:|---:|---:|
| First and second 3090 directories | 32 | 32 | 32 |
| First 3090 and 4090 directories | 32 | 32 | 0 |
| Second 3090 and 4090 directories | 32 | 32 | 0 |
| First 3090 and separate package check | 32 | 32 | 0 |

The fourth directory contains a separate 32-item check for package 1.0.2. Its signed payloads match those in the first 3090 directory. Its installation used a different key, which yields different envelopes. This fourth directory is excluded from the count of 96 study entries. The package’s requested temperature of zero is recorded outside the signed message. The effective signed settings include top-k 1, temperature 1.0 and seed 2026.

The supplier’s separate run logs and metadata describe the execution schedule. The signed messages contain a job ID and device model. A run-specific ID, time or receiver challenge is absent from those messages. Thus a verifier can count distinct statements and compare their contents. Establishing a separate execution on the same device requires additional occurrence evidence. These observations are consistent with the supplier’s reported reruns.

## Reproduce the comparison

With Python 3 and the Python package `cryptography` installed, run `python verify.py` in this directory. Compare its JSON output with `observed.json`. The verifier checks the pinned keys, signature, job identity and pairing across all four slots. It calculates the counts and differing fields from the signed bytes.

The gzip file contains exactly the original signed payload strings and receipt strings, grouped by supplier directory and job. The grouping is extract metadata. Operators holding the original archive can rebuild the extract with `python extract.py coai-luxi-study-2026-12-07.zip rebuilt.gz` and compare the decompressed bytes. The archive SHA-256 is `2c338f9fc886aeed23333451326dc9614185d21c8ef2c56bf070ff8126ac2698`. On 8 December Council also checked its 182 manifest entries, source token arrays, per-step Merkle roots and decoded-response hashes offline. This smaller public comparison exercises the signed fields. No new inference was run for this analysis.

## Implication for the evidence receiver

A receiver can keep a content identifier for reuse and deduplication, then record a separately signed run occurrence when the number of executions matters to a buyer or evaluator. A run identifier or receiver challenge can be bound to the content digest, job and operator. The current record retains its original meaning. This is a proposed follow-up to test with an operator. There is no hardware attestation, buyer acceptance or accuracy claim from these counts.

Council subsequently imported the three study directories into a position-bound checkpoint. It distinguished all 96 archive positions, including the 32 pairs with identical signed envelopes. The public replay checks those positions and includes a wrong-position control for each pair. [Reproduce the archive-position check](archive-position-verification/README.md)

LuxiEdge ran the study and supplied the signatures. Council of AI supplied the fixed prompts and performed the offline comparison. The source workload selects eight items from each of four classes. Its underlying data credit goes to Athanasios Davvetas, Michael Papademas, Xenia Ziouvelou and Vangelis Karkaletsis, and to Council of AI for the governance-bank adaptation. The extract contains no prompt or generated response text.

[LuxiEdge release source](https://github.com/RegularJoe-CEO/LuxiDemo/tree/ab2ed96ae655991ba69ff080e5ffad0db5d6400a) · [Pinned governance bank](https://huggingface.co/datasets/csoai/gspc-gov/tree/ba036c3c88d1d1fcc69ebe0f832b95dfab9b4557) · [Source benchmark](https://arxiv.org/abs/2603.09435)
