"""Reference conditional write for a host-owned SQLite resource.

The host owns the live_authority projection and the database clock. This
example writes a digest marker as the entire effect. Never use that marker
as permission for a subsequent external operation.
"""
import sqlite3
from contextlib import closing

from .core import AuthorityDenied
from .effect import effect_scope, scope_digest


class EffectUnknown(RuntimeError):
    """Reconcile by workflow and call ID before considering a retry."""


def commit_marker(database, gate, name, version, arguments):
    """A separate connection owns this transaction. No DB creation on failure."""
    try:
        with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=rw",
                                     uri=True, timeout=2)) as db:
            db.execute("BEGIN IMMEDIATE")
            scope = effect_scope(gate, name, version, arguments)
            digest = scope_digest(scope)
            write = db.execute("""
                INSERT INTO effects (tenant, workflow, call_id, scope_sha256, applied_at)
                SELECT tenant, workflow, call_id, scope_sha256, unixepoch()
                  FROM live_authority
                 WHERE tenant = ? AND workflow = ? AND call_id = ?
                   AND scope_sha256 = ? AND status = 'CURRENT'
                   AND typeof(valid_from) = 'integer' AND typeof(expires) = 'integer'
                   AND valid_from <= unixepoch() AND unixepoch() < expires
                ON CONFLICT (tenant, workflow, call_id) DO NOTHING
            """, (scope.host.tenant, scope.host.workflow_id, scope.call_id, digest))
            if write.rowcount != 1:
                raise AuthorityDenied("authority absent, changed, expired or already used")
            try:
                db.commit()
            except sqlite3.Error:
                raise EffectUnknown("commit outcome unavailable") from None
            return digest
    except sqlite3.Error:
        raise AuthorityDenied("authority store unavailable") from None


def reconcile_marker(database, scope):
    """Read a historical marker after an uncertain commit. Never issue a grant.

    The trusted caller supplies the original scope and database. A missing
    row describes only this snapshot: another writer may still be in flight.
    """
    expected = scope_digest(scope)
    try:
        with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro",
                                     uri=True, timeout=2)) as db:
            rows = db.execute("""
                SELECT scope_sha256, applied_at FROM effects
                 WHERE tenant = ? AND workflow = ? AND call_id = ?
                 LIMIT 2
            """, (scope.host.tenant, scope.host.workflow_id, scope.call_id)).fetchall()
    except (sqlite3.Error, OSError):
        return "UNKNOWN"
    if not rows:
        return "NOT_OBSERVED"
    if len(rows) != 1:
        return "UNKNOWN"
    digest, applied_at = rows[0]
    if not isinstance(applied_at, int) or applied_at <= 0:
        return "UNKNOWN"
    return "OBSERVED" if digest == expected else "CONFLICT"
