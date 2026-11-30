# Replaying the A2A capsule batch’s own correction

Council of AI research supplement · 30 November 2026

The 33 published A2A capsules preserve a historical correction to the Council's card-signature measurement. The source census version 0.1.1 records a change in the canonicalisation rule used for some cards. The earlier census remains available at its original digest.

## Result

All 33 capsules bind the exact correction-evidence file. Nineteen card digests join to detailed rechecks in that file. Seven verdicts changed and all seven carry a pointer to the exact predecessor and successor records and match the corresponding detailed recheck. Six recorded verdicts moved from VERIFIED to FAILED and one moved from FAILED to VERIFIED. The other 26 kept the same verdict. The 14 capsules without a matching detailed row in this file still bind the evidence-file digest, with their row-level detail reported separately. The archive contains no effect reference. This replay is first-party verification of historical lineage and does not remeasure live endpoints.

## Reproduce

Download these exact public inputs into one folder.

- [capsules.jsonl.gz](https://huggingface.co/datasets/csoai/measurement-capsules/resolve/d0de65a18eda12a2cddcd14aadc394bfc2366239/v0.2/a2a_card/capsules.jsonl.gz)
- [Original census](https://councilof.ai/interop/a2a-card-census-2026-09-25/record.json). Save this file as `original-census.json`.
- [record.v0.1.1.json](https://councilof.ai/interop/a2a-card-census-2026-09-25/record.v0.1.1.json)
- [correction.v0.1.1.evidence.json](https://councilof.ai/interop/a2a-card-census-2026-09-25/correction.v0.1.1.evidence.json)

Run `python3 replay-a2a-lineage.py /path/to/inputs`. The program checks each file's pinned digest and joins detailed evidence on card digest. Keep the original and successor references in the receiving workflow. A changed verdict warrants review of dependent claims. A missing details row should retain its own evidence limitation.

[Batch verification and exact download links](https://councilof.ai/measurement-capsules/v0.2/) · [Correction guide](https://councilof.ai/blog/measurement-capsules-checking-a-corrected-source/)
