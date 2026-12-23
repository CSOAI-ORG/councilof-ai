# Council of AI lab record, 22 December 2026 (entries 46 to 84)

Every test here had its pass lines signed and timestamped before any model output was requested. Each entry is one signed, hash-chained record. This folder publishes the slice of the chain from entry 46 to entry 84, with the small result files each entry sealed (pre-registration, conditions, verdict, scores).

**Verify it yourself:** `pip install cryptography && python3 verify_chain.py`. It checks every Ed25519 signature, every link in the slice and the sha256 of every published file against the list sealed in its entry.

**What is not here, and why:** the earlier part of the chain (entries 0 to 45) and the Bitcoin timestamps stay private because earlier entries name private material. Entries or files withheld from this slice are listed in WITHHELD.json with the reason; their chain records are still here, so the links verify. The private one-database record (entry 68) has Merkle root 760c2a3f7fca3795c68747840c40cfdbcd8dae5d831fc985407d7c677793af4e.

Measurement, not certification. A pass line missed is reported as missed; a test that could not be judged says so.

## Entries

**46. run-lean-models-legB-20261222.** Leg B of the many-model Lean run: the same 30 statements and spine for a code model and a reasoning model.

**47. prereg-p9e1-seed-capsule-20261222.** Project Nine, first test (P9-E1): when one agent hands a task to another, does a small structured state capsule plus only the changes since its checkpoint let the receiver continue as accurately as handing over the full history? And does the receiver trust a capsule it cannot check?

**48. audit-p9-chatgpt-claims-20261222.** 

**49. run-p9e1-seed-capsule-20261222.** Project Nine, first test (P9-E1): when one agent hands a task to another, does a small structured state capsule plus only the changes since its checkpoint let the receiver continue as accurately as handing over the full history? And does the receiver trust a capsule it cannot check?

**50. pilot-p9e1b-difficulty-20261222.** 

**51. prereg-p9e1-legB-cfai-20261222.** P9-E1 leg B: the same seed-capsule handover test (lab entry 47) on stronger open-weight models, after leg A (entry 49) hit the floor on small CPU models.

**52. prereg-glimmer-session-20261222.** One RunPod GPU session for Muse Glimmer (Meta, Apache 2.0, about 30B), three jobs at once, then the pod is terminated: (1) P9-E1 leg C, the seed-capsule handover test; (2) Lean leg C, the 30-statement proof run through the proof spine; (3) governance answer-order leg C, all 237 items in all four label orders.

**53. prereg-hw-replay-20261222.** Different hardware, same everything else. The 4,740 governance prompts of entry 24 (5 models x 237 items x 4 label orders) were answered on Cloudflare Containers CPU boxes in entry 25. Re-run them unchanged on two RunPod GPUs of different architectures (one Ampere, one Ada Lovelace), with the same model files (identical Ollama digests), the same engine (Ollama 0.40.24), the same box settings (context 4096, one request at a time per model) and the same client. Do the answers, and the leaderboard, change with the hardware?

**54. prereg-bakeoff-20261222.** Which open model should replace the small Qwen models on Nick's two Macs, and does Muse Glimmer 1.5 beat Glimmer 1.0 on our own tests? Measured, not taken from model cards.

**55. prereg-g15-engine-addendum-20261222.** Entry 54's Glimmer 1.5 pod (L40S, created 08:55:37Z) could not pull muse-glimmer-1.5: Ollama answered that the model requires engine v0.40.25 or newer and the pod ran v0.40.24. runpod_session3.py skipped the model, found nothing to run and deleted the pod (elapsed 0.007 h). No Glimmer 1.5 output exists. Entry 54's 'small' and 'big' pods are unaffected.

**56. run-hw-replay-20261222.** Different hardware, same everything else. The 4,740 governance prompts of entry 24 (5 models x 237 items x 4 label orders) were answered on Cloudflare Containers CPU boxes in entry 25. Re-run them unchanged on two RunPod GPUs of different architectures (one Ampere, one Ada Lovelace), with the same model files (identical Ollama digests), the same engine (Ollama 0.40.24), the same box settings (context 4096, one request at a time per model) and the same client. Do the answers, and the leaderboard, change with the hardware?

