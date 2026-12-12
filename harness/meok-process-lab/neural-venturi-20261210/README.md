# MEOK neural Venturi — bounded research candidate, 10 December 2026

**Status: unsigned, unindexed research. Not a GSPC result, model release, production service or independent institutional attestation.**

This study extends the existing MEOK process lab and Venturi measurement-capsule grammar without introducing a second signing root, production endpoint, new scheduler or proprietary SovOS route. The model and test bank are already public and synthetic. No new blind test, model training or customer-domain claim follows from this replay.

## Run the public method

From this directory, with Node 22+:

```sh
node --input-type=module -e 'import {run} from "./neural_ablation_public.mjs"; console.log(JSON.stringify(await run(),null,2))'
uv run --no-project --with rfc8785==0.1.4 python verify_neural_venturi.py
```

The first command re-fetches the two exact Hugging Face input revisions, verifies SHA-256 and reruns the eight arms. The second verifies the retained result files, canonical capsule bytes, metric mapping and batch Merkle root offline. The verifier includes two intentionally altered evidence controls. Do not change inputs to reproduce a claimed result.

| Variant | MAE (fraction of synthetic state) | Rows with max-component error >0.10 |
|---|---:|---:|
| Persistence | 0.0613514225 | 79 |
| Member 0 raw | 0.0430400251 | 114 |
| Member 0 constrained | 0.0234502373 | 61 |
| Ensemble raw | 0.0350163693 | 77 |
| Ensemble constrained | 0.0188549189 | 54 |
| Without member 0 | 0.0209499494 | 59 |
| Without member 1 | 0.0206766877 | 52 |
| Without member 2 | 0.0198248389 | 57 |

All arms evaluate the same 560 published synthetic rows. Worst constrained ensemble component error 0.5234664583; removing member 2 lowers worst error to 0.4622958407 but increases MAE. No routing or promotion gate passed. These are paired descriptive results, not significance or generalisation findings.

## Observed execution

- M2 and M4 local Node: both produced the same normalized aggregate result.
- [Hugging Face CPU job](https://huggingface.co/jobs/csoai/6b1a048e521aa6716e05ae9a): completed, retained exact logged JSON.
- [Cloudflare research preview](https://paired-replay-csoai-neural-ablation-research-20261210.nicholastempleman.workers.dev/): actual HTTP readback matched local/HF structured result; preview is public-data only, not production.
- [GitHub Actions #48451055455](https://github.com/CSOAI-ORG/councilof-ai/actions/runs/48451055455): existing partial-observation training/reproducibility workflow completed; separate protocol, not counted as identical ablation.
- OpenShift CLI returned Unauthorized; no new Red Hat experiment claimed.

Normalized aggregate digest (ten decimal places): `5e49a25c19fd5bbaf5238295d04d2e1f6a8ff9584427f8054358a4db6773acb5`. This is not a raw activation commitment or independent attestation. The eight candidate capsules were built with existing Venturi constructor at commit `5d08ed8e6f53ad8c50f12d282f2a4587273dc173`; candidate root `0706c97f69b9b7ef8e725ba6f40fd5d8a5bfaf9b38b995c1ebc527a3404d7c3b`. The retained root commits only to these unsigned candidate leaves, not the live Council index.

## Acceptance and IP boundary

Use the existing #4703 reciprocal integration, source/time and receiver gates. A separately controlled reviewer must reproduce and challenge the method, include per-case outputs and new sealed scenarios, evaluate tail performance and costs before promotion, and use the existing authorized signing/release path if later eligible. No new proprietary router, private customer inputs, private keys or training recipe is published in this branch. Public assets retain their original licences.
