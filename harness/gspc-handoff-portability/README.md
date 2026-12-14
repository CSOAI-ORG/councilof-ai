# Replay OpenShift evidence through Cloudflare

5 December 2026. This lab serves one pinned GSPC handoff report through Cloudflare's local Workers runtime and a simulated R2 binding. The producer was a Red Hat OpenShift Developer Sandbox Job. The job projected already collected evaluation evidence and candidate regulatory data into a read-only handoff. The report covers 34 measured board rows and remains unsigned.

## Evidence

The [original stdout](https://github.com/CSOAI-ORG/councilof-ai/blob/c68f57ae833f24bb45f210225703892b6d337425/docs/research/openshift-projected-replay-stdout-2026-12-05.json) was read back from the completed OpenShift Job and matched to the Git blob. The job completed from 01:46:33 to 01:46:36 UTC. The 502-byte file has SHA-256 `57b62e5ec222b4bf081bdc259a496588be8494a231224be938fb200d318b0a98`.

Wrangler 4.141.0 ran four isolated workerd instances with fresh simulated R2 state. An independent Python HTTP client compared stdout bytes and recomputed the SHA-256. The [captured output](observed.json) records all seven responses.

| Input or request | Observed |
| --- | --- |
| Expected raw artifact | 200 with the exact 502 bytes and their digest |
| Object absent from R2 | 503 |
| Stored artifact altered to claim a signature | 502 |
| Stored object above the lab size limit | 502 |
| Unknown digest or a request for a query variant | 404 for each |
| PUT to the evidence route | 405 |

The lab used loopback HTTP with fresh R2 simulation and no remote binding. The report is historical unsigned review input. The test covers byte identity and refusal behavior. It provides no evidence of managed R2 performance, Cloudflare production availability, EvalHub ingestion, new model measurements, or approval to act. A signature and a verified review decision require separate checks.

## Reproduce

Use Python 3 and Wrangler 4.141.0 or later with a workerd binary that supports compatibility date 2026-10-02. Run from this directory on macOS or Linux. Each case uses a temporary local object store.

```sh
curl -fsSLo /tmp/gspc-openshift-stdout.json \
  https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/c68f57ae833f24bb45f210225703892b6d337425/docs/research/openshift-projected-replay-stdout-2026-12-05.json
python3 qualify.py /tmp/gspc-openshift-stdout.json
```

## The opportunity across platforms

The next product milestone is a correction an outside operator can verify across two stacks. Take one original result, retain its digest and relevant limitations, then issue a separate decision referencing that result. On correction, let a fresh verifier reproduce both the previous decision and its replacement without a Council account. Each provider can remain responsible for the artifacts it already produces.

| Opening | What to deliver | What would count as adoption |
| --- | --- | --- |
| Red Hat EvalHub, then UK Inspect AI | Attach a small digest-bound sidecar to one native EvalHub OCI export and one Inspect log. Preserve native artifacts byte for byte. Test swapped sources, missing exports and stale decisions. | An external maintainer verifies a native result and a correction without running GSPC. |
| IETF SCITT and in-toto | Reuse native subject digests. Test a registered statement with two independent receipt verifiers. Keep registration, observation and human disposition distinct. | An independent implementation agrees on digest, receipt validity and the meaning of the linked decision. |
| NIST ARIA and Singapore AI Verify | Exercise a single, consented human interaction pilot. Keep transcripts in the source environment and disclose only the permitted aggregate, protocol, withdrawal handling and reviewer disposition. | An external reviewer can audit the scope and reproduce the calculation from the inputs they are entitled to access. |
| EU evaluation documentation | Produce a traceable evidence annex for one Article 53 documentation example. A named reviewer signs off on each claimed mapping. | A recipient can trace each submitted result to its source, version and stated limits. |
| Cloudflare and disconnected environments | Serve only released digest-addressed objects at the edge. Test the same proof offline after deliberately removing access to the edge. | One unaffiliated lab resolves the original and corrected artifacts during a simulated origin loss. |

Industry sources: [Red Hat EvalHub evaluation cards](https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/3.5/html/evaluating_ai_systems/evalhub-evaluation-cards_evaluate), [Inspect AI logs](https://inspect.aisi.org.uk/eval-logs.html), [SCITT RFC 9943](https://datatracker.ietf.org/doc/rfc9943/), [in-toto Statement v1](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md), [NIST ARIA](https://doi.org/10.6028/NIST.AI.200-3), [AI Verify Project Moonshot](https://aiverifyfoundation.sg/tools/moonshot/), [EU GPAI Code of Practice](https://digital-strategy.ec.europa.eu/en/policies/contents-code-gpai), and [Cloudflare R2 local development](https://developers.cloudflare.com/r2/local-development/).

## Scale one workflow before adding channels

1. Deduplicate provider events by source identity, source digest, method version and target claim. Recompute affected claims on the existing OpenShift schedule. A second delivery of the same queue event must leave one review proposal.
2. Bind a human decision to the exact subject, evidence and policy revision, with a reviewer role, rationale and disposition. A changed dependency returns the affected decision to review. Validate reviewer authority from the existing charter and release process.
3. Retain original bytes and append corrections. Route an approved public release through the existing signing and publication process. Index one canonical page per meaningful result or correction. Mirrors and feeds should link to that page and cite the same digest.
4. Measure time from source change to review, correction delivery delay, repeatable refusals, and the number of distinct independent teams that verify and rerun. For a first paid pilot, sell a maintained evidence feed and bounded review response. Keep the portable verifier and public examples accessible.

The first rollout should pass one genuine source change, one correction, one disconnected verification and one named external rerun. Track public mirrors as distribution of the same proof. Keep private inputs and signing credentials off the delivery edge.
