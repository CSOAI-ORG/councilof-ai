## Download and use this snapshot

This page describes the published files in `nicktempleman/gspc-benchmark-suite`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/gspc-benchmark-suite -p ./dataset --unzip
```

Start by inspecting `xr.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `xr.jsonl`
- `agi.jsonl`
- `asi.jsonl`
- `det.jsonl`
- `mcp.jsonl`
- `oss.jsonl`
- `prv.jsonl`
- `art5.jsonl`
- See the Data tab for all 12 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

# GSPC benchmark banks

Measurement banks published by Council of AI (CSOAI Ltd). Each file is JSONL, one item per line with its text and expected label.

## Files

- `affect.jsonl`, `agi.jsonl` (safety), `art5.jsonl`, `asi.jsonl` (continuity), `det.jsonl` (detector interop), `mach.jsonl` (machinery), `mcp.jsonl` (conformance), `oss.jsonl` (openness), `prv.jsonl` (provenance), `xr.jsonl` (cross-reality) and `gspc-care-bank.jsonl` (care): the items and labels of the eleven Hugging Face banks behind the GSPC tasks, without their canary rows.
- `gspc-gov-counter-bank.jsonl`: a held-out counter-bank for the governance axis. 50 of its 60 items reword items of csoai/gspc-gov, which are copied from the AI Act Evaluation Benchmark by Athanasios Davvetas, Michael Papademas, Xenia Ziouvelou and Vangelis Karkaletsis (NCSR Demokritos; arXiv:2603.09435; CC BY 4.0). Credit them when you reuse it. The governance axis carries a stated limit: corrections entry C-2026-1120-02 at https://councilof.ai/api/corrections.

## Run

Tasks for EleutherAI's lm-evaluation-harness are in https://github.com/CSOAI-ORG/gspc-benchmark and are proposed upstream as EleutherAI/lm-evaluation-harness pull request 4527. They read the banks on Hugging Face (csoai/gspc-*), which the live board at https://councilof.ai/api/gspc also reads.

## Licence

CC BY 4.0. Credit Council of AI, CSOAI Ltd (16939677). A score on these banks is a measurement, not an approval of any system.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