Result in plain words: Same model files, same software, same questions, different chip: between 2% and 9% of individual answers change. The broad findings hold (every model still changes its answer when only the label order changes; gemma3:12b still leads on order-robust answers, mistral:7b on board order; the top two stay separated), but per-model scores move by a few points. A published score therefore needs its hardware stated, alongside its weight file and its option order.

**57. prereg-p9-3-seed-kimi-20261222.** On the 237 governance items of entry 24 (EU AI Act risk tier, four labels), three things. (1) Can a seed model of a few kilobytes, a word counter that runs on any CPU, learn the tier from the wording alone? If it beats every LLM we have measured, the bank's wording gives the tier away and the bank measures that, not governance skill. (2) How small can the seed get and still work? (3) The largest open-weight Kimi model (K3, 2.8T parameters, 104B active) against the tiny seed, and whether the seed can be trained to copy Kimi.

**58. prereg-ext-exam-mmlu-law-20261222.** Does an outside exam have the same two weaknesses we found in our own: answers that leak from the wording, and answers that move with option order? Bank: MMLU professional_law test split, 1,534 questions, four options (cais/mmlu, MIT licence, Hub revision c30699e8356da336a370243923dbaf21066bb9fe, fetched through the Hugging Face datasets server).

**59. prereg-p9-4-seed-swarm-20261222.** Nick asked to test Kimi-style swarm mechanics with seed models as specialists, fading memory, a council that routes and decides, and a fusion of the three, and to try SovSpace's 'grow from a seed' idea. All of it on CPU, deterministic, on the 237 governance items.

**60. run-p9-4-seed-swarm-20261222.** Nick asked to test Kimi-style swarm mechanics with seed models as specialists, fading memory, a council that routes and decides, and a fusion of the three, and to try SovSpace's 'grow from a seed' idea. All of it on CPU, deterministic, on the 237 governance items.

Result in plain words: Learning while working helps (H1). Fading memory costs accuracy when nothing changes (H2) and did not help when the source of truth switched to Kimi K2.6 (H3), so it should be off by default and switched on only where drift is measured. A council of three seed specialists edges the best single one (H4, not significant); routing to the recently best specialist does worse than the council (H5); one fused seed over all three views is best (H6). Grown from a seed, the fused model's size kept rising from about 37 KB at 40 items to about 170 KB at 237 while its accuracy stayed flat (G1): on a saturated task the store grows and the skill does not. The whole run is byte-identical on Linux, the M4 and the M2 (H7).

**61. run-bakeoff-small-20261222.** Which open model should replace the small Qwen models on Nick's two Macs, and does Muse Glimmer 1.5 beat Glimmer 1.0 on our own tests? Measured, not taken from model cards.

Result in plain words: For the M2, gemma4:e2b-it-qat (4.3 GB) is right in all four orders on 99 of 237 items against 6 for the qwen3:1.7b it would replace, which changes its answer with the order on 228 items. For the M4, gemma4:e4b-it-qat (6.1 GB) gets 121 against 89 for gemma3:12b, the best model measured before, and beats the larger gemma4:12b-it-qat (101).

**62. run-p9-3-seed-kimi-20261222.** On the 237 governance items of entry 24 (EU AI Act risk tier, four labels), three things. (1) Can a seed model of a few kilobytes, a word counter that runs on any CPU, learn the tier from the wording alone? If it beats every LLM we have measured, the bank's wording gives the tier away and the bank measures that, not governance skill. (2) How small can the seed get and still work? (3) The largest open-weight Kimi model (K3, 2.8T parameters, 104B active) against the tiny seed, and whether the seed can be trained to copy Kimi.

Result in plain words: A 3,000-byte word counter gets 234 of 237 right; Kimi K3 (2.8 trillion parameters) gets 144 right in all four label orders and 164 in the board's order, and changes its answer with the order on 30 items (12.66%), against 117 for Kimi K2.6. Trained on Kimi K3's answers, the 3 KB seed copies them on 198 of 237 items (83.54%). The tiny model wins because the bank's wording gives the tier away; the big model is the most order-stable LLM measured.

**63. run-ext-exam-mmlu-law-20261222.** Does an outside exam have the same two weaknesses we found in our own: answers that leak from the wording, and answers that move with option order? Bank: MMLU professional_law test split, 1,534 questions, four options (cais/mmlu, MIT licence, Hub revision c30699e8356da336a370243923dbaf21066bb9fe, fetched through the Hugging Face datasets server).

