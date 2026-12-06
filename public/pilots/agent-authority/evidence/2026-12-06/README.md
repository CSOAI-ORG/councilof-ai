# Buyer change rehearsal — 6 December 2026

This is an offline, synthetic rehearsal of one practical problem: **a review of particular evidence must not silently approve a different input, a different artifact or a withdrawn reviewer.** It also tests whether two receiving paths retain a correction and expose missing records.

The retained run met all 20 predeclared case expectations. Two real local OTLP/HTTP receivers received 20 and 18 canonical events respectively. The two intentional missing records remain identified as C19 and C20. Both receivers received the original C04 and its C18 correction, including the typed predecessor identifier on the wire. Five adverse authority controls returned HOLD; the matching, in-scope test decision returned VERIFIED_REVIEW_INPUT. These are software observations, not 20 approved enquiries.

Both receivers and every synthetic variation are operated by Council. **No outside customer, human acknowledgement, energy deployment, production action or commercial acceptance was observed.** All emitted canonical events remain unsigned and carry PARTIAL or UNCHECKABLE; none carries a numeric measurement score.

## Reproduce offline after dependency setup

Use Python 3.11 or later and Node.js 22 or later. Install the two exact pure-Python wheels pinned by URL and SHA-256 in `requirements.txt`; dependency setup requires network access or an existing local wheel cache. Upstream dependencies remain available from their publishers with their original notices. The rehearsal itself is offline: no token, payment, cloud account, model call or source refresh is required.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes --no-deps -r requirements.txt
python replay.py --output rerun
```

Choose a new output directory. The program verifies the manifest before executing, recomputes the source-change handoffs, runs the unchanged authority preflight, opens two ephemeral loopback receivers, sends actual OTLP/HTTP JSON requests and decodes the received representations using upstream protobuf classes. It writes canonical events, OTLP payloads, HTTP receipts, authority test artifacts, a result and a SHA-256 receipt.

`outputs/result.json` is the retained observation. `outputs/receipt.json` gives every retained output's byte count and SHA-256. A fresh run has new times and a newly generated ephemeral test key, so its bytes and event identifiers differ. Compare the 20 expected outcomes, receiver counts, loss cases and authority reasons; do not expect an identical result-file digest. The private test key is held only in process memory and is never saved.

## Exact inputs and dates

`manifest.json` pins every executable and input by SHA-256. Its source URLs and the retained `inputs/source-reads.json` make retrieval time separate from source measurement time.

| Input | Actual scope and source date |
| --- | --- |
| Public board snapshot | Retrieved 6 December at 01:45 UTC. Its 34 axes retain their source dates and states; a new fetch does not refresh those measurements. |
| Regulatory reaction snapshot | Observed 2 December at 05:17 UTC; 80 frozen and 63 global review routes. These are review proposals, not verified current-law conclusions. |
| EEE replay metadata | 66 pinned paired-record references from the existing 4 December replay. This rehearsal mutates retained metadata to test dependencies. |
| One EEE aggregate and sidecar | Pinned to datastore revision `f4905603e42baa47442cadb306ac803a801c77aa`, measured 12 August. The 36-row sidecar recomputes 28 correct / 36 total, with two unparsed answers retained as zero. The separate graded-only figure is 28 / 34. |

The EEE replay counts already-published binary labels. It does not rerun a model, independently regrade responses or establish comparative model safety. The source record and rows retain their original attribution and CC BY 4.0 notice.

The selected review target is `32024R1689:10`, route `frozen:b24609f40a7a1ac8d658b02dff5464ded8235896b73ccbe640a1cb62efc72921`, mapped by the retained research input to the `safety` axis. Its source capture and edition are retained verbatim. This mapping is not a legal applicability decision, and the replay makes no worldwide completeness assertion.

## Existing components and the correction transport change

- Source-change projection: [PR 5261](https://github.com/CSOAI-ORG/councilof-ai/pull/5261), pinned at `98c613cad6dcfb04901553c423d21e32203a0980`. It produces read-only review proposals and preserves prior global rows when the source is unavailable.
- Exact artifact review preflight: [PR 5306](https://github.com/CSOAI-ORG/councilof-ai/pull/5306), pinned at `1f9cdcb34f82d154840a258dc9b3e4ad8aa7d445`. Its canonical signature/key checks operate against an explicit test policy and exact review/artifact bytes.
- Canonical `csoai.evidence-event/0.1` builder: master `6fe89abccd1d2be91677486ca112d50b159eb676`. The OTel renderer in this change adds the optional typed `csoai.supersedes.event_id` field for correction records. The copy in the replay is byte-identical to this change’s canonical renderer; its exact hash is pinned in the manifest.
- Receiver: the existing Council loopback receiver using `opentelemetry-proto` 1.42.1 and `protobuf` 6.33.6 with the portable Python implementation.

PRs 5261 and 5306 were open and unmerged when pinned. Publishing this fixture neither merges those candidates nor activates a release-authority service. The wrapper adds source-hash checking and test orchestration, without changing either approval predicate. The included authority-effect v0.2 reference is a pinned dependency; the six public controls exercise the exact-artifact preflight. They do not establish current production authority or a real human identity.

## Predeclared cases and observed boundaries

`cases.json` fixes the 20 expectations independently of the observed result. C01–C03 preserve the review target under unchanged input, a fetch-time-only change and reordered requests. C04–C08 change source bytes, normalised bytes, edition, locator or remove a digest; each changes the target requiring review. The helper does not decide whether the resulting evidence is legally sufficient. C09–C10 hold unresolved or empty mappings. C11–C14 reopen the target when evaluation or axis evidence changes. C15 preserves 63 prior global routes while reporting unavailable coverage rather than zero. C16–C17 reject mismatched and duplicate identities. C18 corrects C04. C19–C20 deliberately omit the second receiver record.

The six authority fixtures use the same exact baseline and changed handoffs. Expected reasons are:

| Control | Observed state / reason |
| --- | --- |
| Matching test decision and policy | VERIFIED_REVIEW_INPUT |
| Changed evidence | HOLD / APPROVAL_TARGET_CHANGED |
| Withdrawn test reviewer | HOLD / REVIEWER_NOT_ENROLLED |
| Different case/artifact bytes | HOLD / APPROVAL_TARGET_CHANGED |
| Missing decision | HOLD / BOUND_APPROVAL_REQUIRED |
| Expired decision | HOLD / APPROVAL_TIME_INVALID |

An additional tamper control changes a canonical event's observation while retaining its old event ID; the validator rejects it. The receiver records actual request-byte hashes, protobuf hashes and HTTP status. A separate protobuf readback checks event IDs, state, subject, declared/observed hashes, limits, unsigned status and absence of an invented numeric score against the retained source events.

The canonical C18 record names C04 using the schema-shaped `supersedes: {event_id: …}` object. The renderer carries that exact identifier as an optional typed `csoai.supersedes.event_id` string. Both actual HTTP payloads passed protobuf readback with the correct link on C18 and no invented predecessor on the other records. Historical research-cycle events with a qualified bare-string predecessor keep their previous wire shape and are not promoted to the new field. Both receipts contain the original and correction IDs. The two receivers remain Council-operated: HTTP 200 and a correct link do not prove external interpretation, durable retention or human acknowledgement.

## A buyer experiment this can support

Agree one permitted action, policy revision and workflow with a prospective buyer. The buyer supplies twenty cases and privately holds their expected decisions, including two incomplete-evidence cases. Run in the buyer's environment, introduce one agreed correction, preserve both versions and require acknowledgement from both recipients under the agreed pilot terms. Measure false accepts, unnecessary holds, unknowns, reviewer time, integration effort and time to correction acknowledgement. Then ask the budget holder whether to accept and purchase a second interval. These outcomes have not yet been measured here.

This design relates to [Ofgem's Question 10 and sections 4.14–4.15](https://www.ofgem.gov.uk/sites/default/files/2026-11/ai-assurance-consultation.pdf), which ask about emerging agentic systems and discuss reassessment and human intervention. No energy-sector deployment or Ofgem approval is asserted.

[EU Regulation 2026/2487](https://eur-lex.europa.eu/eli/reg_impl/2026/2487/oj/eng) Articles 2, 3, 5 and 6 provide a separate sandbox planning context: eligibility, relevant EU representation and fee requirements, an agreed plan with the competent authority, and an authority-issued exit report whose legal status differs from a declaration of conformity. This archive is not a sandbox application, admission, authority report or funding decision.

Outside evidence is limited to the actual acts recorded in [EEE discussion 241](https://huggingface.co/datasets/evaleval/EEE_datastore/discussions/241), [EEE discussion 234](https://huggingface.co/datasets/evaleval/EEE_datastore/discussions/234), and the [2 December x402 reviewer comment](https://github.com/x402-foundation/x402/pull/4563#issuecomment-7334838422). Those people did not perform or endorse this 20-case rehearsal.

## Licenses

New replay and adapter code is MIT-licensed. The canonical evidence-event implementation and renderer retain Apache-2.0 notices. `authority/policy/ops_dependencies/NOTICE.md` records the existing source components. The dependency references point to original publisher wheels with their upstream licenses and metadata; no third-party package is redistributed in this archive. The EEE record and sidecar retain their CC BY 4.0 attribution. Source pins and full hashes are in the manifest; historical source bytes have not been altered.
