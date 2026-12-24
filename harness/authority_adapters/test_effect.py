"""Real file-backed transactions with synthetic host-owned authority."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from contextvars import copy_context
from dataclasses import replace
import sqlite3

import pytest

from harness.authority_adapters.core import AuthorityDenied
from harness.authority_adapters.effect import effect_scope, invocation, scope_digest
from harness.authority_adapters.local_effect import commit_marker
from harness.authority_adapters.fixture_effect import provision, observed


@pytest.mark.parametrize("change", [
    "revoked", "stale", "unknown", "expires", "future", "missing", "bad_clock",
    "principal", "policy_revision", "authority_epoch", "resource", "audience",
    "tenant", "workflow_id", "arguments", "version", "tool", "cancelled",
])
def test_change_after_dispatch_before_effect(tmp_path, host, change):
    path = tmp_path / "owned.db"
    scope = host.auth.issued_scope = host.expected()
    provision(path, scope)
    asyncio.run(host.gate.aauthorize(scope))
    with closing(sqlite3.connect(path)) as db, db:
        if change in ("revoked", "stale", "unknown"):
            db.execute("UPDATE live_authority SET status=?", (change.upper(),))
        elif change == "expires":
            db.execute("UPDATE live_authority SET expires=unixepoch()")
        elif change == "future":
            db.execute("UPDATE live_authority SET valid_from=unixepoch()+60")
        elif change == "bad_clock":
            db.execute("UPDATE live_authority SET expires='invalid'")
        elif change == "missing":
            db.execute("DELETE FROM live_authority")
        elif change == "cancelled":
            host.gate._cancelled = lambda: True
        elif change in vars(scope.host):
            updated = replace(scope, host=replace(scope.host, **{change: "changed"}))
            db.execute("UPDATE live_authority SET scope_sha256=?", (scope_digest(updated),))
    with invocation(host.gate, scope), pytest.raises(AuthorityDenied):
        commit_marker(path, host.gate, "other" if change == "tool" else scope.tool_name,
                      "other" if change == "version" else scope.tool_version,
                      {"text": "changed" if change == "arguments" else "reviewed"})
    assert observed(path) == []


def test_one_effect_across_workers_and_restart(tmp_path, host):
    path = tmp_path / "owned.db"
    scope = host.auth.issued_scope = host.expected()
    provision(path, scope)
    asyncio.run(host.gate.aauthorize(scope))

    def attempt(_):
        try:
            with invocation(host.gate, scope):
                return commit_marker(path, host.gate, "write_note", "fixture/1", {"text": "reviewed"})
        except AuthorityDenied:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(16)))
    assert results.count(scope_digest(scope)) == 1
    assert attempt(None) is None
    assert observed(path) == [(scope_digest(scope),)]


def test_closed_context_and_missing_database(tmp_path, host):
    path = tmp_path / "absent.db"
    args = (path, host.gate, "write_note", "fixture/1", {"text": "reviewed"})
    with invocation(host.gate, host.expected()):
        saved = copy_context()
        with pytest.raises(AuthorityDenied, match="store unavailable"):
            commit_marker(*args)
    with pytest.raises(AuthorityDenied, match="active invocation"):
        saved.run(effect_scope, *args[1:])
    assert not path.exists()


@pytest.mark.parametrize("action", [
    "publish_measurement", "release_review", "change_twin", "transfer_asset",
    "settle_invoice", "deploy_revision", "send_message", "issue_credential",
])
@pytest.mark.parametrize("policy_changed", [False, True])
def test_signed_approval_survives_policy_change_but_release_does_not(
        tmp_path, host, action, policy_changed):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    path = tmp_path / "marker.db"
    arguments = {"revision": "asset-42/v1", "quantity": 1}
    scope = host.gate.scope(action, "1", "operation-42", arguments)
    host.auth.issued_scope = scope
    provision(path, scope)
    key = Ed25519PrivateKey.generate()
    approved = bytes.fromhex(scope_digest(scope))
    signature = key.sign(approved)
    key.public_key().verify(signature, approved)
    asyncio.run(host.gate.aauthorize(scope))

    if policy_changed:
        current = replace(scope, host=replace(scope.host, policy_revision="policy/2"))
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE live_authority SET scope_sha256=?", (scope_digest(current),))
    # The signed approval still verifies after the policy update.
    key.public_key().verify(signature, approved)
    with invocation(host.gate, scope):
        if policy_changed:
            with pytest.raises(AuthorityDenied, match="authority absent"):
                commit_marker(path, host.gate, action, "1", arguments)
        else:
            assert commit_marker(path, host.gate, action, "1", arguments) == approved.hex()
    assert observed(path) == ([] if policy_changed else [(approved.hex(),)])


@pytest.mark.parametrize("revoke", [True, False])
def test_openai_effect_after_sdk_resume(host, tmp_path, revoke):
    from agents import Agent, Runner, function_tool
    from agents.exceptions import UserError
    from harness.authority_adapters.effect_adapters import with_effect_authority
    from harness.authority_adapters.fixture_effect import write_note as commit_note
    from harness.authority_adapters.test_openai import ScriptedModel, CONFIG, pause

    path = tmp_path / "sink.db"
    provision(path, host.expected())

    @function_tool(failure_error_function=None)
    async def write_note(text: str) -> str:
        """Commit one local marker."""
        return commit_note(path, host.gate, text, revoke)

    protected = with_effect_authority(write_note, gate=host.gate, version="fixture/1")
    agent = Agent(name="fixture-agent", model=ScriptedModel(), tools=[protected])

    async def run():
        result = await pause(agent, host)
        state = result.to_state()
        state.approve(result.interruptions[0])
        host.auth.issued_scope = host.expected()
        if revoke:
            with pytest.raises(UserError) as failure:
                await Runner.run(agent, state, run_config=CONFIG)
            assert isinstance(failure.value.__cause__, AuthorityDenied)
        else:
            await Runner.run(agent, state, run_config=CONFIG)

    asyncio.run(run())
    assert host.auth.seen == [host.expected()]
    assert observed(path) == ([] if revoke else [(scope_digest(host.expected()),)])


@pytest.mark.parametrize("revoke", [True, False])
def test_strands_effect_after_sdk_resume(host, tmp_path, revoke):
    from strands import Agent, tool
    from harness.authority_adapters.effect_adapters import StrandsEffectMiddleware
    from harness.authority_adapters.fixture_effect import write_note as commit_note
    from harness.authority_adapters.test_strands import ScriptedModel, Review, pause, resume

    path = tmp_path / "sink.db"
    provision(path, host.expected())

    @tool
    def write_note(text: str) -> str:
        """Commit one local marker."""
        return commit_note(path, host.gate, text, revoke)

    agent = Agent(model=ScriptedModel(), tools=[write_note], hooks=[Review()], callback_handler=None)
    boundary = StrandsEffectMiddleware(host.gate, {"write_note": (write_note, "fixture/1")})
    boundary.install(agent)

    async def run():
        paused = await pause(agent, host)
        host.auth.issued_scope = host.expected()
        await resume(agent, paused)

    asyncio.run(run())
    assert boundary.attempts[0]["state"] == "AUTHORIZED_FOR_DISPATCH"
    assert observed(path) == ([] if revoke else [(scope_digest(host.expected()),)])
