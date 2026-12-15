"""Bind an effect-owning handler to the SDK invocation that reached it.

The context is a transport for the immutable request, never a grant. Only the
resource owner can compare it with current authority and commit in one operation.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from hashlib import sha256

import rfc8785

from .core import AuthorityDenied, DispatchGate, DispatchScope


@dataclass
class _Invocation:
    gate: DispatchGate
    scope: DispatchScope
    active: bool = True


_current: ContextVar[_Invocation | None] = ContextVar("effect_invocation", default=None)


@contextmanager
def invocation(gate, scope):
    frame = _Invocation(gate, scope)
    token = _current.set(frame)
    try:
        yield
    finally:
        # Copied task contexts retain this same frame after their parent exits.
        frame.active = False
        _current.reset(token)


def effect_scope(gate, name, version, arguments):
    """For trusted sinks only. Rebind actual input before a conditional write."""
    frame = _current.get()
    if frame is None or not frame.active or gate is not frame.gate:
        raise AuthorityDenied("no active invocation for this host")
    gate._check_cancelled()
    actual = gate.scope(name, version, frame.scope.call_id, arguments)
    if actual != frame.scope:
        raise AuthorityDenied("effect differs from dispatched scope")
    return actual


def scope_digest(scope: DispatchScope) -> str:
    """Commit every binding, plus the digest of the actual canonical input."""
    if sha256(scope.canonical_arguments).hexdigest() != scope.inputs_sha256:
        raise AuthorityDenied("inconsistent effect input")
    return sha256(rfc8785.dumps({
        "host": vars(scope.host), "tool_name": scope.tool_name,
        "tool_version": scope.tool_version, "call_id": scope.call_id,
        "inputs_sha256": scope.inputs_sha256,
    })).hexdigest()
