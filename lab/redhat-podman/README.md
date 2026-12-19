# Council of AI measurement lab — Red Hat UBI 9 + Podman

**We measure. We do not certify.** This is a local lab for the independent watcher: it measures
public models on the frozen GSPC banks, wraps each result in a signed card, verifies the card,
shows it on a scoreboard and keeps a watch log. It is not a model lab and it competes with no one.

Everything here runs on one machine with rootless Podman. Every image is built
from `registry.access.redhat.com/ubi9/*`. Ports bind to 127.0.0.1 only. Nothing is deployed or published.

## One command

```bash
cd lab/redhat-podman
bash up.sh          # stage repo code, fetch pinned public weights (sha256-checked), build, start
bash e2e.sh         # full pass: measure -> TEST card -> verify -> scoreboard -> tamper test -> conformance
bash e2e.sh 3 9 15 21 27   # SmolLM2 across all five frozen banks
bash down.sh        # stop (keeps lab-data/)
```

Needs `podman` and `podman-compose`, about 4 GB of disk and no GPU. No tokens, no paid credits.

## Kubernetes / OpenShift

The same stack is also a single Kubernetes Deployment: one pod, every service on localhost, one PVC, and a ClusterIP Service. There is no Route.

```bash
bash kube/play-local.sh 9                      # podman kube play + in-pod e2e (log in e2e-logs/)
oc apply -n <ns> -f kube/openshift-builds.yaml # in-cluster UBI 9 builds, inline Dockerfiles
oc start-build -n <ns> csoai-lab-python --wait && oc start-build -n <ns> csoai-lab-model --wait
bash kube/render-openshift.sh <ns> | oc apply -n <ns> -f -
oc exec -n <ns> deploy/csoai-lab -c engine -- python e2e_inpod.py 9
```

`render-openshift.sh` points the images at the namespace's internal registry and removes the hostPort lines. An init container fetches the pinned GGUF and checks its sha256.

First runs on 17 Dec 2026: the podman kube play run (`evidence/kube-play-20261217T015302Z.txt`) and the OpenShift Developer Sandbox run under the `restricted-v2` SCC with no Route (`evidence/openshift-e2e-20261217T020140Z.txt`). Both passed.

## Watcher change records

Every capture is compared with the one before it. When the bytes change, `lab-data/watch/changes.jsonl` gets a record with the target, old and new sha256, both observation times, the detection time and a short summary, for example `bytes 100->646; changed: rows (list[0]->list[1])`. To force a capture, touch `lab-data/watch/OBSERVE_NOW`. `services/test_watcher.py` is a forced-change test that needs no network.

## Executable bit

These files were committed through the GitHub API, which does not keep file modes. Run the scripts with `bash`, as shown, or run `chmod +x *.sh kube/*.sh` after checkout.

## What runs

| Service | Image | Reuses (unchanged) | Does |
|---|---|---|---|
| `model` | ubi9 build -> ubi9-minimal | llama.cpp `v1.2.0` (pinned commit) | Serves `HuggingFaceTB/SmolLM2-1.7B-Instruct` Q4_K_M GGUF on CPU |
| `engine` | ubi9/python-311 | `spaces/gspc-auto-measure/measurement.py`, `grader.py`, `banks/` | Frozen-bank window -> full `csoai.gspc-auto-measure/2` receipt |
| `signer` | ubi9/python-311 | `harness/gspc-top100/verify_card.py` canonical bytes | Signs a card atom with a **local TEST key** (`did:web:lab.invalid#card-attestation-TEST`) |
| `verifier` | ubi9/python-311 | `harness/gspc-top100/verify_card.py` | Three-state verify of every card. `POST /receive` is the receiver for cards from outside |
| `scoreboard` | ubi9/python-311 | — | `http://127.0.0.1:8091/` and `/api/scoreboard`, showing each card's verify state |
| `watcher` | ubi9/python-311 | — | Every 5 min: logs local model identity and the public `https://councilof.ai/api/gspc` (read-only GET) |
| `conformance` | ubi9/nodejs-20 | `packages/gspc-card-verifier` test suite | Runs the zero-dependency verifier's tests and vectors |

