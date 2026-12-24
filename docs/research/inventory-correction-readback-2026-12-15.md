# Inventory correction and exact report readback — synthetic operator exercise

15 December 2026. Council ran the same twelve assertions on a Mac and an isolated Red Hat OpenShift CPU job. This is a black-box exercise, not a live Google collector, x402 settlement, independently verified partner handoff or conformance result. No money moved and no production system was changed.

## Operator fixture

- Start with a fictional CycloneDX-style inventory `I1`, an observed component model at version `M1` and report `R1` linked to decision `D1`.
- Record an observed change to `M2` in inventory `I2`. Keep `R1` unchanged and issue `R2` with a supersedes link to `R1`. As-of status is evaluated against the new evidence, rather than rewriting history.
- Bind an offered artifact version and terms to the fixture request. Mark settlement as simulated. Distinguish who can approve the request from who can report receipt.
- Close the test case only when the receiver acknowledges the exact current artifact. Confirm independently that changing one input at a time produces the expected observation.

| Scenario | Expected response |
|---|---|
| Current inventory, approved offer, current authority, simulated settlement, exact artifact and receipt | Verified demo delivery |
| No inventory | Unknown |
| Old inventory or same version with a different component identity (two assertions) | Hold: source binding |
| Changed amount or offer for the old report (two assertions) | Hold: terms |
| Authority withdrawn before release | Hold: authority |
| Settlement not observed | Hold: payment unconfirmed |
| Simulated settlement but wrong report | Hold: artifact binding |
| No receiver acknowledgement or acknowledgement of the old report (two assertions) | Await current readback |
| Original report retained and new report explicitly supersedes it | Original remains historical |

All twelve assertions matched. The public fixture is descriptive; an outside operator has not yet attested to a live effect or adopted the profile. The next operator test is to re-run an identical synthetic case and keep request, authority at release, artifact digest and receiver readback as separate observations. Please state fixture revision and which checks you can verify; do not supply live payment credentials, private inventories, customer data or signing material.

Related projects: [Google k8s-AIBOM](https://github.com/GoogleCloudPlatform/k8s-aibom), [Red Hat Research AIBOM](https://github.com/RedHatResearch/aibom-security/issues/78), [x402 measurement-profile discussion](https://github.com/x402-foundation/x402/pull/4563).
