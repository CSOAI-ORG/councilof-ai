# CSOAI lab record, 23 December 2026 (entries 85 to 96)

Every test here had its pass lines signed and timestamped before any model output was requested. Each entry is one signed, hash-chained record. This folder publishes the slice of the chain from entry 85 to entry 96, with the small result files each entry sealed (pre-registration, conditions, verdict, scores).

**Verify it yourself:** `pip install cryptography && python3 verify_chain.py`. It checks every Ed25519 signature, every link in the slice and the sha256 of every published file against the list sealed in its entry.

**What is not here, and why:** entries 46 to 84 are published in the 22 December 2026 slice (councilof.ai/notes/lab-record-2026-12-22/); entries 0 to 45 and the Bitcoin timestamps stay private because they name private material. Entries or files withheld from this slice are listed in WITHHELD.json with the reason; their chain records are still here, so the links verify. The private one-database record (entry 68) has Merkle root 760c2a3f7fca3795c68747840c40cfdbcd8dae5d831fc985407d7c677793af4e.

Measurement, not certification. A pass line missed is reported as missed; a test that could not be judged says so.

## Entries

**85. prereg-ns-p4-nanoda-20261223.** Entry 79 left P4 UNMEASURED: the repository's own Comparator could not run because nanoda_bin was not built (Ubuntu's cargo cannot read nanoda_lib's version-4 lock file). With Rust installed by rustup and nothing else changed, does lake exe comparator ComparatorChallenges/NavierStokes.json exit 0, that is, do the two headline statements match the challenge file and do both the nanoda kernel and Lean's default kernel accept the proof? No claim about the prize.

**86. run-ns-p4-nanoda-20261223.** Entry 79 left P4 UNMEASURED: the repository's own Comparator could not run because nanoda_bin was not built (Ubuntu's cargo cannot read nanoda_lib's version-4 lock file). With Rust installed by rustup and nothing else changed, does lake exe comparator ComparatorChallenges/NavierStokes.json exit 0, that is, do the two headline statements match the challenge file and do both the nanoda kernel and Lean's default kernel accept the proof? No claim about the prize.

**87. run-one-db-fluid-20261223.** Withheld (see WITHHELD.json); the chain record is included.

**88. prereg-one-db-retrieval-v2-20261223.** Withheld (see WITHHELD.json); the chain record is included.

**89. run-one-db-retrieval-v2-20261223.** Withheld (see WITHHELD.json); the chain record is included.

**90. prereg-p9e5-sandwich-20261223.** Does a sandwich brain (local slice model, big online middle only when unsure, receiver-side signed check) keep the big model's accuracy while sending most work offline and refusing forged handovers? And which owned base, Glimmer or Qwen4, scores higher?

**91. prereg-onedb-keyword-first-20261223.** Withheld (see WITHHELD.json); the chain record is included.

**92. run-onedb-keyword-first-20261223.** Withheld (see WITHHELD.json); the chain record is included.

**93. run-p9e5-sandwich-20261223.** Does a sandwich brain (local slice model, big online middle only when unsure, receiver-side signed check) keep the big model's accuracy while sending most work offline and refusing forged handovers? And which owned base, Glimmer or Qwen4, scores higher?

Result in plain words: On the 244 items that cannot be guessed, the local model alone got 207 right and the big online model 225. The sandwich got 230 right while sending only 36 items (15%) online. With the signed check, it answered 238 and was wrong on 8, sending 6 to a person. Every genuine signed answer passed and all 390 forgeries were caught. Qwen4 did not beat Glimmer as the base.

**94. prereg-master-db-20261223.** Withheld (see WITHHELD.json); the chain record is included.

**95. prereg-x402-probe-20261223.** Does every paid resource that councilof.ai lists at /api/x402 answer an unpaid request the way x402 version 2 says it should, and does every listed free preview answer?

**96. run-x402-probe-20261223.** Does every paid resource that councilof.ai lists at /api/x402 answer an unpaid request the way x402 version 2 says it should, and does every listed free preview answer?

Result in plain words: All 18 concrete paid resources listed at councilof.ai/api/x402 answered an unpaid request with a valid x402 version 2 payment challenge, and all 20 concrete free previews answered 200. The 12 template addresses need a caller's own value; called with the placeholder text, 5 still answered with a valid challenge and the rest answered 400 or 404.