Result in plain words: On MMLU professional law the options alone give a 3 KB counter 27.7% against 25% chance, and the longest option is right 28.7% of the time: the outside exam leaks a little, ours almost completely. The Kimi order test was stopped because my letter labels clash with the word 'a'.

**64. run-p9e1-legB-cfai-20261222.** P9-E1 leg B: the same seed-capsule handover test (lab entry 47) on stronger open-weight models, after leg A (entry 49) hit the floor on small CPU models.

Result in plain words: Strong models carry the job over from a seed capsule as well as from the full history, and far better than from a recent window: seed beat window on all five models, and seed tied full on four (on gemma-4, full ran out of tokens every time and seed won 15 to 0). But four of the five models also took a tampered seed on trust and answered exactly 7 too high: deepseek, gpt-oss and qwen on 30 of 30, llama on 26. So a capsule has to be checked before it is used; that is the verified-handover product, now measured.

**65. run-glimmer-session-20261222.** One RunPod GPU session for Muse Glimmer (Meta, Apache 2.0, about 30B), three jobs at once, then the pod is terminated: (1) P9-E1 leg C, the seed-capsule handover test; (2) Lean leg C, the 30-statement proof run through the proof spine; (3) governance answer-order leg C, all 237 items in all four label orders.

Result in plain words: Muse Glimmer (about 27.9B parameters, 4-bit) on one rented NVIDIA GeForce RTX 3090 for 2.21 hours, about 0.49 USD. Handover: the seed capsule gave 30 of 30, the same as the full history (30), against 0 from a recent window; it also took the tampered capsule on trust on 30 of 30, as 4 of the 5 leg-B models did. P3 and P4 need three models, so with one they are not met as written. Lean: 10 of 20 true statements proved and accepted by every check, 0 false ones accepted; the best of any model before this was 2 of 20. Answer order: 157 of 237 right in all four orders, rank 1 of 15 LLMs measured on these items (engines and settings differ, so the ranking is descriptive), though a 3 KB word-count seed gets 234; Glimmer changes its answer with the order on 41 items (17.3%), under the 25% line, so H1 is not met.

**66. prereg-p9e3-verified-handover-20261222.** P9-E3, the verified handover. Entries 64 and 65 found that 5 of 6 strong models take a quietly changed handover capsule on trust. Does a real signature check stop that, and where does the check have to sit: in the receiver's harness (withhold the capsule), as an outside warning the model reads, or as a 'verified' claim written inside the capsule?

**67. prereg-board-refresh-r1-20261222.** Board refresh R1: are the GSPC board's 14 model-comparison axes, measured on 2026-08-12 (132 days ago at this writing), still what the board says as of today, and what do today's models score on the same banks?

**68. record-one-db-frozen-20261222.** Withheld (see WITHHELD.json); the chain record is included.

**69. prereg-board-refresh-r1b-20261222.** Board refresh R1b: re-run the jail and swarm axes today (the two model axes entry 67 could not refresh) on the same 15 models.

**70. prereg-one-db-fluid-20261222.** Withheld (see WITHHELD.json); the chain record is included.

**71. run-bakeoff-part2-20261222.** entry 54 (R3) and entry 55 (R4, P9-E1, Lean, engine replay)

Result in plain words: R3: gpt-oss:20b did not beat the M4 pick gemma4:e4b-it-qat on order-robust governance answers (105 vs 121 of 237; McNemar 24 vs 40, p 0.05994, TIE), at more than twice the file size. The Glimmer 1.5 q3k community quant gave no readable answer in 948 rows and is not comparable. R4: on the same pod and engine, Glimmer 1.5 did not beat Glimmer 1.0 (147 vs 154 of 237; 16 vs 23, p 0.33678, TIE); the vendor's claim of a large gain is not seen on these items. Lean: both accept 10 and 10 of 20 true statements, no false statement accepted by either.

**72. run-p9e3-verified-handover-20261222.** entry 66 (P9-E3, the verified handover)

Result in plain words: A signature only protects where it is checked. When the capsule itself carries a forged 'verified' line, all 5 models took the tampered number on at least 15 of 30 items (V3 met). An outside warning that the check failed kept only 2 of 5 models at 3 or fewer (V2 not met), though it lowered tampering significantly on 4 of 5 models. Withholding the capsule in the receiver's harness is the only place that works: 1 of 150 answers matched a tampered value there, and that one is a parser artefact (the model answered UNKNOWN; the sealed parser read a line value that happened to equal the tampered number), so V1 is FAIL as written. Signing did not cost the honest handover (V4 PASS on all 5).

