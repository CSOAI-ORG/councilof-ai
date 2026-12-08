# MCD1 — detached evidence, frozen-to-fluid and ecosystem interoperability

Research continuation of Council #5266/#5293. 6 December 2026. No production release.
## Executed corpus
Exact Council revision a1e41afcf39abed35cc53ecfee18994fb4fcd709 (#5325); signed Dec 5 index SHA 40724b682af9b8f052e60ba60c6630e7cb052b24c4acebaef5a6fbf3ba8a4d6d. All 12 original signed records and compressed streams retrieved. Existing pinned Ed25519 key; 10,629 original canonical body IDs and exact membership verified. JavaScript checks all bodies, 10,629 changed-body rejects, 10,629 wrong counts, 10,628 wrong positions (singleton excluded), 13 additional controls including missing body, unknown version, wrong checkpoint, recomputed transport hash after changed claim, duplicate JSON key and BOM. 10,629 exact CAS reads, 772 actual local HTTP reads of oversized records. Read-only loopback server stopped after test. Separate Python implementation verified all 10,629 using lexical original IDs and signed position/size checks; 4 negative controls pass. Same owner M2, not third-party operator or general independent JCS canonicalizer.

## Measured trade-offs
Original bodies 26,402,311 B; detached envelopes 5,626,500 B, median/max 564 B (116 min). All envelopes <=3,000 B; only 8,346 body+envelope combinations <=3,000. 772 original bodies >3,000. Tool Drift 496: 4,078,147 B original vs 199,872 B envelopes (95.1% less initial transfer with cached checkpoint); max body 54,216, max envelope 404. Shared index/signature 51,374 B additional cold overhead. Full gzip batch streams 3,085,233 B: **smaller than all envelopes**, so prefer original compressed batch for complete download, MCD1 for selective lookup/cache/review. Detached transport does not erase the original data or imply confidentiality.

## Actual frozen-to-fluid and integration
Both Dec 4/5 signed checkpoints verified (seq40->41), 12 identical signed batch record pins, all 10,629 old envelopes rejected against new checkpoint before any object retrieval. Original object identities remain unchanged; current envelopes verified against the same 10,629 cached bytes. Zero fresh adapters. Existing charter profile and Harness X convergence contract pinned. Existing #18 receipt pair replay verifies predecessor, ledger and work packet hashes; three proposed followups bind actual historical case IDs (Tool Drift, index, summary); 3 controls reject changed slot, forged authority and altered case list. No live queue write, no retroactive dependency claim. SAFE Council candidate schema validates three records, four forbidden outcome mutations reject. Actual delivery success is distinct from underlying AI safety outcome; missing evidence with no established obligation remains unresolved. Third record is a synthetic obligation fixture.

Local OCI layout: 12 batch manifests referring to one index manifest, 64 digest-addressed blobs; every 10,629 original body rehydrated from existing gzip layers and checked against its proof and CAS bytes; wrong size, unknown digest and wrong subject rejected. Unsigned in-toto reference predicate candidate generated. No registry push, actual ORAS API test, DSSE signing or external TS registration.

Scoped local archive (10,470,624 bytes) SHA 24a908cd1ec989feb7376cf50d08379edff415267b7a32d524400876df44f655; restored in new M2 directory, independent output byte-identical SHA 1b01e7554631e8315b99b49cb22e42c6b3505954f499a3908f800a1994cf1dce. Initial extraction was incompatible with older Python tarfile filter argument, corrected with bounded explicit safe extraction. No offsite copy yet.

## Reproduce
Copy these files into an empty scratch directory. Requires Node 22+, Python with cryptography/jsonschema, curl, ~250 MiB disk; read only fixed public pinned revisions. Run:
    python3 acquire.py
    mkdir hardening
    cp detached.mjs run.mjs index.json index.signed.json hardening/
    ln -s ../inputs hardening/inputs
    (cd hardening && node run.mjs)
    python3 -B independent.py hardening
    python3 prepare_followups.py
    node fluid.mjs
    python3 -B safe_bridge.py
    python3 -B oci_bridge.py
    node harness_bridge.mjs
Never run in the official production store. Result JSONs supplied below. No raw body or CAS archive re-publication. Read PROFILE.md first.

## Release and interoperability
SCITT RFC 9943 §6.2 hash-of-payload; current MTC -09 and LDP draft; Gruszka statement identification -06; RATS RFC 9334/TMIF; OCI Referrers, in-toto reference/SVR, OpenSSF OMS and EvalHub; SAFE existing schema and charter. Distinguish source identity, retrieval, historical inclusion, issuer authority, registration, appraisal, decision and observed effect. Do not claim any standards adoption. M4/Oracle offline, M2 no oc/wrangler, active Cloudflare staging still separate. No deployment or route activation. External receiver, registered COSE receipt, cross-issuer effect reference, legal scope, fresh measurements and actual qualified human decision still required. See MOAT.md for actionable collaboration sequence.

## Bidirectional index traversal — 8 December read-only research extension
A separate bounded digest-adjacency utility, `bidirectional-index.mjs`, materializes both `digest -> predecessor` and `predecessor -> successor(s)` mappings over exact index artifact **bytes**. This enables lookup in both directions without reversing SHA-256, deriving a private key, changing signed capsule identity or rewriting the original MCD1 profile. A fork is **FORK_HOLD**, not a 33-member Council quorum or an automatic preferred child; missing earlier history is explicitly truncated, not called genesis. All lookups are *hints* until the existing `detached.mjs` signer, checkpoint and receiver checks independently validate the asserted path and issuer authority.

`node --test bidirectional-index.test.mjs`: 8/8 local checks on 8 December using synthetic bounded chain fixtures (reverse/forward, changed predecessor bytes, fork, duplicate, skipped sequence, invalid/oversized input and bad parent). Separately, the existing Council cross-venue research [#5295](https://github.com/CSOAI-ORG/councilof-ai/pull/5295) independently reverified the actual 3→4 December publisher signature and predecessor hashes (9/9 offline checks); `fluid.mjs` in this PR already verifies the 4→5 December signed transition and rebinds all original 10,629 cached capsules. This extension does **not** claim an independent human or validator quorum, a newly signed receipt, a new encryption primitive, source freshness, key recovery, OpenShift execution, live signing or production deployment.
