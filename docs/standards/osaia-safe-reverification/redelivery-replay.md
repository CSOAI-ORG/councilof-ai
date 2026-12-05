## Reconcile delayed and repeated delivery

Six deterministic local controls extend the earlier lost-acknowledgement fixture. The receiver runs in separate Python processes. The synthetic effect and deduplication record share one SQLite transaction on the same filesystem. The queued case deliberately delays forwarding until after a read reports zero effects. The burst launches eight subprocesses through a thread pool. Actual overlap depends on scheduling. Two crash cases exit the worker before or after commit and redeliver to a new process. The control removes the guard and produces two effects.

Run `python3 docs/standards/osaia-safe-reverification/redelivery_replay.py`. The charter workflow repeats the experiment inside a digest-pinned Red Hat UBI 9 image on a GitHub runner. The reference JSONL SHA-256 is `b610eacdb12a105ae4cf3e0912c4ea2d88937cfc70601277a9cfc04d2bd0fd0a`. Compare each row when there is a mismatch.

A zero count is a point-in-time read. In this trial it coexists with a pending message. A receiver-local atomic guard can suppress a repeated message with the same identity and payload, including after process restart. Payment settlement, external side effects, retention expiry, storage loss, broker guarantees and a production retry policy require separate tests. No new release authority or production behaviour follows from these fixture results.
