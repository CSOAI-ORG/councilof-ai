# Granite claim maintenance and growing roots: replay kit

3 December 2026. Real public source bytes, deliberate replay transitions.

The RedHatAI Granite 4.0 H Tiny FP8 Dynamic model card and configuration are pinned to commit 7902ea6a266dd02e9762e58d6e26a94ec527d477. IBM's parent model config is pinned to commit 791e0d3d28c86e106c9b6e0b4cecdee0375b6124. The source card specifies FP8 weights and activations. The Red Hat configuration describes dynamic 8-bit floating-point input activations for the configured linear targets. We check metadata only: no weight audit, model inference, scientific performance, deployment or safety claim.

The original matches. Supplying the IBM parent as evidence for the Red Hat variant produces HOLD. Supplying the correct pinned artifact again gives a linked corrected replay. No vendor mistake or actual upstream incident is asserted. Both control inputs are real source files. OpenShift refetched the pinned bytes and matched the local outcome and receipt digest. The root replay was also verified in OpenShift. The signatures are under experiment-only keys, not production signing or a timestamp ceremony.

Run in this directory:
  node replay.mjs --live
  node roots.mjs
  python3 verify_roots.py

The first command refetches the three public source files, verifies pinned digests and signed demo records, and rejects a tampered record with a recomputed digest. It requires no account. The second verifies the signed append-only root manifest. The third independently computes the three roots and membership paths in Python, but does not independently verify the Ed25519 signature. The proof is a bounded three-record disclosure; not a compact general consistency proof. The original event never changes. Do not insert this test root into the production trust chain.

Commerce: a quote can bind claim, artifact revision, evidence digest and method to the requested refresh. The local commitment is a proposed input to a payment quote, not a new live x402 endpoint or financial receipt. The simulated paid request cannot alter a HOLD. Free verification remains separate from paid fresh measurement. Nothing was purchased or settled.

Discovery: use the Council AI Catalog for a resource pointer; ARD can search capabilities and an ADS testbed can federate descriptors. A listing would advertise a free verifier and the separately priced refresh. The verifier still checks the actual signature and root, and discovery never provides execution authority. No new external listing was posted.