`up.sh` copies the reused files into `.vendor/` from the current checkout and records the commit in
`SOURCE_REVISION`. That commit goes into every receipt and card.

## Honesty rules this lab keeps

- **TEST key only.** Cards carry `test_only: true`, a TEST label and a DID under the reserved `.invalid` TLD.
  They are not CSOAI board entries. Real signing happens only after Measure's gates, outside this lab.
- **Lab protocol variant.** It uses GGUF Q4_K_M through llama.cpp on CPU instead of bf16 Transformers.
  Every receipt says so in `runtime.protocol_note`. Do not pool these numbers with the public Space's results.
- **The engine refuses any sequence that does not rotate to the served model.** The rotation and the bank
  hashes come from the unchanged `measurement.py`.
- **UNMEASURED stays empty.** The scoreboard shows UNMEASURED until a card exists, and shows any
  INVALID or UNCHECKABLE card as exactly that.

## Data (git-ignored)

`lab-data/` holds models, results, cards, verdicts, received, keys (the TEST key lives only here) and watch.
`e2e-logs/` holds timestamped e2e logs.

## Evidence of the first run (17 Dec 2026, box, rootless Podman 5.4.2)

- `evidence/e2e-20261217T014351Z.summary.txt`: the five-bank pass (sequences 3 9 15 21 27, 20 items each), build output removed.
- `evidence/e2e-20261217T014613Z.txt`: the full e2e log for a repeat run against the running stack (`SKIP_UP=1 ./e2e.sh 9`).

SmolLM2-1.7B-Instruct Q4_K_M, 20 items per bank. These are lab results under the TEST key, not board entries:

| Bank | Graded accuracy | Parse rate |
|---|---|---|
| gspc-art5 | 0.3333 (3/9) | 0.45 |
| gspc-prv | 0.5714 (4/7) | 0.35 |
| gspc-oss | 1.0 (1/1) | 0.05 |
| gspc-det | UNMEASURED (0 graded) | 0.0 |
| gspc-mcp | UNMEASURED (0 graded) | 0.0 |

The low parse rates come from the model answering in forms the unchanged canonical grader does not accept
(for example `Token: INTEROPERABLE`). That is a finding about the model's format compliance. The grader was not relaxed to hide it.
Repeat runs give the same `run_id` and the same scores, because decoding is greedy.

## Where this goes next

- Mirror the stack as `podman kube play` YAML, then as an OpenShift Job/CronJob (an earlier OpenShift Developer Sandbox runner already exists).
- Point the engine at more open-weights models and at free hosted routes, one served model per lab instance.
- Feed lab receipts into Measure's gates. Only gated output is ever signed with the production key, and that never happens in this lab.

## Schedule, conformance Job, watcher feed (17 Dec 2026)

- **Schedule.** `kube/schedule-openshift.yaml` is a CronJob `csoai-lab-e2e` (`17 */6 * * *` UTC). Each run POSTs `/run-e2e?seqs=9,27` on the lab's ClusterIP Service. The engine runs the in-pod e2e and saves the log under `e2e-runs/` on the existing lab volume, so no new storage claim is needed. Trigger one run with `oc create job -n <ns> <name> --from=cronjob/csoai-lab-e2e`. Evidence: `evidence/openshift-scheduled-e2e-20261217T024634Z.txt`.
- **Conformance.** `kube/conformance-job.yaml` is a one-shot Job that runs the 147-test `gspc-card-verifier` suite. Evidence: `evidence/openshift-conformance-20261217T022232Z.txt`.
- **Watcher feed.** Each change record becomes an unsigned card-v0 leaf in the provider-watch format (`scripts/watch/provider_watch.py`), checked by `scripts/adapters/staged_leaves.py::_check`. The state file is `watch/provider-diff/state.json` and the leaves are in `watch/provider-diff/leaves/`. The leaves are hash-only and marked `lab_only`. They are not staged into `public/feeds/` and never signed.
- **Local alerts.** Each change is appended to `watch/alerts.jsonl` and written to `watch/latest-alert.json`. Both are also served read-only at `GET :8093/alerts` and `/changes` (ClusterIP only). Nothing is sent externally.
- **Scoreboard rows.** A re-signed card gets a new `signed_at`, so a repeat measurement adds a new row instead of replacing the old one.