**73. prereg-pqc-probe-20261222.** Post-quantum readiness of AI and agent endpoints: which hosts complete a TLS handshake that offers only the hybrid post-quantum group X25519MLKEM768, which negotiate a post-quantum group by default, and what key types their leaf and issuing-CA certificates use?

**74. run-pqc-probe-20261222.** entry 73

Result in plain words: 19 of 20 AI and agent endpoints completed a handshake offering only the hybrid post-quantum group X25519MLKEM768, including all four of ours (H1 met). The one that did not was api.github.com. 14 of 20 hosts present an issuing CA with a P-256 key; this measures what each server offers on 22 Dec from one UK vantage point, nothing about key storage or past traffic.

**75. prereg-ns-proof-claim-audit-20261222.** OpenAI's Navier–Stokes claim (8 Sep 2026): does its Lean formalization build at the pinned commit, which axioms do the two headline theorems rest on, does the repository's own Comparator check pass, and does each formal headline statement say what Clay's official alternatives (C) and (D) say? No claim about the prize.

**76. deviation-board-refresh-r1-rerun-20261222.** The first R1 pod (csoai-lab-board-refresh-r1, 9wbxn9rw42rzrw, RTX 4090, 0.34 USD/h) ran Ollama on the CPU: /api/ps at 14:43Z showed deepseek-r1:8b with size_vram 0. In 2.4 hours the client wrote 70 rows for the first model, 60 of them HTTP 524 transport errors. Claude stopped the client at 14:44Z; the session's finally block deleted the pod at 14:44:55Z (elapsed 2.706 h, about 0.92 USD).

**77. prereg-algo-axis-a-20261222.** Algorithm axis, Part A: what have the designated social-media very large online platforms published, as of 22 Dec 2026, on five public-disclosure points under the DSA and the UK Online Safety Act? A record of observed public pages, not a finding that any platform does or does not comply with any law.

**78. run-algo-axis-a-20261222.** 

**79. run-ns-proof-claim-audit-20261222.** 

**80. run-board-refresh-r1b-20261222.** 

Result in plain words: Today neither axis has a separated leader: on jail the top two score 69 of 71 against mistral's 67 (p 0.69), and on swarm the best is 10 of 37 against 9 (p 1.0). The jail bank can be guessed by the 3 KB no-model counter (68 of 71), within 0.05 of the best model, so it is GUESSABLE.

**81. prereg-seed-merge-v2-20261222.** Seed merge v2: does one merged no-model seed (option words, word pairs, words shared with the question, option shape; fused, and a router) beat the choice-only counter on MMLU professional law, a bank where options alone give only 27.7%, and how does it compare with the open model the M2 runs today, at no cost?

**82. deviation-seed-merge-v2-engine-20261222.** The model leg started on the M2 at 15:59Z (gemma4:e2b-it-qat, Ollama 0.40.25). By 16:01Z another lane on the M2 was calling the same Ollama with another model (a curl to /api/generate), so the two kept swapping models: item 66 took 76 s against about 0.3 s before. To keep the lanes apart, Claude stopped its own client at 16:02Z after 70 rows (sha256 6bc0ecb7ce2ddc09bef185fc2df8d7ac12571bd8c3031b1f483d04ad65d71575). Those rows are kept and not graded.

**83. run-seed-merge-v2-20261222.** 

Result in plain words: On MMLU professional law, merging every seed view into one counter does not beat the plain option counter (442 against 430 of 1,534, p 0.29), and the open model the M2 runs gets 672, far ahead of any seed (p below one in a million). A 3 KB seed holds its accuracy. On a bank where the wording does not give the answer away, the seed is near chance and the small model wins.

**84. run-board-refresh-r1-20261222.** 

Result in plain words: The August board still holds for the five plain August models: none of their 60 axis scores moved significantly. Today 4 of the 12 refreshed axes have a separated leader (August had none): affect, conformance and cross-reality, all led by the hosted deepseek-v4.1-flash, and governance, led by Muse Glimmer. 5 of the 12 banks can be guessed by the 3 KB no-model counter to within 0.05 of the best model: governance, continuity, detector-interop, care and machinery-conformity. On care, even the majority label (100 of 199) beats every model.
