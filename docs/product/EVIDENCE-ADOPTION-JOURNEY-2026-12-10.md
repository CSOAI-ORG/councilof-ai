# Evidence-first adoption and integration journey
Date: 2026-12-10. Status: proposed public-facing operating guide, not an executed customer pilot, a deployed integration, a new offer, or a change to licensing.

## One proposition
Council of AI helps people inspect measured AI behaviour and independently check the integrity of the published evidence, with its method, scope, dates and limitations intact. Verification is free. We do not certify, sell rank or infer human authority from a signature. Proof of bytes is not proof of a claim.

## Use the existing four doors
| Buyer job | Existing door | Completion evidence |
|---|---|---|
| Check a supported signed measurement | https://councilof.ai/gspc-verify/ | Verifier result, trust source and scope; separate integrity from substantive validity |
| Discuss a named measurement | https://councilof.ai/dashboard?tab=measured | Written scope, commission receipt, actual measured result if produced; do not promise a new run |
| Assemble evidence for a review or monitor a named source | https://councilof.ai/contact?arm=ledger | Agreed period, delivery artifact, buyer acceptance; recurring cadence requires capacity |
| Reuse a specific dataset | https://councilof.ai/contact?arm=data | Version, rights, permitted use and accepted delivery |

Public evidence, corrections and verification stay open. Academy and Watchdog remain education/reporting functions, not additional commercial scores. No purchase, partner membership or affiliation influences public scores. Keep self-measurement clearly labelled.

## Thin bridges, not replacement systems
Each item below is a proposed acceptance route. Existing source does not establish production deployment or outside acceptance. Use the established schemas and qualification process; no new canonical format.

| Input | Existing Council destination | Minimum acceptance test |
|---|---|---|
| [OpenTelemetry GenAI](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/) | [existing opt-in file exporter](../../packages/otel/genai_spans.py) and card trace fields | Off by default; exact bytes/hash; omit model prompts, outputs and PII unless explicitly permitted; reject mismatched evidence; repeat on another runtime |
| [OPA](https://www.openpolicyagent.org/docs/) decision log | existing HITL authority-effect record | Decision and policy revision bound to authorised scope; decision log alone does not establish actual execution or independent observation |
| [Inspect AI](https://inspect.aisi.org.uk/) / [Langfuse](https://langfuse.com/) | GSPC instrument and evidence intake | Pin input, method and version; preserve unsuccessful and missing outcomes; reproducibility check; do not claim conformance from a proposed adapter |
| [Sigstore](https://www.sigstore.dev/) / [SCITT](https://datatracker.ietf.org/wg/scitt/about/) / [RATS](https://datatracker.ietf.org/wg/rats/about/) | Existing verification, witness and root interfaces | Explicit trust material, signature and inclusion tested separately; no inferred standards certification |
| [Twenty](https://github.com/twentyhq/twenty) | Existing Council OS relationship workflow (historical reference in council-os/ALIGNMENT_2026-08-15.md) | Confirm workspace/schema/permission model before import; synthetic workflow first; no real customer data or outbound communication by default |
| [OpenShift](https://www.redhat.com/en/technologies/cloud-computing/openshift) | Existing reproducible research/deployment lane | Same frozen cases, runtime/dependency pins, result comparison and independent rerun; no cluster deployment claim until read back |
| MCP/A2A and x402 | Current agent discovery and payment doors | Inspect public contract; separately record receipt, delivery, recipient verification and non-self settlement. No self-test revenue or invented buyer. |

## Reuse, rights and stewardship
Use original project licences and pinned component versions. CC0 is a candidate for rights-cleared synthetic fixtures/spec text only; CC BY 4.0 is a candidate for original papers where appropriate. Do not alter existing licences or disclose proprietary work, private inputs, patent-sensitive material or contributor-owned content without review. See https://wiki.creativecommons.org/CC0. No licensing decision is made here.

## Buyer journey
Discovery -> check a free sample -> identify a named problem -> written scope -> authorised test/measurement -> evidence handoff -> independent readback -> buyer acceptance -> reconciled payment (if applicable) -> next review trigger. Keep private details in the existing operations register; no personal data in this public repo.

Use [the existing acceptance template](../commercial/AGENT-AUTHORITY-PILOT-DELIVERY-ACCEPTANCE.md), [report-commerce workflow](REPORT-COMMERCE-2026-11-11.md), and [90-day strategy](../strategy/2026-11-24-operating-heartbeat-market-plan.md). A directory listing, download, lead, quote, self-test or signature is not a customer. Public case studies require approved exact claims and explicit permission.

## Communications rule
One audience, one problem, one evidence example, one next action. Separate observed result, interpretation and limitations. Publish corrections and negative findings. Founder-led educational content may explain the same proof without disclosing private identities, data, keys, or unapproved institutional affiliations.

## Acceptance ladder
Proposed -> implemented -> internally tested -> deployed/read back -> independently reproduced -> recipient accepted. Maintain each separately. No stage upgrades on the basis of this document.
