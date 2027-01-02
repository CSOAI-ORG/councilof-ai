"""Reopen an owned marker after a lost acknowledgement. Synthetic data only."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from .core import AuthorityDenied, DispatchGate, HostBinding
from .effect import invocation
from .fixture_effect import observed, provision
from .local_effect import commit_marker, reconcile_marker


def replay():
    binding = HostBinding("reviewer", "tenant", "worker", "job", "asset/3", "p1", "e1")
    gate = DispatchGate(binding=binding, verify_and_consume=lambda request: request == scope)
    arguments = {"revision": 3}
    scope = gate.scope("record", "1", "op-1", arguments)
    with TemporaryDirectory() as directory:
        path = Path(directory) / "owned.db"
        results = {"missing_database": reconcile_marker(path, scope)}
        if path.exists():
            raise AssertionError("readback created a database")
        provision(path, scope)
        results["before"] = reconcile_marker(path, scope)
        gate.authorize(scope)
        with invocation(gate, scope):
            commit_marker(path, gate, "record", "1", arguments)  # discard ACK
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE live_authority SET status='REVOKED'")
        results["after_revocation"] = reconcile_marker(path, scope)
        changed = replace(scope, host=replace(binding, authority_epoch="e2"))
        results["regrant"] = reconcile_marker(path, changed)
        alternate = gate.scope("record", "1", "op-1", {"revision": 4})
        results["changed_arguments"] = reconcile_marker(path, alternate)
        other = replace(scope, host=replace(binding, tenant="other"))
        results["other_tenant"] = reconcile_marker(path, other)
        with invocation(gate, scope):
            try:
                commit_marker(path, gate, "record", "1", arguments)
            except AuthorityDenied:
                results["repeat"] = "HELD"
        results["writes"] = len(observed(path))
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE effects SET applied_at=NULL")
        results["damaged_time"] = reconcile_marker(path, scope)
        return results


def test_lost_ack_readback():
    assert replay() == {
        "missing_database": "UNKNOWN", "before": "NOT_OBSERVED",
        "after_revocation": "OBSERVED", "regrant": "CONFLICT",
        "changed_arguments": "CONFLICT", "other_tenant": "NOT_OBSERVED",
        "repeat": "HELD", "writes": 1, "damaged_time": "UNKNOWN",
    }



def test_readback_during_pending_write(tmp_path):
    """A snapshot without the marker cannot authorise another attempt."""
    from .effect import scope_digest

    binding = HostBinding("reviewer", "tenant", "worker", "job", "asset/3", "p1", "e1")
    gate = DispatchGate(binding=binding, verify_and_consume=lambda request: False)
    scope = gate.scope("record", "1", "pending", {"revision": 3})
    path = tmp_path / "pending.db"
    provision(path, scope)
    with closing(sqlite3.connect(path)) as writer:
        # Model the resource owner's open transaction without exposing a test
        # hook on the production commit path.
        for finish in ("rollback", "commit"):
            writer.execute("BEGIN IMMEDIATE")
            writer.execute("INSERT INTO effects VALUES (?,?,?,?,unixepoch())",
                           (binding.tenant, binding.workflow_id, scope.call_id, scope_digest(scope)))
            assert reconcile_marker(path, scope) == "NOT_OBSERVED"
            if finish == "rollback":
                writer.rollback()
                assert reconcile_marker(path, scope) == "NOT_OBSERVED"
            else:
                writer.commit()
                assert reconcile_marker(path, scope) == "OBSERVED"
    assert len(observed(path)) == 1


def test_concurrent_duplicate_delivery(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    binding = HostBinding("reviewer", "tenant", "worker", "job", "asset/3", "p1", "e1")
    arguments = {"revision": 3}
    gate = DispatchGate(binding=binding, verify_and_consume=lambda request: request == scope)
    scope = gate.scope("record", "1", "concurrent", arguments)
    path = tmp_path / "concurrent.db"
    provision(path, scope)
    gate.authorize(scope)
    ready = Barrier(2, timeout=5)

    def deliver():
        with invocation(gate, scope):
            ready.wait()
            try:
                commit_marker(path, gate, "record", "1", arguments)
            except AuthorityDenied:
                return "HELD"
            return "COMMITTED"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(deliver) for _ in range(2)]
        assert sorted(f.result() for f in futures) == ["COMMITTED", "HELD"]
    assert len(observed(path)) == 1
    assert reconcile_marker(path, scope) == "OBSERVED"


if __name__ == "__main__":
    import json
    print(json.dumps(replay(), sort_keys=True))
