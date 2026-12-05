# GSPC regulatory and EvalEval handoff replay

Read back on 4 December 2026. This experiment consumes the existing regulatory-reaction feed and GSPC board, reuses Venturi's EvalEval adapter and prepares human review work. The output is unsigned and carries no execution or legal authority.

- Live GSPC returned 34 measured rows: 14 model comparisons, 11 subject measurements and nine deterministic fact runs. The sample links EvalEval records to 13 exact axis IDs. An axis without a sample entry has no claim about coverage in this evaluation slice.
- The live reaction record observed at 04:21 UTC on 2 December reported 417 frozen references: 270 matches, 80 changed captures, 67 unavailable comparisons. Its separate wider input reported 8,428 provision rows across several upstream disposition classes, including records not checked.
- The consumer retained 143 request records across the two review sources and 89 distinct provision IDs. Ten requests had usable explicit axis mappings and entered the human-review queue. The other 133 stayed on hold for mapping. Fifty-four records carried a frozen-request cross-reference. These counts refer to review records and duplicate views of provisions, rather than new laws or 143 distinct provisions.
- The live reaction and the pinned repository copy observed at 05:17 UTC on 2 December differed at the byte level. The 80 frozen request rows changed only their fetch timestamp. Removing that field from the review fingerprint produced zero new or changed tasks. The exact source bytes still have separate digests. Changing the retained source digest in a control produced a changed task.
- The full Council contribution directory in the pinned Every Eval Ever revision contained 132 files. The Venturi adapter from PR #5174 recomputed the published aggregate relation for all 66 records and matched all 66. This is an arithmetic readback over historical records and their sidecars. It does not rerun models, regrade their answers or cover other EvalEval contributors.

## Reproduce the handoff

Use the public [GSPC board](https://councilof.ai/api/gspc), [live regulatory reaction](https://councilof.ai/mechanism/regulatory-reaction.json) and the evaluation readback records from the pinned dataset directory and adapter listed in the adjacent JSON. The December 2 repository comparison used commit `8f4dc8bdd74bfe47fde8a372d665ba01e095afec`, file `public/mechanism/regulatory-reaction.json`. Treat current public responses as new observations and retain their bytes when repeating.

```sh
python3 integrations/openshift-console-plugin/deploy/change_handoff.py \
  --board board.json --reaction reaction.json --evals evals.json > handoff.json
python3 integrations/openshift-console-plugin/deploy/render_openshift_job.py \
  --board board.json --reaction reaction.json --evals evals.json > job.json
```

The first command emits stable per-request fingerprints, distinct axis deltas, candidates for review and mapping holds. Pass a prior receipt with `--previous` to suppress unchanged requests. A source omission is reported as absence and does not become a revocation. Downstream decisions must still pass the existing charter and authority controls.

The second command renders a namespace-scoped immutable ConfigMap and replay Job with no service-account token and a read-only root filesystem. The Job's Python entrypoint executed successfully outside a cluster against the frozen inputs.

## OpenShift execution on 5 December 2026

Run the rendered manifest with `oc -n <project> create --dry-run=server -f job.json` before using `oc -n <project> create -f job.json` in the intended project. Client-side apply adds a last-applied annotation that exceeded the server limit for this snapshot. Creation accepted the exact manifest without that annotation. The resource names are derived from the inputs and runtime. An existing job for the same names can be inspected with `oc logs job/<name>`.

The sandbox Job started at 01:36:07 UTC and reached Complete at 01:36:12 UTC with one successful pod. The executed Red Hat UBI Python image ID matched the manifest's pinned digest `sha256:6a56afa30bbafbda620f5c72de6b74272fd55efe7a2790432f6f33c1bf214485`. The submitted manifest SHA-256 was `97e0bc468c48dc94207e9bb3c974438e8f90ace9164e00eb29000e8ed90993c5`.

The [retained job stdout](openshift-replay-stdout-2026-12-05.json) matched all seven projected fields against the M4 reference, including GSPC board counts and all three input digests. Its SHA-256 is `c6aa37fa5bc1fed3e4a35027ff3bda52cf1a4fe75dcde66cf7b4257823425cb0`. The run validated replay of the retained inputs. Its 34 measured rows and 8,428 reported provision rows are counts from those inputs. The output is unsigned and authorises review proposals only.

## Larger proposed-source replay

The proposed reaction snapshot from PR #5278 at `87248e70a31b7de95e64261317ce4f97cbd5ac78` was larger than the original aggregate ConfigMap budget. The renderer now places complete files in separate immutable ConfigMaps when required and projects them into the same input directory. It checks the per-ConfigMap budget and an overall replay budget before building the manifest.

The exact updated renderer produced two ConfigMaps. The OpenShift sandbox admitted both and the Job in a server-side dry run, then completed the replay from 01:46:33 to 01:46:36 UTC on 5 December. The manifest SHA-256 was `e464bcbb32a93c332fa5b24089403ec6e7ccf947e789dd1f1d30e10a7f60399b`. All seven summary fields matched the prior sandbox result for those inputs, including the board, evaluation and reaction digests. The [retained stdout](openshift-projected-replay-stdout-2026-12-05.json) hashes to `57b62e5ec222b4bf081bdc259a496588be8494a231224be938fb200d318b0a98`. This is an unsigned replay of proposed source bytes.
