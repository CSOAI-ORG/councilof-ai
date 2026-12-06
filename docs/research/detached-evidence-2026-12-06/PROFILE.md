# MCD1 detached Measurement Capsule transport — research profile 0.1

Date: 2026-12-06. Existing capsule identity, signing and membership rules remain unchanged.
MCD1 is an experimental transport envelope, not a new capsule schema, signature, registration receipt, appraisal or execution authority. It applies to the pinned signed v0.2/v0.3 historical index in this study. The receiver obtains the expected checkpoint digest and issuer key through its own trusted configuration, not from an untrusted sender. A future generic implementation must independently enforce anti-rollback, revocation, freshness, issuer and policy scope. This candidate does not implement that authority.

## Wire format (big endian)

| Offset | Length | Meaning |
|---:|---:|---|
| 0 | 4 | ASCII MCD1 magic/version |
| 4 | 32 | SHA-256 of exact signed index artifact bytes |
| 36 | 2 | Ordinal of batch in signed index roster |
| 38 | 4 | Leaf position |
| 42 | 4 | Tree size (must match signed batch count) |
| 46 | 32 | Original capsule_id, not the SHA-256 of the whole body |
| 78 | 32 | SHA-256 of exact detached canonical JSON body bytes |
| 110 | 4 | Body byte length |
| 114 | 2 | Number of sibling hashes |
| 116 | 32*n | Sibling hashes in leaf-to-root order |

No implicit fallback or trailing bytes. Receiver derives sides from position and size, using the existing promoted-odd RFC 6962/9162-shaped tree; max 32 siblings and 1 MiB body in this research profile. Original body must be canonical byte-for-byte, duplicate keys and invalid Unicode refused, original ID recomputed with capsule_id excluded. The independent Python reference uses strict JSON and exact original lexical member spans, not a general JCS numeric canonicalizer. Node checks the historical JCS bytes. The body hash in the envelope is an untrusted retrieval hint; a body matching that hash alone MUST NOT pass. Both the original capsule ID and signed membership must verify. Reject if requested identity or checkpoint differs.

The transport resolver takes only a fixed lowercase hex digest and bounded expected length, not an arbitrary URL. Before retrieval, apply recipient rights and source policy. Network adapters must enforce byte caps before buffering, timeout, deny redirects and arbitrary URLs, and prevent SSRF. The local loopback exercise uses a fixed read-only object store, not a production network adapter. For protected data, use authenticated/encrypted custody and scope-specific retrieval, not public content-addressed identifiers. A hash is not encryption and may leak linkability or low-entropy guesses. No trace collection expansion or new private publication is authorised.

## State separation
- HISTORICAL_MEMBERSHIP_VERIFIED with NOT_RETRIEVED is only membership, not body verification.
- UNAVAILABLE is missing/unreachable body, never a passing or failing underlying AI control.
- ORIGINAL_BODY_VERIFIED identifies the historical bytes under the pinned checkpoint. Current applicability NOT_ASSESSED, production_authority false.
- REJECTED is invalid envelope/body/proof, not an allegation about a subject.
- No mutation of any historical body or signed record. A successor index is a distinct checkpoint. Keep the previous proof as history; rederive transport against the verified successor rather than accepting the old checkpoint as current.

## Integration
Reuse Harness X distribution/Plugin X packaging, GSPC admission, Venturi bounded execution, SAFE candidate review outcome, existing charter profile, claim maintenance and Council/REF/HITL. The bridge identifies existing archived cases without mutating the live queue. No new root writer. OCI image layout and in-toto reference predicate are local/unsigned candidates; they do not establish OCI registry or SCITT conformance. No COSE receipt from an external TS obtained. MCD1 does not replace a SCITT statement identity or its registration locator.
