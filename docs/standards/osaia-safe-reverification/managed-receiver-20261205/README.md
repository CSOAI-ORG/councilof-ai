# Receiver preservation and managed redelivery, 5 December 2026

## What a reader receives

Council froze the public board and the 34 individual axis responses returned by https://councilof.ai/api/gspc. The snapshot consists of separate HTTP reads. All 34 upstream individual responses contained the requested axis. The Folio reader returned the identical ID and status on all 34 requests against the frozen full board. The Aura reader marked every individual request read_verified and propagated the upstream endpoint, but returned no axis object on any request. The Council endpoint used an axes array. The Aura projection reads a singular axis property.

In the structured row fields, both readers preserved zero of 22 nonempty dataset_url values and zero of 18 nonempty limit values. Both retained the board source URL in 34/34 outputs. This comparison does not evaluate all rendered UI text, deployment traffic or what a downstream operator promises its users.

Run sh replay.sh with Node 22+, curl and unzip. It retrieves the pinned public reader sources and exercises them with the frozen responses, then compares the aggregate and per-axis outputs byte for byte. Only Folio's unrelated finance settings module is stubbed. Each row records the hash of the individual HTTP body. The board-result file includes the full board hash.

## What happened at the broker

One new, temporary Cloudflare Queue delivered a synthetic message to an HTTP pull consumer on a Council-operated Mac. A separate Python worker inserted one SQLite effect and its deduplication marker in one transaction, committed and exited before acknowledgement. The second lease carried the same message ID and body. A new worker classified it as duplicate, left one effect, and the consumer acknowledged the message. One subsequent pull returned empty. The temporary consumer and queue were deleted.

The first setup attempt returned HTTP 405 on pull while HTTP pull mode was becoming available; the queue was deleted. The successful run retried this setup response within a bounded loop. See initial-attempt.jsonl and managed.jsonl. Times are elapsed seconds. Attempt numbers are the broker's zero-based values. One successful run does not establish a delivery latency distribution, indefinite duplicate protection, external payment settlement or OpenShift operation.

To repeat on an authorised test account, copy managed.py and the adjacent parent directory's redelivery_replay.py (renamed replay.py) into an empty directory. Supply CLOUDFLARE_ACCOUNT_ID and a Queues write token in CLOUDFLARE_API_TOKEN, then run python3 managed.py. This creates and removes a uniquely named queue. Keep the emitted JSONL for comparison. Never include credentials, message lease IDs or account IDs in a returned receipt.

## Independent return

A receiver operator can run either test in its own environment and fill operator-return.json with dated observations and a reproducible evidence link. An operator can record disagreement. A change can be rechecked with the same input and both outputs retained. This record is Council-operated. The blank return template carries no external acceptance.
