"""Synthetic owned database and an observer using a separate connection."""
from contextlib import closing
import sqlite3

from harness.authority_adapters.effect import scope_digest
from harness.authority_adapters.local_effect import commit_marker


def provision(path, scope):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE live_authority(tenant, workflow, call_id, scope_sha256,
                status, valid_from, expires, PRIMARY KEY(tenant, workflow, call_id));
            CREATE TABLE effects(tenant, workflow, call_id, scope_sha256, applied_at,
                PRIMARY KEY(tenant, workflow, call_id));
        """)
        db.execute("INSERT INTO live_authority VALUES (?,?,?,?, 'CURRENT', unixepoch()-1, unixepoch()+60)",
                   (scope.host.tenant, scope.host.workflow_id, scope.call_id, scope_digest(scope)))


def observed(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT scope_sha256 FROM effects").fetchall()


def write_note(path, gate, text, revoke):
    if revoke:
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE live_authority SET status='REVOKED'")
    return commit_marker(path, gate, "write_note", "fixture/1", {"text": text})
