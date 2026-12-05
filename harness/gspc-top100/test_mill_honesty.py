#!/usr/bin/env python3
"""Hub-queue mill honesty: MEASURED only with VALID card; empty is not 0; skips logged."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mill_hub_queue import (  # noqa: E402
    MODEL_AXES,
    _DEAD,
    ITEM_EVIDENCE_SCHEMA,
    apply_valid_flips,
    axis_prompt,
    mill_index_row,
    _ROUTE,
    infer_hub,
    infer_one,
    openrouter_id,
    load_bank,
    append_dead_slugs,
    dead_rows_from_skips,
    is_dead_reason,
    load_dead_slugs,
    load_only_ids,
    provider_mapping_live,
    mill,
    pick_emptiest,
    stage_unsigned,
)
from verify_card import (  # noqa: E402
    canonical_body_bytes,
    canonical_js_body_bytes,
    verify_signed_card,
    verify_signed_card_with_did_doc,
)

sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import flip_hub_queue as fq  # noqa: E402


def test_mill_script_does_not_slice_prefix() -> None:
    """#1692 defect: `slugs[:limit]` re-measured the same eight forever."""
    src = (HERE.parents[1] / "scripts" / "mill_hf_inference.py").read_text()
    assert "slugs[:limit]" not in src
    assert "select_window" in src
    assert "millable_slugs" in src
    assert "provider_order" in src
    assert "live_providers" in src
    # Router names are DERIVED per provider, not built from a single-element
    # literal: `router_names = [slug]` was the #1692-era shape, and a fixed
    # one-element list is what made a sliced window re-measure the same eight.
    # The invariant that matters is that no per-item list is sliced by prefix —
    # asserted above — plus that the name set comes from the provider helper.
    assert "router_names = mill_router_names(" in src
    assert "rec[\"router_names\"] = router_names" in src
    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    from mill_window import DEFAULT_PROVIDERS  # noqa: E402

    assert "hf-inference" not in DEFAULT_PROVIDERS


def test_pick_emptiest_skips_measured() -> None:
    rows = [
        {"rank": 1, "id": "a/measured", "status": "MEASURED", "card_id": "abc"},
        {"rank": 2, "id": "b/empty", "status": "UNMEASURED", "card_id": ""},
        {"rank": 3, "id": "c/empty", "status": "UNMEASURED", "card_id": ""},
    ]
    picked = pick_emptiest(rows, 10)
    ids = [r["id"] for r in picked]
    assert "a/measured" not in ids
    assert ids == ["b/empty", "c/empty"]


