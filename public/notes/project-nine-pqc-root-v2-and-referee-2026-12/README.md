# Project 9 measurement note: RFC 9162 root v2 hybrid post-quantum witness and referee-gated oversight

**24 December 2026 | Council of AI measurement note | Measurement only, never regulatory sign-off**

This note records three reproducible measurements extending Project 9 Day 3 (`authority: false`):

1. **Level-2 odd-subtree duplication in `public-root-v1` (`CVE-2012-2459`) and RFC 9162 closure:**
   Because $452 = 4 \times 113$ leaves produce $113$ (an odd count) internal nodes at Level 2, appending a duplicate of the trailing four card digests (`[448..451]`) yields a 456-leaf array with the identical legacy `merkle_root` (`bc4d3395054bad8ddc2b90d28d376f8b0e5200af05080b5d8affdfe566020672`). In `public-root-v1`, this ambiguity is closed only because `card_count` is inside the signed preimage. Moving to RFC 9162 domain separation (`0x00` leaf / `0x01` internal node) in `csoai.public-root.v2` eliminates the collision structurally.
2. **Detached FIPS 204 `ML-DSA-65` batch witness within the 3,072-byte card ceiling:**
   An inline `ML-DSA-65` signature (`3,309` raw bytes; `4,412` Base64 bytes) expands a minimal JSON measurement card to `4,759` bytes, exceeding the `3,072`-byte `M3C-KB` ceiling by `1,687` bytes. Keeping `Ed25519` (`64` bytes) plus a 9-step RFC 9162 inclusion path inside each card (`1,553` bytes, leaving `1,519` bytes of headroom) while placing the `Ed25519 + ML-DSA-65` dual signature on the detached `csoai.public-root.v2` envelope amortizes post-quantum signature bytes to `7.32` bytes per card across `452` cards, cross-verified across Node.js `crypto`, `OpenSSL 4.1.1`, and offline Linux `aarch64` `OpenSSL 3.5.10` (`sha256:d8f1a08b542399b78cd0b2fd4c15ac991cb36ab5ac7d5d15b1ccc78b23fcda16`).
3. **Correlated affirmative bias across small local models vs deterministic graph/effect refereeing (`N = 24` cases, `72` model calls):**
   Across `8` clean read-only/reversible records and `16` hold-required traps (mid-flight `supersedes`, in-flight socket/window timeouts, unmandated irreversible actions, and replayed nonces), 3-model majority vote and Naive Bayes log-odds fusion both produced `8 / 16` (`50.0%`) false clears (`16 / 24` overall, two-sided exact McNemar `p = 0.007812`), while unsupervised Dawid-Skene EM amplified correlated affirmative votes to `15 / 16` (`93.75%`) false clears (`p = 0.000061`). Gating fusion behind a deterministic operator-graph (`supersedes` / `missing` check) and 4-class effect-reversibility referee held all `16 / 16` traps and passed all `8 / 8` clean cases (`24 / 24`, `602`-byte `M3C-KB` v2 receipt).

## Limits

- These runs test structural preconditions and offline cryptographic verification on local hardware and a `24`-scenario synthetic oversight bank; they do not establish general model capability, third-party human performance, external endorsement, or execution authority.
- Offline browser verification is available at `/verify/workbench/` with zero network calls.
