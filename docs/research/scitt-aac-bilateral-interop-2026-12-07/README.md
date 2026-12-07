# Bilateral IETF SCITT Capsule Interoperability (`2026-12-07`)

**Scope:** Independent cross-implementation verification between **Council of AI** (`draft-templeman-scitt-measurement-capsule-01`) and **Action State Group** (`draft-mih-scitt-agent-action-capsule-05`, `action-state-group/agent-action-capsule` `v0.19.0`) under `draft-mih-sokolov-scitt-payload-binding-05` (`jcs` + `as-transmitted`).

> **Standards honesty:** Both `draft-templeman-scitt-measurement-capsule-01` and `draft-mih-scitt-agent-action-capsule-05` are individual IETF Internet-Drafts, not Working Group documents or RFCs. Verification proves exact canonical byte identity and signature checks, not real-world truth of producer claims.

---

## Direction A — Clean-Room Node.js Reproduction of All `119` AAC Class-1 Conformance Vectors

`csoai_aac_verifier.mjs` implements a zero-dependency Node.js Class-1 verifier (including a lossless RFC 8259 scanner preserving exact `BigInt` integers outside $\pm(2^{53}-1)$ and JSON floating-point tokens such as `1.0`) from the specification rules alone, importing zero code from `action-state-group/agent-action-capsule`:

- **Corpus:** `action-state-group/agent-action-capsule` `v0.19.0` `vectors/capsule/` (`119` vector directories, including store-level chain/supersedes/duplicates ledgers, RFC 8785 UTF-16 vs code-point key sorting, `-0` canonicalization, backfilled time-laundering shapes, and unsafe-integer/float rejections).
- **Result (`aac_class1_interop_receipt.json`):** **`119 / 119` (`100%`) exact match** on `ok`, `capsule_id_recomputed`, byte-for-byte `canonical_preimages.capsule_id`, `derived` assurance modes, `same_capsule_id_as` pairs, and ordered `(severity, check, code)` findings, plus **`59 / 59` `--break-one-byte` positive-vector tamper rejections**.

```bash
node docs/research/scitt-aac-bilateral-interop-2026-12-07/csoai_aac_verifier.mjs /path/to/agent-action-capsule/vectors/capsule
```

---

## Direction B — `InteropVerifier` Foreign-Object `NativeChecker` for Council Measurement Capsules

`csoai_aac_native_checker.py` registers `application/vnd.csoai.measurement-capsule+json` into `agent_action_capsule.interop_profile.InteropVerifier` (`evidence-interop/2` §5.1 as-transmitted rule):

- **Positive vector (`capsule_id`: `d5b80c3a75646afdde46c59afb3f83d9dc59329e01936873fae95503c78d5a18`, octets SHA-256: `01d1da3c05496e5cec6e7ae9e0d2c7391f00c1d663bc62982558c44a6cb09766`):** `PASS`.
- **One-edit negative control (mutating `failed` count without re-signing):** `FAIL` (`capsule_id mismatch`).

---

## CPB (`scitt-payload-binding`) Provisional Artifact-Type Declaration

For `action-state-group/scitt-payload-binding` (`spec/cpb-provisional-registry.md`):

- **Artifact type:** `csoai-measurement-capsule`
- **Reference:** `draft-templeman-scitt-measurement-capsule-01`
- **Digest context (`identifier`):** `algorithm: "jcs"`, `field_set: "all capsule fields"`, `exclusion_set: "{capsule_id, signature}"`, `pre_image_encoding: "JCS UTF-8 octets"`, `representation: "bare-hex"`.
