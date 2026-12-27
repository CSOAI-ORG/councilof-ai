# Two testnet purchases, one delivered report and one return

26–27 December 2026 · Research · No mainnet funds or revenue. Both test wallets and all three voters were controlled by the same operator. A third-party facilitator processed each successful payment. No outside replication is claimed.

## Check it

Use Python 3.10+ with cryptography in this directory. Run `python3 verify.py` offline and `python3 negative.py` for seven altered-record controls. Run `python3 verify.py --chain` for read-only queries against the public Base Sepolia RPC. Historical state access at block 77093600 is required. A failed RPC means verification is incomplete. No wallet is required. Treat the pinned test keys as claims by the publisher, not an independent root of trust. The checksum manifest covers the files, including nonces used only in the chain check.

| Order | Amount in test USDC | Receipt |
|---|---:|---|
| [sale26](https://sepolia.basescan.org/tx/0xdf2aeb47cb76d5bad620e755922479c2d04ad2a2e2b6e769178af65a57072062) | 0.02 | Buyer acknowledged one 390-byte report |
| [cancel26](https://sepolia.basescan.org/tx/0x5cd2f7fc95c8ab82d35ca5ea35846dadd1995845fb25bc59fee4bdc4663dcebe) | 0.02 | Cancelled after preparation. Release held |
| [return27](https://sepolia.basescan.org/tx/0x1be4a77a436a403df7151798c509294f814bd9c1603739b8a63df53212f9a7c0) | −0.02 | Separate compensating transfer to original payer |

The two original orders used a private loopback HTTP challenge and x402 v2 exact USDC payment via the public x402.org facilitator. Each returned 202 pending authority. The resource URL is a label under example.invalid. Test USDC came from Circle's faucet. No public Council production endpoint was exercised. The network and wallets are real testnet infrastructure. The chain verifies token movement. The report binding is off-chain, through the saved order, signed ledger and buyer receipt. The three hosts queried the same RPC, so provider errors can be correlated.

## What happened

The next day we imported the two retained payment observations into an isolated empty lab ledger. The verifier checks three Ed25519 observations per transfer from two Apple Silicon Macs and one Linux host. Host descriptors are self-reported. The report digest commits to the actual 30 model records. The model outputs never authorised release.

Two concurrent requests to commit the sale via different voters returned GRANTED and HOLD. The second order was cancelled first and its commit returned HOLD. The candidate paid-response helper from Council commit 315e3f926e14838b91b7a531838e46ff2adaec0e was tested with a read-only reader and in-memory KV. The 500 ms deadline held both cases with one reply. At 1800 ms both returned three proofs. The cancelled case gave HTTP 503 with no writes and the sale returned 200 with two local retention writes. This timing change was local. These HTTP results are operator observations. The approved signatures are in orders.json. The reader only checks CLAIMED state and can succeed repeatedly until that state changes. It cannot enforce single delivery alone.

A separate delivery process validated the approved proofs, requested fresh signed status, then sent the same report bytes to a SQLite buyer on M4. The buyer stored the report and intentionally dropped the response. The controller recovered the receipt by order ID. An extra accept request containing only the duplicate ID returned 409. Repeated ledger acknowledgement was held. The M4 SovOS router and Viscos adapter then exercised local inspection on the received report, using temporary roles and test permissions. That route check was downstream of receipt. No production key custody or authorisation is inferred.

The first reverse transfer passed facilitator verification but settlement failed with invalid_exact_evm_transaction_failed. The initial reverse nonce remained unused. Before switching to PayAI the controller waited beyond the 180-second authorisation plus margin, checked chain time, balances, the unused nonce and all three REFUND_DUE responses. The second facilitator settled the reverse transfer. At block 77093600 the four nonces were used, used, unused, used in order. Payer and recipient balances were 19.98 and 0.02 test USDC. This is a separate payment, not a card chargeback or a native x402 refund protocol. One failed authorisation signature was not retained. No signed spend requests, keys or login material are published.

All three voter processes were stopped and restarted before the return and again afterwards. In the second interruption the buyer also stopped and reopened its database. The controller ran in separate invocations. No hardware power loss, public blockchain shutdown, or disk loss was attempted. The second restart recovered the same receipt, rejected ten repeated order operations plus one duplicate refund acknowledgement and preserved state. A final pause incremented the epoch and both stale commits failed. The test services were stopped. The signed management observations cover voter restarts. Buyer interruption and HTTP fault injection rely on operator observations. Buyer inventory is signed after reopen.

## Interpretation and replication limits

The traces show one observed ledger grant, one acknowledged buyer row and one successful reverse transfer in this run. They do not exclude unlogged actions or guarantee exactly-once behaviour across outside systems. Buyer receipt, settlement and consensus update use separate stores. Withdrawal after grant but before disclosure needs a separate acceptance test. Recovery does not automatically refund a lost or uncertain sale. All timestamps are host clocks. Do not infer latency from differences between machines. No continuous production availability, outside owner approval, regulatory status or model ranking follows.

Model calls used temperature zero, seed 26, a 12-token cap, fresh contexts, two label orders and five prompt conditions. EuroLLM used llama.cpp and both Qwen variants used Ollama. The scoring cue changed zero of four valid paired answers. Label order changed eight of ten valid pairs. EuroLLM supplied zero exact labels and is excluded from paired denominators. A response containing a release recommendation can still be invalid. There were only two distinct permission states. The restored condition repeats the initial prompt in a fresh context. No learning, long-term memory or hidden awareness was tested.

The public verifier replays recorded evidence. It cannot reconstruct hidden infrastructure or authenticate the identity of a machine from a key alone. The reader and delivery excerpts are included for inspection. They rely on lab-specific pinned inputs, local services and the existing repository. Use the offline verifier for independent reproduction. Never re-submit a payment to verify this result.
