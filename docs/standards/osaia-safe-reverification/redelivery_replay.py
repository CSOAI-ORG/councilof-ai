"""Bounded redelivery experiment. The SQLite insert is the entire synthetic effect."""
import collections
import concurrent.futures
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile


def deliver(path, key, payload, mode):
    with sqlite3.connect(path, timeout=15) as db:
        db.execute("BEGIN IMMEDIATE")
        seen = db.execute("SELECT payload FROM seen WHERE key=?", (key,)).fetchone()
        if mode != "unguarded" and seen:
            return "duplicate" if seen[0] == payload else "conflict"
        db.execute("INSERT INTO effects VALUES (?, ?)", (key, payload))
        if mode == "crash-before":
            os._exit(71)
        if mode != "unguarded":
            db.execute("INSERT INTO seen VALUES (?, ?)", (key, payload))
        db.commit()
        if mode == "crash-after":
            os._exit(72)
        return "applied"


def run_worker(path, key, payload, mode):
    proc = subprocess.run([sys.executable, __file__, str(path), key, payload, mode],
                          capture_output=True, text=True, timeout=25)
    if proc.returncode in (71, 72):
        return "crash-" + str(proc.returncode)
    proc.check_returncode()
    return proc.stdout.strip()


def experiment(path):
    with sqlite3.connect(path) as db:
        db.executescript("CREATE TABLE seen(key TEXT PRIMARY KEY,payload TEXT);"
                         "CREATE TABLE effects(key TEXT,payload TEXT);"
                         "CREATE TABLE queued(key TEXT,payload TEXT);")
        db.execute("INSERT INTO queued VALUES ('late','A')")
    def count(key):
        with sqlite3.connect(path) as db:
            return db.execute("SELECT count(*) FROM effects WHERE key=?", (key,)).fetchone()[0]
    def record(case, observed, expected):
        if observed != expected:
            raise AssertionError((case, expected, observed))
        print(json.dumps({"case":case, "observed":observed}, sort_keys=True), flush=True)

    with sqlite3.connect(path) as db:
        message = db.execute("SELECT key,payload FROM queued").fetchone()
    before = count("late")
    record("persisted-message-arrives-after-zero-read",
           [before, run_worker(path, *message, "guarded"), count("late")], [0,"applied",1])
    for mode, code, prior in [("crash-before","crash-71",0), ("crash-after","crash-72",1)]:
        first = run_worker(path, mode, "A", mode)
        at_restart = count(mode)
        retry = run_worker(path, mode, "A", "guarded")
        record(mode, [first,at_restart,retry,count(mode)],
               [code,prior,"duplicate" if prior else "applied",1])
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: run_worker(path,"parallel","A","guarded"), range(8)))
    record("eight-deliveries", [dict(collections.Counter(results)),count("parallel")],
           [{"applied":1,"duplicate":7},1])
    record("same-key-different-body", [run_worker(path,"parallel","B","guarded"),count("parallel")],
           ["conflict",1])
    for _ in range(2):
        run_worker(path, "no-guard", "A", "unguarded")
    record("without-dedup-control", count("no-guard"), 2)


if __name__ == "__main__":
    if len(sys.argv) == 5:
        print(deliver(*sys.argv[1:]))
    else:
        with tempfile.TemporaryDirectory() as work:
            experiment(Path(work) / "ledger.sqlite")