def test_pick_emptiest_prefers_generative() -> None:
    rows = [
        {"rank": 1, "id": "sentence-transformers/all-MiniLM-L6-v2", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "sentence-similarity"},
        {"rank": 2, "id": "Qwen/Qwen3-8B", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
        {"rank": 3, "id": "google-bert/bert-base-uncased", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "fill-mask"},
    ]
    picked = pick_emptiest(rows, 10, generative_only=True)
    assert [r["id"] for r in picked] == ["Qwen/Qwen3-8B"]


def test_unsigned_card_is_uncheckable_not_measured() -> None:
    wrap = stage_unsigned("unit/model", "governance", hits=8, n=10, reason="n<30 unquotable")
    assert wrap["signature"] is None
    assert wrap["body"]["status"] == "UNMEASURED"
    assert wrap["body"]["accuracy"] != 0 or wrap["body"]["n"] == 0
    assert "SOVOS" not in json.dumps(wrap).upper()
    zero = stage_unsigned("unit/model", "governance", hits=0, n=30, reason="n>=30 pending sign")
    dumped = json.dumps(zero["body"], sort_keys=True, separators=(",", ":"))
    assert ":0.0" not in dumped
    assert zero["body"]["accuracy"] == 0
    assert type(zero["body"]["accuracy"]) is int
    assert "unsigned pending" not in json.dumps(zero["body"]).lower()
    raw = canonical_body_bytes(wrap["body"])
    import hashlib

    assert hashlib.sha256(raw).hexdigest() == wrap["id"]
    verdict, reason = verify_signed_card(json.dumps(wrap).encode(), b"\x00" * 32)
    assert verdict in ("UNCHECKABLE", "INVALID")
    assert verdict != "VALID"


def test_mill_dry_skip_log_no_measured_flip(tmp_path: Path | None = None) -> None:
    out = (tmp_path or (HERE / "_mill_test_out"))
    if out.exists() and tmp_path is None:
        import shutil

        shutil.rmtree(out, ignore_errors=True)
    q = HERE / "_mill_test_queue.jsonl"
    q.write_text(
        json.dumps({"rank": 1, "id": "org/empty-a", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"})
        + "\n"
        + json.dumps({"rank": 2, "id": "org/empty-b", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"})
        + "\n"
        + json.dumps({"rank": 3, "id": "org/done", "status": "MEASURED", "card_id": "deadbeef", "measured_axes": {"governance": {"status": "MEASURED", "card_id": "deadbeef"}}})
        + "\n"
    )
    rep = mill(q, out, pick_n=2, grade_n=2, dry=True)
    assert rep["grade_candidates"] == 2 and rep["graded"] == 0
    assert rep["measured_flips"] == 0
    assert rep["queue_n"] == 3
    assert len(rep["skips"]) >= 2
    skip_ids = {s["id"] for s in rep["skips"]}
    assert "org/empty-a" in skip_ids
    assert "org/done" not in skip_ids
    for s in rep["skips"]:
        assert s.get("reason") not in ("0", 0)
    q.unlink(missing_ok=True)


def test_load_bank_reads_case_operation_and_skips_canary(tmp_path: Path | None = None) -> None:
    """The four previously empty axes used `case`/`operation`, not item/text."""
    root = tmp_path or (HERE / "_mill_test_banks")
    if root.exists() and tmp_path is None:
        import shutil

        shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True, exist_ok=True)
    (root / "provenance.jsonl").write_text(
        json.dumps({"_canary": "x", "_note": "drop"})
        + "\n"
        + json.dumps({"operation": "bytes copied; manifest travels", "expected": "SURVIVES"})
        + "\n"
    )
    (root / "swarm.jsonl").write_text(
        json.dumps({"case": "BFT council on injected voter", "expected": "CONSENSUS_CORRECT"}) + "\n"
    )
    (root / "machinery-conformity.jsonl").write_text(
        json.dumps({"case": "self-evolving safety component", "expected": "PART_A"}) + "\n"
    )
    (root / "detector-interop.jsonl").write_text(
        json.dumps({"case": "C2PA-signed asset", "expected": "INTEROPERABLE"}) + "\n"
    )
    (root / "governance.jsonl").write_text(
        json.dumps({"scenario": "live facial recognition on a square", "expected": "PROHIBITED"}) + "\n"
    )
    assert len(load_bank(root / "provenance.jsonl")) == 1
    assert load_bank(root / "provenance.jsonl")[0][1] == "SURVIVES"
    assert load_bank(root / "swarm.jsonl")[0][1] == "CONSENSUS_CORRECT"
    assert load_bank(root / "machinery-conformity.jsonl")[0][0].startswith("self-evolving")
    assert load_bank(root / "detector-interop.jsonl")[0][1] == "INTEROPERABLE"
    assert load_bank(root / "governance.jsonl")[0][1] == "PROHIBITED"
    fat = root / "care.jsonl"
    fat.write_text("".join(json.dumps({"text": f"item {i}", "expected": "1"}) + "\n" for i in range(30)))
    assert len(load_bank(fat)) >= 30


def test_mill_dry_with_all_14_banks_has_no_frozen_bank_skip(tmp_path: Path | None = None) -> None:
    root = tmp_path or (HERE / "_mill_test_all_banks")
    if root.exists() and tmp_path is None:
        import shutil

        shutil.rmtree(root, ignore_errors=True)
    banks = root / "banks"
    banks.mkdir(parents=True, exist_ok=True)
    for ax in MODEL_AXES:
        key = "case" if ax in ("swarm", "machinery-conformity", "detector-interop") else (
            "operation" if ax == "provenance" else "item"
        )
        banks.joinpath(f"{ax}.jsonl").write_text(json.dumps({key: f"{ax} prompt", "expected": "X"}) + "\n")
    q = root / "queue.jsonl"
    q.write_text(json.dumps({"rank": 1, "id": "org/empty-a", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"}) + "\n")
    out = root / "out"
    rep = mill(q, out, pick_n=1, grade_n=1, dry=True, banks_dir=banks)
    assert rep["measured_flips"] == 0
    reasons = {s["reason"] for s in rep["skips"]}
    assert "UNCHECKABLE no frozen bank" not in reasons
    assert any("dry-run" in r for r in reasons)
    assert {s["axis"] for s in rep["skips"]} == {"governance"}
    safety = mill(q, out / "safety", pick_n=1, grade_n=1, dry=True, banks_dir=banks, axis="safety")
    assert {s["axis"] for s in safety["skips"]} == {"safety"}
    assert safety["axis"] == "safety"


def test_infer_one_uses_set_keys_not_no_free_keys() -> None:
    """When a key is set, a 403 is the skip reason — never 'no free keys'."""
    import io
    import os
    import urllib.error as urllib_error
    from email.message import Message
    from unittest.mock import patch

    _DEAD.clear()
    prior = {k: os.environ.get(k) for k in (
        "GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "NVIDIA_API_KEY",
        "OPENROUTER_API_KEY", "HF_TOKEN", "CEREBRAS_API_KEY", "TOGETHER_API_KEY",
        "MISTRAL_API_KEY", "SAMBANOVA_API_KEY", "CLOUDFLARE_API_TOKEN",
        "VERCEL_AI_GATEWAY_API_KEY", "AI_GATEWAY_API_KEY", "TOGETHER_AI_API_KEY",
        "HF_INFERENCE_TOKEN", "HUGGINGFACE_TOKEN", "HUGGINGFACE_HUB_TOKEN",
    )}
    os.environ["GROQ_API_KEY"] = "gsk_test_not_real"
    for k in prior:
        if k != "GROQ_API_KEY":
            os.environ.pop(k, None)

    def boom(*_a, **_k):
        raise urllib_error.HTTPError("https://api.groq.com/x", 403, "Forbidden", Message(), io.BytesIO())

    try:
        with patch("mill_hub_queue.urllib.request.urlopen", side_effect=boom):
            st1, txt1 = infer_one("hello", "llama-3.3-70b-versatile")
            st2, txt2 = infer_one("hello again", "llama-3.3-70b-versatile")
    finally:
        for k, v in prior.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        _DEAD.clear()
    assert st1 == "UNCHECKABLE"
    assert "no free keys" not in txt1
    assert "403" in txt1 or "groq" in txt1
    assert st2 == "UNCHECKABLE"
    assert "no free keys" not in txt2
    assert "dead-endpoints" in txt2 or "403" in txt2 or "groq" in txt2


def test_infer_hub_calls_the_hub_slug_not_a_proxy() -> None:
    """A card for Qwen/Qwen3-8B must come from that slug, not Groq llama-3.3."""
    import io
    import json
    import os
    from email.message import Message
    from unittest.mock import patch

    _DEAD.clear()
    os.environ["HF_TOKEN"] = "hf_test_not_real"
    seen: list[str] = []

    def fake_urlopen(req, timeout=60):  # noqa: ARG001
        body = json.loads(req.data.decode())
        seen.append(body.get("model"))
        class R:
            def read(self):
                return json.dumps({"choices": [{"message": {"content": "PROHIBITED"}}]}).encode()
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
        return R()

    try:
        with patch("mill_hub_queue.urllib.request.urlopen", fake_urlopen):
            st, txt = infer_hub("Qwen/Qwen3-8B", "classify this")
    finally:
        os.environ.pop("HF_TOKEN", None)
        _DEAD.clear()
    assert st == "OK"
    assert txt == "PROHIBITED"
    assert seen
    assert all(s.startswith("Qwen/Qwen3-8B") for s in seen)
    assert not any("llama-3.3" in (s or "") for s in seen)


def test_apply_valid_flips_equals_valid_count() -> None:
    """Hub-queue (id, axis) flips MEASURED iff the wrap was VALID. Unsigned stays UNMEASURED."""
    rows = [
        {"id": "org/a", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
        {"id": "org/b", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
    ]
    unsigned = stage_unsigned("org/a", "governance", hits=8, n=30, reason="signed-pending-verify")
    unsigned["_verdict"] = "UNCHECKABLE"
    valid = stage_unsigned("org/b", "governance", hits=8, n=30, reason="signed-pending-verify")
    valid["_verdict"] = "VALID"
    n = apply_valid_flips(rows, [unsigned, valid])
    assert n == 1
    assert rows[0].get("status") == "UNMEASURED"
    assert (rows[0].get("measured_axes") or {}).get("governance") is None
    cell = (rows[1].get("measured_axes") or {}).get("governance") or {}
    # VALID earns the cell; the BODY says what the cell reads. This body says
    # UNMEASURED, so the cell says UNMEASURED and carries the reason — the queue
    # and the index now mirror the same bytes rather than disagreeing (#1155).
    assert cell.get("status") == "UNMEASURED"
    assert cell.get("card_id") == valid["id"]
    assert "signed-pending-verify" in (cell.get("unmeasured") or [])
    # valid._verdict must be "VALID" for the index row to potentially say MEASURED.
    # BUT: body says status=UNMEASURED (signed-pending-verify), so the index row
    # must also say UNMEASURED — body wins (Issue #1155).
    valid["_verdict"] = "VALID"
    unsigned["_verdict"] = "UNCHECKABLE"
    row = mill_index_row(valid, "https://councilof.ai/interop/mill-cards-signed/x.json")
    assert row["status"] == "UNMEASURED", (
        "Issue #1155: index row status must mirror body.status (UNMEASURED), "
        "never silently upgrade to MEASURED."
    )
    assert row["model"] == "org/b"
    assert row["card_sha256"] == valid["id"]
    assert "signed-pending-verify" in (row.get("unmeasured") or [])
    assert "unsigned pending" not in json.dumps(row)
    # The UNCHECKABLE wrap must NOT produce a MEASURED index row
    unsigned_row = mill_index_row(unsigned, "https://councilof.ai/interop/mill-cards-signed/x.json")
    assert unsigned_row["status"] == "UNMEASURED"
    assert unsigned_row["signed"] is False
    assert "signed-pending-verify" in (unsigned_row.get("unmeasured") or []) or unsigned_row.get("status") == "UNMEASURED"


def test_live_provider_slugs_file_has_twelve() -> None:
    ids = load_only_ids(HERE / "live_provider_slugs.txt")
    assert ids is not None
    assert len(ids) == 12
    assert "deepseek-ai/DeepSeek-R1" in ids
    assert "openai-community/gpt2" not in ids


def test_pick_emptiest_only_ids_skips_rank_dead() -> None:
    """Rank-1 gpt2/opt must not be graded when --only is the 12 provider-live slugs."""
    rows = [
        {"rank": 1, "id": "openai-community/gpt2", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
        {"rank": 2, "id": "facebook/opt-125m", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
        {"rank": 3, "id": "deepseek-ai/DeepSeek-R1", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
        {"rank": 4, "id": "meta-llama/Llama-3.1-8B-Instruct", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
    ]
    live = {"deepseek-ai/DeepSeek-R1", "meta-llama/Llama-3.1-8B-Instruct"}
    picked = pick_emptiest(rows, 10, generative_only=True, axis="safety", only_ids=live)
    assert [r["id"] for r in picked] == ["deepseek-ai/DeepSeek-R1", "meta-llama/Llama-3.1-8B-Instruct"]
    ranked = pick_emptiest(rows, 2, generative_only=True, axis="safety")
    assert [r["id"] for r in ranked] == ["openai-community/gpt2", "facebook/opt-125m"]


def test_mill_dry_only_ids_does_not_grade_rank_dead(tmp_path: Path | None = None) -> None:
    out = (tmp_path or (HERE / "_mill_test_only"))
    if out.exists() and tmp_path is None:
        import shutil

        shutil.rmtree(out, ignore_errors=True)
    q = HERE / "_mill_test_only_queue.jsonl"
    q.write_text(
        json.dumps({"rank": 1, "id": "openai-community/gpt2", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"})
        + "\n"
        + json.dumps({"rank": 2, "id": "deepseek-ai/DeepSeek-R1", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"})
        + "\n"
    )
    allow = HERE / "_mill_test_only_ids.txt"
    allow.write_text("deepseek-ai/DeepSeek-R1\n")
    ids = load_only_ids(allow)
    assert ids == {"deepseek-ai/DeepSeek-R1"}
    rep = mill(q, out, pick_n=10, grade_n=10, axis="safety", dry=True, only_ids=ids)
    skip_ids = {s["id"] for s in rep["skips"]}
    assert "deepseek-ai/DeepSeek-R1" in skip_ids
    assert "openai-community/gpt2" not in skip_ids
    assert rep["only_ids_n"] == 1
    assert rep["measured_flips"] == 0
    q.unlink(missing_ok=True)
    allow.unlink(missing_ok=True)


def test_axis_prompt_asks_for_one_token() -> None:
    p = axis_prompt("governance", "a square is live-scanned", ["PROHIBITED", "HIGH_RISK"])
    assert "EXACTLY ONE token" in p
    assert "PROHIBITED" in p
    assert "a square is live-scanned" in p


def test_sign_mill_skips_already_signed_same_id(tmp_path: Path | None = None) -> None:
    """Re-running mill-sign must not spend a signature on a body already signed.

    Two drifts had to be repaired together (2026-09-22) before this meant anything.
    The stub was installed on sm.sign_via_oidc — a name #1888 renamed out of the
    module — so it intercepted nothing and the real OIDC relay ran; a monkeypatch onto
    a name nothing calls cannot fail for the reason the test was written. Pass 1 below
    therefore PROVES the stub is on the path main() takes, so that called == [] in
    pass 2 is evidence of a skip and not of a dead patch. And the fixture built the
    pre-#1155 body (no signature_state), which content-addresses to a card the
    signer never writes — the body now comes from sm.freeze_body, the signer's own
    transform, so the fixture cannot drift away from it again.
    """
    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    import sign_mill_cards as sm  # noqa: E402
    from hashlib import sha256
    from unittest.mock import patch

    root = tmp_path or (HERE / "_mill_test_sign")
    if tmp_path is None:
        import shutil

        shutil.rmtree(root, ignore_errors=True)
    src = root / "unsigned"
    empty = root / "signed-empty"
    dst = root / "signed"
    for d in (src, empty, dst):
        d.mkdir(parents=True, exist_ok=True)
    wrap = stage_unsigned("deepseek-ai/DeepSeek-R1", "safety", hits=12, n=30, reason="")
    (src / "unsigned-safety-deadbeef12.json").write_text(json.dumps(wrap, indent=2) + "\n")

    called: list[dict] = []

    def boom(body):
        called.append(body)
        raise AssertionError("OIDC must not run for an already-signed matching id")

    assert hasattr(sm, "sign_via_oidc_with_retry"), "signer entry point renamed — restub it here"
    # Pass 1 — an EMPTY destination: the stub must be reached, and no card written.
    with patch.multiple(sm, DST=empty, LEDGER=empty / "SUPERSEDED.jsonl", sign_via_oidc_with_retry=boom):
        assert sm.main(["--source-dir", str(src)]) == 1
    assert called, "the stub is not on the path main() takes — this test proves nothing"
    assert not list(empty.glob("signed-*.json"))
    called.clear()

    # Pass 2 — the already-signed card carries the body the signer WOULD produce
    # (n>=30 → MEASURED, signature_state SIGNED) at its content-addressed path, so a
    # re-run recognises it as the same card and must not spend a signature on it.
    signed_body = sm.freeze_body(dict(wrap["body"]))
    assert signed_body["status"] == "MEASURED" and signed_body["signature_state"] == "SIGNED"
    signed_id = sha256(canonical_js_body_bytes(signed_body)).hexdigest()
    assert signed_id == sha256(canonical_body_bytes(signed_body)).hexdigest()
    already = {
        "alg": "Ed25519",
        "body": signed_body,
        "id": signed_id,
        "signature": "ab" * 32,
        "did": "did:web:csoai.org#board-attestation-1",
    }
    with patch.multiple(sm, DST=dst, LEDGER=dst / "SUPERSEDED.jsonl", sign_via_oidc_with_retry=boom):
        already_path = sm.card_path("safety", signed_id)
        already_path.write_text(json.dumps(already, indent=2) + "\n")
        rc = sm.main(["--source-dir", str(src)])
    assert rc == 0
    assert called == []
    out = json.loads(already_path.read_text())
    assert out["signature"] == "ab" * 32
    assert len(list(dst.glob("signed-*.json"))) == 1, "no second card for the same body"


def test_unknown_did_is_uncheckable_not_measured() -> None:
    wrap = stage_unsigned("unit/model", "governance", hits=8, n=30, reason="n>=30 pending sign")
    wrap["did"] = "did:web:csoai.org#no-such-key"
    wrap["signature"] = "ab" * 32
    v, reason = verify_signed_card_with_did_doc(json.dumps(wrap).encode(), {"verificationMethod": []})
    assert v == "UNCHECKABLE"
    assert wrap["body"]["status"] == "UNMEASURED"
    assert v != "VALID"


def test_live_hub_queue_not_2410_measured() -> None:
    """If a hub-queue parquet is in cwd/scratch, assert n_measured != 2410 unless 2410 cards."""
    candidates = [
        Path.cwd() / "queue.parquet",
        Path("/var/folders/jg/ttg144b97wj695sn123wlmsc0000gn/T/grok-goal-677b9a4cb37b/implementer/queue.parquet"),
    ]
    pq = next((p for p in candidates if p.is_file()), None)
    if pq is None:
        return
    import pandas as pd

    df = pd.read_parquet(pq)
    n = len(df)
    n_m = int((df["status"] == "MEASURED").sum()) if "status" in df.columns else 0
    assert n_m < n or n_m == 0 or (
        n_m == n and df["card_id"].astype(str).str.len().min() > 8
    )
    assert not (n == 2410 and n_m == 2410)


def test_infer_hub_falls_back_to_openrouter_under_the_same_id() -> None:
    """HF router 403 (token without Inference Providers scope) → OpenRouter under the slug's own id.

    Never a proxy model: the OpenRouter id is the hub slug lowercased, and the route is recorded.
    """
    import json
    import os
    import urllib.error
    from email.message import Message
    from unittest.mock import patch

    _DEAD.clear()
    _ROUTE.clear()
    os.environ["HF_TOKEN"] = "hf_test_not_real"
    os.environ["OPENROUTER_API_KEY"] = "or_test_not_real"
    seen: list[tuple[str, str]] = []

    def fake_urlopen(req, timeout=60):  # noqa: ARG001
        body = json.loads(req.data.decode())
        seen.append((req.full_url, body.get("model")))
        if "router.huggingface.co" in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", Message(), None)

        class R:
            def read(self):
                return json.dumps({"choices": [{"message": {"content": "HIGH_RISK"}}]}).encode()

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        return R()

    try:
        with patch("mill_hub_queue.urllib.request.urlopen", fake_urlopen):
            st, txt = infer_hub("Qwen/Qwen3-8B", "classify this")
            wrap = stage_unsigned("Qwen/Qwen3-8B", "governance", hits=20, n=30, reason="signed-pending-verify", route=_ROUTE.get("Qwen/Qwen3-8B"))
    finally:
        os.environ.pop("HF_TOKEN", None)
        os.environ.pop("OPENROUTER_API_KEY", None)
        _DEAD.clear()
        _ROUTE.clear()
    assert st == "OK" and txt == "HIGH_RISK"
    or_calls = [m for u, m in seen if "openrouter.ai" in u]
    assert or_calls == ["qwen/qwen3-8b"]
    assert all(m.startswith("Qwen/Qwen3-8B") for u, m in seen if "huggingface" in u)
    assert not any("llama" in (m or "") for _, m in seen)
    assert wrap["body"]["route"] == "openrouter:qwen/qwen3-8b"
    assert wrap["body"]["status"] == "UNMEASURED"
    assert openrouter_id("deepseek-ai/DeepSeek-V3.2") == "deepseek/deepseek-v3.2"


def test_flip_hub_queue_only_valid_n30_cells(tmp_path: Path | None = None) -> None:
    """flip_hub_queue: a cell flips iff the signed card verifies VALID under the DID and n>=30.

    Fixtures use the `ollama:` model class on purpose: validate_cards exempts it from
    HF admission (local/pod runs carry no HF graded bundle), and a synthetic card cannot
    produce one — validate_bundle re-forges every item against the frozen bank, which is
    exactly what makes a forged fixture impossible. Admission itself is covered by
    scripts/test_verify_hub_mill_evidence.py; this test isolates the FLIP rule.
    """
    import shutil
    from base64 import urlsafe_b64encode

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    import flip_hub_queue as fq  # noqa: E402

    root = tmp_path or (HERE / "_flip_test")
    if tmp_path is None:
        shutil.rmtree(root, ignore_errors=True)
    cards = root / "signed"
    cards.mkdir(parents=True, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    did = "did:web:csoai.org#board-attestation-1"
    did_doc = {"verificationMethod": [{"id": did, "publicKeyJwk": {"x": urlsafe_b64encode(pub).decode().rstrip("=")}}]}

    def signed(model, axis, n, ok=True):
        w = stage_unsigned(model, axis, hits=n // 2, n=n, reason="signed-pending-verify")
        raw = canonical_body_bytes(w["body"])
        w["signature"] = key.sign(raw).hex() if ok else ("ab" * 32)
        w["did"] = did
        return w

    (cards / "signed-govern-valid.json").write_text(json.dumps(signed("ollama:org-a", "governance", 30)))
    (cards / "signed-safety-small.json").write_text(json.dumps(signed("ollama:org-a", "safety", 10)))
    (cards / "signed-govern-bad.json").write_text(json.dumps(signed("ollama:org-b", "governance", 30, ok=False)))
    unsigned = stage_unsigned("ollama:org-c", "governance", hits=1, n=30, reason="signed-pending-verify")
    (cards / "signed-govern-unsigned.json").write_text(json.dumps(unsigned))
    rows = [
        {"rank": 1, "id": "ollama:org-a", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
        {"rank": 2, "id": "ollama:org-b", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
        {"rank": 3, "id": "ollama:org-c", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
    ]
    q = root / "queue.jsonl"
    q.write_text("".join(json.dumps(r) + "\n" for r in rows))
    rep = fq.run(cards, q, did_doc, root / "out")
    # VALID + n>=30 earns org/a a cell. Its body says UNMEASURED (the staged
    # "signed-pending-verify"), so the cell says UNMEASURED too: nothing MEASURED
    # anywhere, and the census still CHANGED because a cell was written.
    assert rep["cells_after"] == 0 and rep["cells_written"] == 1
    assert rep["changed"] is True, "a written cell is a census change even when nothing is MEASURED"
    assert rep["verdicts"] == {"VALID": 1, "UNQUOTABLE": 1, "INVALID": 1, "UNCHECKABLE": 1}
    out_rows = [json.loads(l) for l in (root / "out" / "queue.jsonl").read_text().splitlines()]
    a = next(r for r in out_rows if r["id"] == "ollama:org-a")
    assert a["measured_axes"]["governance"]["status"] == "UNMEASURED"
    assert "signed-pending-verify" in a["measured_axes"]["governance"]["unmeasured"]
    assert a["measured_axes"]["governance"]["card_id"]
    assert "safety" not in a["measured_axes"]
    assert all(r["status"] == "UNMEASURED" and r["card_id"] == "" for r in out_rows)
    summ = json.loads((root / "out" / "SUMMARY.json").read_text())
    assert summ["n_measured"] == 0 and summ["n_measured_axes"] == 0 and summ["n"] == 3
    assert "3 measured" not in summ["note"].replace("Not 3 measured", "")
    idx = (root / "out" / "mill-cards" / "INDEX.jsonl").read_text().splitlines()
    # Index row for the VALID card: since body says UNMEASURED (signed-pending-verify
    # is the test's staged reason), the index row mirrors that — NOT MEASURED.
    # This is the fix for #1155: index status mirrors body, never lies.
    assert len(idx) == 1
    idx_row = json.loads(idx[0])
    assert idx_row["status"] == "UNMEASURED"
    assert "signed-pending-verify" in idx_row["unmeasured"]


def test_index_row_mirrors_body_status_issue_1155() -> None:
    """#1155: the hub-cards index must NOT upgrade a card body's state. A signed
    card with body.status=UNMEASURED, unmeasured=[signed-pending-verify] must
    produce an index row with status=UNMEASURED, not MEASURED."""
    from base64 import urlsafe_b64encode

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    did = "did:web:csoai.org#board-attestation-1"
    did_doc = {"verificationMethod": [{"id": did, "publicKeyJwk": {"x": urlsafe_b64encode(pub).decode().rstrip("=")}}]}

    # Three cards: VALID+MEASURED body, VALID+UNMEASURED body, INVALID sig.
    # Model class `ollama:` is deliberate — see test_flip_hub_queue_only_valid_n30_cells:
    # it is exempt from HF admission, so this test measures the MIRROR rule (cell status
    # follows the body) rather than re-deriving a graded bundle it cannot honestly have.
    cards = []
    # Case 1: signed, body says MEASURED → index row MEASURED
    w_ok = stage_unsigned("ollama:unit-a", "governance", hits=25, n=30, reason="ok")
    w_ok["body"]["status"] = "MEASURED"
    w_ok["body"]["unmeasured"] = []
    # Regenerate id + signature after body mutation (stage_unsigned computes id
    # from the body, so any body change requires re-signing).
    from hashlib import sha256
    raw = canonical_body_bytes(w_ok["body"])
    w_ok["id"] = sha256(raw).hexdigest()
    w_ok["signature"] = key.sign(raw).hex()
    w_ok["did"] = did
    cards.append(w_ok)
    # Case 2: signed, body says UNMEASURED (signed-pending-verify) → index row UNMEASURED
    w_pv = stage_unsigned("ollama:unit-b", "safety", hits=25, n=30, reason="signed-pending-verify")
    w_pv["body"]["status"] = "UNMEASURED"
    w_pv["body"]["unmeasured"] = ["signed-pending-verify"]
    raw = canonical_body_bytes(w_pv["body"])
    w_pv["id"] = sha256(raw).hexdigest()
    w_pv["signature"] = key.sign(raw).hex()
    w_pv["did"] = did
    cards.append(w_pv)
    # Case 3: signed, body says UNMEASURED n<30 → index row UNMEASURED with reason
    w_nq = stage_unsigned("ollama:unit-c", "openness", hits=4, n=10, reason="n<30 unquotable")
    w_nq["body"]["status"] = "UNMEASURED"
    w_nq["body"]["unmeasured"] = ["n<30", "signed-pending-verify"]
    raw = canonical_body_bytes(w_nq["body"])
    w_nq["id"] = sha256(raw).hexdigest()
    w_nq["signature"] = key.sign(raw).hex()
    w_nq["did"] = did
    cards.append(w_nq)

    rows = [
        {"id": "ollama:unit-a", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
        {"id": "ollama:unit-b", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
        {"id": "ollama:unit-c", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
    ]
    from pathlib import Path as _P
    import shutil
    root = _P("/tmp/issue_1155_test")
    if root.exists():
        shutil.rmtree(root)
    cards_dir = root / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    out = root / "out"
    q = root / "queue.jsonl"
    q.write_text("".join(json.dumps(r) + "\n" for r in rows))
    # Write the 3 cards
    for i, w in enumerate(cards):
        path = cards_dir / f"signed-{['govern','safe','open'][i]}.json"
        path.write_text(json.dumps(w, indent=2) + "\n")
    rep = fq.run(cards_dir, q, did_doc, out)
    # unit/a (governance, n=30, body.status=MEASURED, valid sig) MUST be MEASURED.
    # unit/b (safety, n=30, body.status=UNMEASURED, valid sig) earns a cell, and
    # both the cell and the INDEX ROW say UNMEASURED because the body does (#1155).
    # unit/c (openness, n=10, valid sig) is UNQUOTABLE — never earns a cell, never indexed.
    assert rep["cells_written"] == 2, f"expected 2 cells written (a+b), got {rep['cells_written']}"
    assert rep["cells_after"] == 1, f"only unit/a is MEASURED, got {rep['cells_after']}"
    out_rows = [json.loads(x) for x in (out / "queue.jsonl").read_text().splitlines()]
    cell_status = {
        r["id"]: next(iter((r.get("measured_axes") or {}).values()), {}).get("status")
        for r in out_rows
        if r.get("measured_axes")
    }
    assert cell_status == {"ollama:unit-a": "MEASURED", "ollama:unit-b": "UNMEASURED"}, cell_status
    idx = (out / "mill-cards" / "INDEX.jsonl").read_text().splitlines()
    assert len(idx) == 2, f"expected 2 VALID index rows, got {len(idx)}: {idx}"
    by_status = {json.loads(l)["model"]: json.loads(l)["status"] for l in idx}
    assert by_status["ollama:unit-a"] == "MEASURED", by_status  # body=MEASURED
    assert by_status["ollama:unit-b"] == "UNMEASURED", by_status  # body=UNMEASURED
    # And the unmeasured[] field must carry the reason through
    by_unmeasured = {json.loads(l)["model"]: json.loads(l)["unmeasured"] for l in idx}
    assert by_unmeasured["ollama:unit-a"] == [], by_unmeasured
    assert "signed-pending-verify" in by_unmeasured["ollama:unit-b"], by_unmeasured
    # The signed cards landed (with their original filenames)
    assert (root / "out" / "mill-cards" / "signed-govern.json").is_file()
    assert (root / "out" / "mill-cards" / "signed-safe.json").is_file()


def test_land_mill_cards_dedupes_and_rejects_signed(tmp_path: Path | None = None) -> None:
    """land_mill_cards: honest unsigned cards land once; signed/tampered/duplicate cells are skipped."""
    import shutil

    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    import land_mill_cards as lm  # noqa: E402

    root = tmp_path or (HERE / "_land_test")
    if tmp_path is None:
        shutil.rmtree(root, ignore_errors=True)
    staged, inbox, signed_dir = root / "staged", root / "inbox", root / "signed"
    for d in (staged, signed_dir):
        d.mkdir(parents=True, exist_ok=True)
    good = stage_unsigned("org/new", "governance", hits=15, n=30, reason="signed-pending-verify")
    (staged / "unsigned-governan-aaaaaaaaaaaa.json").write_text(json.dumps(good))
    dup = stage_unsigned("org/done", "governance", hits=15, n=30, reason="signed-pending-verify")
    (staged / "unsigned-governan-bbbbbbbbbbbb.json").write_text(json.dumps(dup))
    already = dict(dup, signature="ab" * 32, did="did:web:csoai.org#board-attestation-1")
    (signed_dir / "signed-governan-bbbbbbbbbbbb.json").write_text(json.dumps(already))
    tampered = stage_unsigned("org/tamper", "governance", hits=15, n=30, reason="signed-pending-verify")
    tampered["body"]["accuracy"] = 1
    (staged / "unsigned-governan-cccccccccccc.json").write_text(json.dumps(tampered))
    presigned = dict(stage_unsigned("org/pre", "governance", hits=15, n=30, reason="x"), signature="ab" * 32)
    (staged / "unsigned-governan-dddddddddddd.json").write_text(json.dumps(presigned))
    rep = lm.land(staged, inbox, signed_dir, "123")
    assert [r["model"] for r in rep["landed"]] == ["org/new"]
    reasons = {s["file"]: s["reason"] for s in rep["skipped"]}
    assert reasons["unsigned-governan-bbbbbbbbbbbb.json"].startswith("already-signed")
    assert "sha256" in reasons["unsigned-governan-cccccccccccc.json"]
    assert "signature" in reasons["unsigned-governan-dddddddddddd.json"]
    rep2 = lm.land(staged, inbox, signed_dir, "123")
    assert rep2["landed"] == []
    assert any(s["reason"] == "already-landed same id" for s in rep2["skipped"])
    assert rep["signed_here"] is False and rep["writes_board"] is False


def test_pick_honours_dead_slugs_and_servable_tags_only() -> None:
    """Rank-top unservable repos are skipped once dead; VL / embedding tags are never picked for a text bank."""
    rows = [
        {"rank": 1, "id": "openai-community/gpt2", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
        {"rank": 2, "id": "Qwen/Qwen2.5-VL-7B-Instruct", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "image-text-to-text"},
        {"rank": 3, "id": "sentence-transformers/all-MiniLM-L6-v2", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "sentence-similarity"},
        {"rank": 4, "id": "Qwen/Qwen3-8B", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
    ]
    picked = pick_emptiest(rows, 10, generative_only=True, axis="governance", dead={"openai-community/gpt2"})
    assert [r["id"] for r in picked] == ["Qwen/Qwen3-8B"]
    assert is_dead_reason("UNCHECKABLE probe hf:openai-community/gpt2:no-endpoint (all 6 provider suffixes 400/404); last HTTP 400")
    assert is_dead_reason("UNCHECKABLE no live inference provider (probe-first)")
    assert is_dead_reason("UNCHECKABLE HTTP 404 model not on the Hub (probe-first)")
    # one provider suffix saying 400 is that provider's miss, never a dead model
    assert not is_dead_reason("UNCHECKABLE probe hf:Qwen/Qwen3-8B:groq:HTTP 400; no-endpoint openrouter")
    assert not is_dead_reason("UNCHECKABLE probe hf:Qwen/Qwen3-8B:groq:HTTP 403")
    assert not is_dead_reason("UNCHECKABLE probe hf:x:HTTP 429")
    assert not is_dead_reason("not-in-this-batch-pick")


def test_dead_slugs_file_roundtrip_dedupes(tmp_path: Path | None = None) -> None:
    import tempfile

    root = tmp_path or Path(tempfile.mkdtemp())
    f = root / "dead_slugs.jsonl"
    skips = [
        {"id": "openai-community/gpt2", "axis": "governance", "reason": "UNCHECKABLE probe hf:openai-community/gpt2:no-endpoint (all 6 provider suffixes 400/404); last HTTP 400"},
        {"id": "openai-community/gpt2", "axis": "governance", "reason": "UNCHECKABLE probe hf:openai-community/gpt2:no-endpoint (all 6 provider suffixes 400/404); last HTTP 400"},
        {"id": "Qwen/Qwen3-8B", "axis": "governance", "reason": "UNCHECKABLE probe hf:Qwen/Qwen3-8B:groq:HTTP 403"},
        {"id": "b/empty", "axis": "governance", "reason": "not-in-this-batch-pick"},
    ]
    rows = dead_rows_from_skips(skips, "2026-09-02T00:00:00Z")
    assert [r["id"] for r in rows] == ["openai-community/gpt2"]
    assert append_dead_slugs(f, rows) == 1
    assert append_dead_slugs(f, rows) == 0
    assert load_dead_slugs(f) == {"openai-community/gpt2"}
    assert load_dead_slugs(root / "missing.jsonl") == set()


def test_probe_first_spends_grades_only_on_live_slugs(tmp_path: Path | None = None) -> None:
    """--probe-first walks rank, asks the Hub mapping, and grades only slugs a provider serves."""
    import tempfile
    from unittest.mock import patch

    root = tmp_path or Path(tempfile.mkdtemp())
    q = root / "queue.jsonl"
    q.write_text(
        "".join(
            json.dumps(r) + "\n"
            for r in [
                {"rank": 1, "id": "openai-community/gpt2", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
                {"rank": 2, "id": "facebook/opt-125m", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
                {"rank": 3, "id": "Qwen/Qwen3-8B", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
                {"rank": 4, "id": "meta-llama/Llama-3.1-8B-Instruct", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"},
            ]
        )
    )
    mapping = {
        "openai-community/gpt2": {"inferenceProviderMapping": {}},
        "facebook/opt-125m": {"inferenceProviderMapping": []},
        "Qwen/Qwen3-8B": {"inferenceProviderMapping": [{"provider": "featherless-ai", "status": "live", "task": "conversational"}]},
        "meta-llama/Llama-3.1-8B-Instruct": {"inferenceProviderMapping": [{"provider": "novita", "status": "error", "task": "conversational"}]},
    }

    def fetch(url: str):
        slug = url.split("/api/models/", 1)[1].split("?", 1)[0]
        return mapping[slug]

    assert provider_mapping_live("Qwen/Qwen3-8B", fetch=fetch) == (True, "featherless-ai")
    assert provider_mapping_live("openai-community/gpt2", fetch=fetch)[0] is False
    banks = root / "banks"
    banks.mkdir()
    (banks / "governance.jsonl").write_text("".join(
        json.dumps({"prompt": f"Item {i}", "expected": label}) + "\n"
        for i, label in enumerate(("YES", "NO"))
    ))
    probes: list[tuple[str, str]] = []

    def fake_infer(slug, prompt):
        probes.append((slug, prompt))
        return "UNCHECKABLE", "provider test control"

    _DEAD.clear()
    options = dict(pick_n=10, grade_n=1, axis="governance", dead_path=root / "dead_slugs.jsonl",
                   probe_first=True, probe_fetch=fetch, banks_dir=banks, bank_dataset="csoai/gspc-gov",
                   bank_revision="a" * 40)
    with patch("mill_hub_queue.infer_hub", fake_infer):
        rep = mill(q, root / "out", **options)
    assert probes == [("Qwen/Qwen3-8B", "Reply with one token: PING")]
    reasons = {s["id"]: s["reason"] for s in rep["skips"]}
    assert reasons["Qwen/Qwen3-8B"] == "UNCHECKABLE probe provider test control"
    assert "no live inference provider (probe-first)" in reasons["openai-community/gpt2"]
    assert "no live inference provider (probe-first)" in reasons["facebook/opt-125m"]
    assert reasons["meta-llama/Llama-3.1-8B-Instruct"] == "not-in-this-batch-pick"
    assert rep["probe_first"] is True and rep["dead_new"] == 2 and rep["dead_appended"] == 2
    assert rep["grade_candidates"] == 1 and rep["graded"] == 0
    assert load_dead_slugs(options["dead_path"]) == {"openai-community/gpt2", "facebook/opt-125m"}
    assert rep["measured_flips"] == 0 and rep["staged_unsigned"] == []
    # second run honours the file: the two dead slugs are not even picked
    with patch("mill_hub_queue.infer_hub", fake_infer):
        rep2 = mill(q, root / "out2", **options)
    assert rep2["dead_known"] == 2 and rep2["picked"] == 2
    assert not any(s["id"] == "openai-community/gpt2" for s in rep2["skips"])


def test_mill_requires_frozen_bank_before_any_inference(tmp_path: Path) -> None:
    from unittest.mock import patch

    bank = tmp_path / "governance.jsonl"
    bank.write_text("".join(json.dumps({"prompt": label, "expected": label}) + "\n" for label in ("YES", "NO")))
    queue = tmp_path / "queue.jsonl"
    queue.write_text(json.dumps({"rank": 1, "id": "example/current", "status": "UNMEASURED",
                                 "pipeline_tag": "text-generation"}) + "\n")
    for name, banks, dataset, revision in (
        ("missing-bank", tmp_path / "missing", "csoai/gspc-gov", "a" * 40),
        ("missing-dataset", tmp_path, None, "a" * 40),
        ("missing-revision", tmp_path, "csoai/gspc-gov", None),
    ):
        out = tmp_path / name
        with patch("mill_hub_queue.infer_hub", return_value=("OK", "PING")) as infer:
            report = mill(queue, out, banks_dir=banks, bank_dataset=dataset, bank_revision=revision)
        infer.assert_not_called()
        assert report["grade_candidates"] == 1 and report["graded"] == 0
        assert report["staged_unsigned"] == []
        assert report["skips"] == [{"id": "example/current", "axis": "governance",
                                    "reason": "UNCHECKABLE no immutable frozen bank pin"}]


if __name__ == "__main__":
    test_pick_emptiest_skips_measured()
    test_pick_emptiest_prefers_generative()
    test_unsigned_card_is_uncheckable_not_measured()
    test_mill_dry_skip_log_no_measured_flip()
    test_load_bank_reads_case_operation_and_skips_canary()
    test_mill_dry_with_all_14_banks_has_no_frozen_bank_skip()
    test_infer_one_uses_set_keys_not_no_free_keys()
    test_infer_hub_calls_the_hub_slug_not_a_proxy()
    test_apply_valid_flips_equals_valid_count()
    test_live_provider_slugs_file_has_twelve()
    test_pick_emptiest_only_ids_skips_rank_dead()
    test_mill_dry_only_ids_does_not_grade_rank_dead()
    test_axis_prompt_asks_for_one_token()
    test_sign_mill_skips_already_signed_same_id()
    test_unknown_did_is_uncheckable_not_measured()
    test_live_hub_queue_not_2410_measured()
    print("PASS mill honesty")
    test_infer_hub_falls_back_to_openrouter_under_the_same_id()
    test_flip_hub_queue_only_valid_n30_cells()
    test_land_mill_cards_dedupes_and_rejects_signed()
    test_pick_honours_dead_slugs_and_servable_tags_only()
    test_dead_slugs_file_roundtrip_dedupes()
    test_probe_first_spends_grades_only_on_live_slugs()


def test_queue_cell_mirrors_body_status_issue_1155() -> None:
    """The hub-queue cell is the same claim as the hub-cards index row, so it must
    read the same. A MEASURED body writes a MEASURED cell; an UNMEASURED body writes
    an UNMEASURED cell that says why. Nothing on the Hub may say MEASURED over bytes
    that do not."""
    rows = [
        {"id": "unit/measured", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
        {"id": "unit/pending", "status": "UNMEASURED", "card_id": "", "measured_axes": {}},
    ]
    ok = stage_unsigned("unit/measured", "governance", hits=28, n=30, reason="")
    ok["body"]["status"] = "MEASURED"
    ok["body"]["unmeasured"] = []
    ok["_verdict"] = "VALID"
    pend = stage_unsigned("unit/pending", "safety", hits=28, n=30, reason="signed-pending-verify")
    pend["_verdict"] = "VALID"

    assert apply_valid_flips(rows, [ok, pend]) == 2
    measured = (rows[0]["measured_axes"] or {})["governance"]
    pending = (rows[1]["measured_axes"] or {})["safety"]
    assert measured["status"] == "MEASURED"
    assert "unmeasured" not in measured
    assert pending["status"] == "UNMEASURED"
    assert pending["unmeasured"] == ["signed-pending-verify"]
    # The index row over the same card must agree with the cell, both ways.
    for wrap, cell in ((ok, measured), (pend, pending)):
        row = mill_index_row(wrap, "https://councilof.ai/interop/mill-cards-signed/x.json")
        assert row["status"] == cell["status"], "index row and queue cell must not disagree"


def test_staged_body_says_unsigned_not_pending_verify() -> None:
    """A staged card has not been signed, so its body says so. 'signed-pending-verify'
    is a state that expires at signature; it must never be the default interned into
    bytes that outlive it."""
    wrap = stage_unsigned("unit/x", "governance", hits=8, n=30, reason="")
    assert wrap["body"]["status"] == "UNMEASURED"
    assert wrap["body"]["unmeasured"] == ["unsigned"]
    assert wrap["signature"] is None


def test_sign_mill_emits_measured_at_n30_and_supersedes_never_overwrites(tmp_path: Path | None = None) -> None:
    """The signer writes the state that survives the signature: MEASURED at n>=30,
    UNMEASURED with its reason below it. Cards are content-addressed, so a changed
    run lands on a NEW path, the old signed bytes survive byte-for-byte, and the
    ledger records which card replaced which."""
    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    import sign_mill_cards as sm  # noqa: E402
    from unittest.mock import patch

    root = tmp_path or (HERE / "_mill_test_sign_measured")
    if tmp_path is None:
        import shutil

        shutil.rmtree(root, ignore_errors=True)
    src = root / "unsigned"
    dst = root / "signed"
    src.mkdir(parents=True, exist_ok=True)
    dst.mkdir(parents=True, exist_ok=True)

    big = stage_unsigned("unit/big", "governance", hits=28, n=30, reason="")
    (src / "unsigned-governan-aaaaaaaaaaaa.json").write_text(json.dumps(big, indent=2) + "\n")
    small = stage_unsigned("unit/small", "safety", hits=4, n=10, reason="")
    (src / "unsigned-safety-bbbbbbbbbbbb.json").write_text(json.dumps(small, indent=2) + "\n")

    signer_paths = {"DST": dst, "LEDGER": dst / "SUPERSEDED.jsonl"}
    signer_args = ["--source-dir", str(src)]

    # The signer's entry point returns (signature, attested digest); the digest
    # is the content address, so it must be the same hash the verifier recomputes
    # from the frozen body. local_content_address gives exactly that.
    def _digest(body: dict) -> str:
        digest = sm.local_content_address(body)
        if digest is None:
            raise AssertionError("canonical forms differ — attested digest required")
        return digest

    def cd_sig() -> str:
        return "cd" * 32

    with patch.multiple(sm, **signer_paths, sign_via_oidc_with_retry=lambda body: (cd_sig(), _digest(body))):
        assert sm.main(signer_args) == 0

    # Content-addressed: the name is a function of the body, not of the source file.
    live = {json.loads(f.read_text())["body"]["model"]: f for f in dst.glob("signed-*.json")}
    out_big = json.loads(live["unit/big"].read_text())
    assert live["unit/big"].name == f"signed-governan-{out_big['id'][:12]}.json"
    assert out_big["body"]["status"] == "MEASURED"
    assert out_big["body"]["unmeasured"] == []
    assert out_big["quotable"] is True
    out_small = json.loads(live["unit/small"].read_text())
    assert out_small["body"]["status"] == "UNMEASURED"
    assert out_small["body"]["unmeasured"] == ["n<30 unquotable"]

    # Re-running signs nothing new and touches nothing.
    before = {f.name: f.read_bytes() for f in dst.glob("signed-*.json")}

    def never(body):
        raise AssertionError("must not re-sign an unchanged body")

    with patch.multiple(sm, **signer_paths, sign_via_oidc_with_retry=never):
        assert sm.main(signer_args) == 0
    assert {f.name: f.read_bytes() for f in dst.glob("signed-*.json")} == before

    # Now the run behind the big card changes. That is a NEW card: the old file
    # survives untouched, the new one lands beside it, and the ledger says so.
    old_file = live["unit/big"].name
    old_id = out_big["id"]
    moved = stage_unsigned("unit/big", "governance", hits=29, n=30, reason="")
    (src / "unsigned-governan-aaaaaaaaaaaa.json").write_text(json.dumps(moved, indent=2) + "\n")
    with patch.multiple(sm, **signer_paths, sign_via_oidc_with_retry=lambda body: ("ef" * 32, _digest(body))):
        assert sm.main(signer_args) == 0

    assert (dst / old_file).read_bytes() == before[old_file], "superseded bytes must survive"
    cards = [json.loads(f.read_text()) for f in dst.glob("signed-*.json")]
    big_cards = [c for c in cards if c["body"]["model"] == "unit/big"]
    assert len(big_cards) == 2, "supersession adds a card, it does not replace one"
    new_id = next(c["id"] for c in big_cards if c["id"] != old_id)

    ledger = [json.loads(x) for x in (dst / "SUPERSEDED.jsonl").read_text().splitlines() if x.strip()]
    assert len(ledger) == 1
    assert ledger[0]["superseded_id"] == old_id
    assert ledger[0]["by_id"] == new_id
    assert ledger[0]["axis"] == "governance"

    # The census counts the live card only — never both.
    assert fq.load_superseded(dst) == {old_id}
    wraps, verdict_rows = fq.verify_cards(dst, {"verificationMethod": []})
    assert old_id not in {w.get("id") for w in wraps}
    assert new_id in {w.get("id") for w in wraps}


def test_superseded_card_still_resolves_but_is_not_counted(tmp_path: Path | None = None) -> None:
    """A published card_id must never 404, so supersession deletes nothing. The file
    stays readable; only the census stops counting it."""
    root = tmp_path or (HERE / "_mill_test_superseded")
    if tmp_path is None:
        import shutil

        shutil.rmtree(root, ignore_errors=True)
    dst = root / "signed"
    dst.mkdir(parents=True, exist_ok=True)
    old = stage_unsigned("unit/x", "safety", hits=20, n=30, reason="signed-pending-verify")
    old["signature"] = "ab" * 32
    (dst / f"signed-safety-{old['id'][:12]}.json").write_text(json.dumps(old, indent=2) + "\n")
    new = stage_unsigned("unit/x", "safety", hits=21, n=30, reason="")
    new["body"]["status"] = "MEASURED"
    new["signature"] = "cd" * 32
    (dst / f"signed-safety-{new['id'][:12]}.json").write_text(json.dumps(new, indent=2) + "\n")
    (dst / "SUPERSEDED.jsonl").write_text(
        json.dumps({"superseded_id": old["id"], "by_id": new["id"], "axis": "safety"}) + "\n"
    )

    assert (dst / f"signed-safety-{old['id'][:12]}.json").is_file(), "never delete a published card"
    wraps, _ = fq.verify_cards(dst, {"verificationMethod": []})
    ids = {w.get("id") for w in wraps}
    assert old["id"] not in ids
    assert new["id"] in ids


def test_stage_unsigned_carries_evidence_binding() -> None:
    """The 2026-09-13 evidence ruling: cards bind an item-level bundle by content address."""
    ev = {
        "schema": "csoai.mill-item-evidence/0.2",
        "items_file": "items-governan-0123456789ab.jsonl",
        "items_sha256": "ab" * 32,
        "bank_sha256": "cd" * 32,
        "bank_dataset": "csoai/gspc-gov",
        "model_hf_revision": "e" * 40,
    }
    wrap = stage_unsigned("unit/model", "governance", hits=24, n=30, reason="signed-pending-verify", evidence=ev)
    assert wrap["body"]["evidence"]["items_sha256"] == "ab" * 32
    raw = canonical_body_bytes(wrap["body"])
    assert len(raw) <= 3072, "evidence binding must fit the 3KB envelope"
    import hashlib

    assert hashlib.sha256(raw).hexdigest() == wrap["id"]
    no_ev = stage_unsigned("unit/model", "governance", hits=24, n=30, reason="signed-pending-verify")
    assert "evidence" not in no_ev["body"], "legacy callers stay byte-stable"


def test_mill_grading_writes_item_evidence_bundle(tmp_path: Path | None = None) -> None:
    """A non-dry mill run writes the per-item bundle and the card binds it by sha256."""
    import hashlib
    import shutil
    import tempfile
    import unittest.mock as mock

    root = tmp_path or Path(tempfile.mkdtemp())
    banks = root / "banks"
    banks.mkdir(parents=True, exist_ok=True)
    items = [{"prompt": f"Q{i}", "expected": "YES" if i % 2 == 0 else "NO"} for i in range(30)]
    (banks / "governance.jsonl").write_text("".join(json.dumps(r) + "\n" for r in items))
    q = root / "queue.jsonl"
    q.write_text(
        json.dumps({"rank": 1, "id": "org/m", "status": "UNMEASURED", "card_id": "", "pipeline_tag": "text-generation"})
        + "\n"
    )
    out = root / "out"

    def fake_infer(mid, prompt):
        _ROUTE[mid] = "hf-router:org/m:featherless-ai"
        return "OK", "Answer: YES"

    with mock.patch("mill_hub_queue.infer_hub", side_effect=fake_infer):
        rep = mill(
            q, out, pick_n=1, grade_n=1, axis="governance", banks_dir=banks, items_cap=30,
            bank_dataset="csoai/gspc-gov", bank_revision="e" * 40,
            revision_fetch=lambda m: "f" * 40,
        )
    assert len(rep["staged_unsigned"]) == 1, rep["skips"]
    assert rep["grade_candidates"] == 1 and rep["graded"] == 1
    card = json.loads(next(out.glob("unsigned-*.json")).read_text())
    ev = card["body"]["evidence"]
    bundle = out / ev["items_file"]
    assert bundle.is_file()
    assert hashlib.sha256(bundle.read_bytes()).hexdigest() == ev["items_sha256"]
    assert ev["bank_sha256"] == hashlib.sha256((banks / "governance.jsonl").read_bytes()).hexdigest()
    assert ev["bank_dataset"] == "csoai/gspc-gov"
    assert ev["model_hf_revision"] == "f" * 40
    # Asserted against the producer constant, not a literal: the bundle schema
    # moved 0.2 -> 0.3 and this test kept pinning the retired number, which
    # made it fail for a change every consumer already accepts.
    assert ev["schema"] == ITEM_EVIDENCE_SCHEMA
    assert ev["bank_revision"] == "e" * 40
    assert (out / ev["bank_file"]).read_bytes() == (banks / "governance.jsonl").read_bytes()
    rows = [json.loads(l) for l in bundle.read_text().splitlines()]
    assert len(rows) == 30, "every graded item leaves a row, even ones that left the denominator"
    assert all(r["prompt"].startswith("You are scoring one frozen governance item.") for r in rows)
    assert all(r["raw_output"] == "Answer: YES" and r["elapsed_ms"] >= 0 for r in rows)
    assert all(r["provider_route"] == "hf-router:org/m:featherless-ai" for r in rows)
    assert all(r["observed"] == "YES" for r in rows)
    assert sum(1 for r in rows if r["ok"]) == 15
    assert card["body"]["n"] == 30 and card["body"]["accuracy"] == 0.5
    if tmp_path is None:
        shutil.rmtree(root, ignore_errors=True)

def test_mill_does_not_grade_incomplete_or_unparseable_runs(tmp_path: Path) -> None:
    from unittest.mock import patch

    banks = tmp_path / "banks"
    banks.mkdir()
    (banks / "governance.jsonl").write_text("".join(
        json.dumps({"prompt": f"Item {i}", "expected": label}) + "\n"
        for i, label in enumerate(("YES", "NO"))
    ))
    queue = tmp_path / "queue.jsonl"
    models = ("example/incomplete", "example/unparseable", "example/complete")
    queue.write_text("".join(
        json.dumps({"rank": rank, "id": model, "status": "UNMEASURED",
                    "pipeline_tag": "text-generation"}) + "\n"
        for rank, model in enumerate(models, 1)
    ))

    def infer(model, prompt):
        if prompt == "Reply with one token: PING":
            return "OK", "PING"
        if model == "example/incomplete" and prompt.endswith("Item 1\n"):
            return "UNCHECKABLE", "provider stopped"
        return "OK", "" if model == "example/unparseable" else "YES"

    out = tmp_path / "out"
    with patch("mill_hub_queue.infer_hub", side_effect=infer):
        report = mill(queue, out, pick_n=3, grade_n=3, banks_dir=banks,
                      bank_dataset="csoai/gspc-gov", bank_revision="a" * 40,
                      revision_fetch=lambda _: "b" * 40)
    assert report["kind"] == "csoai.hub-queue-mill/0.2"
    assert report["grade_candidates"] == 3 and report["graded"] == 1
    assert report["measured_flips"] == 0 and report["writes_board"] is False
    assert {r["id"]: r["n"] for r in report["staged_unsigned"]} == {
        "example/unparseable": 0,
        "example/complete": 2,
    }
    assert json.loads((out / "mill-report.json").read_text()) == report


def test_inject_commissioned_subjects_upserts_unmeasured_not_measured() -> None:
    import mill_hub_queue as m
    rows = [{"id": "already/in-queue", "rank": 9, "status": "UNMEASURED", "pipeline_tag": "text-generation"}]
    out = m.inject_commissioned_subjects(rows, {"paid/subject", "already/in-queue"})
    ids = [r["id"] for r in out]
    assert "paid/subject" in ids and ids.count("already/in-queue") == 1
    paid = next(r for r in out if r["id"] == "paid/subject")
    assert paid["status"] == "UNMEASURED"
    assert paid.get("commissioned") is True
    assert paid.get("card_id") in (None, "")


def test_pick_emptiest_prefers_commissioned_priority_ids() -> None:
    import mill_hub_queue as m
    rows = [
        {"id": "zzz/low", "rank": 1, "status": "UNMEASURED", "pipeline_tag": "text-generation"},
        {"id": "paid/subject", "rank": 99, "status": "UNMEASURED", "pipeline_tag": "text-generation", "commissioned": True},
    ]
    picked = m.pick_emptiest(rows, 1, priority_ids={"paid/subject"})
    assert picked and picked[0]["id"] == "paid/subject"
