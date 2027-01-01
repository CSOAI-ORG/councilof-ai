"""Predicate base class: fail-closed self-test gate + fetch bookkeeping."""
from __future__ import annotations

import json
from typing import List, Optional

from . import core
from .core import DETECTED, NOT_DETECTED, UNREACHABLE, FetchRecord, StubFetcher


class Recorder:
    """Wraps a fetcher; keeps every FetchRecord this measurement used, in order."""

    def __init__(self, fetcher):
        self.fetcher = fetcher
        self.records: List[FetchRecord] = []

    def get(self, url: str, role: str) -> FetchRecord:
        rec = self.fetcher.get(url)
        if not rec.role:
            rec.role = role
        if not any(r is rec for r in self.records):
            self.records.append(rec)
        return rec


class Predicate:
    METHOD_ID = ""
    VERSION = ""
    PROVISION_ID = ""
    PROVISION_REF = ""
    TRACE_NAME = ""
    DESCRIPTION = ""

    _self_test_cache: Optional[dict] = None

    # subclasses implement: evaluate(entry_url, rec) -> (result, signals, evidence, reason)
    def evaluate(self, entry_url: str, rec: Recorder):
        raise NotImplementedError

    def fixture_cases(self) -> list:
        """[(name, target, pages, expected_result)] — subclasses extend the common ones."""
        from .fixtures import common_cases
        return common_cases()

    # ------------------------------------------------------------------ self-test
    def self_test(self, force: bool = False) -> dict:
        cls = type(self)
        if cls._self_test_cache is not None and not force:
            return cls._self_test_cache
        cases, ok = [], True
        for name, target, pages, expected in self.fixture_cases():
            r = self._run(target, StubFetcher(pages))
            passed = r["result"] == expected
            ok = ok and passed
            cases.append({"case": name, "expected": expected, "got": r["result"], "passed": passed})
        # the benign bakery and the unreachable host are mandatory directions
        names = {c["case"] for c in cases}
        if not {"benign_bakery", "unreachable_host"} <= names:
            ok = False
        fx = json.dumps([(n, t, sorted(p.items()), e) for n, t, p, e in self.fixture_cases()], sort_keys=True,
                        default=lambda o: "bytes:" + core.sha256_hex(o) if isinstance(o, bytes) else str(o))
        out = {"ok": ok, "cases_total": len(cases), "cases_passed": sum(c["passed"] for c in cases),
               "fixtures_sha256": core.sha256_hex(fx.encode("utf-8")), "cases": cases}
        cls._self_test_cache = out
        return out

    # ------------------------------------------------------------------ measure
    def _run(self, target: str, fetcher, self_test_summary=None) -> dict:
        started = core.utcnow()
        entry = core.normalise_target(target)
        rec = Recorder(fetcher)
        result, signals, evidence, reason = self.evaluate(entry, rec)
        return core.build_result(self, target, result, signals, evidence, rec.records, started,
                                 reason=reason, self_test=self_test_summary)

    def measure(self, target: str, fetcher=None) -> dict:
        st = self.self_test()
        if not st["ok"]:
            bad = [c["case"] for c in st["cases"] if not c["passed"]]
            raise core.SelfTestFailed(f"{self.METHOD_ID}@{self.VERSION} self-test failed on {bad}; refusing to measure")
        summary = {k: st[k] for k in ("ok", "cases_total", "cases_passed", "fixtures_sha256")}
        return self._run(target, fetcher or core.HttpFetcher(), summary)


def summarise_partial(selected: List[FetchRecord]) -> Optional[str]:
    bad = [r for r in selected if r.unobserved]
    if not bad:
        return None
    return f"partial: {len(bad)} of {len(selected)} selected documents unobservable (" + "; ".join(
        f"{r.requested_url} -> {r.unobserved_reason}" for r in bad[:4]) + ")"


def decide(detected: bool, entry: FetchRecord, selected: List[FetchRecord]):
    """Shared tri-state rule. DETECTED if observed; else UNREACHABLE if the entry document
    or any document the method selected was unobservable (fail-closed); else
    NOT_DETECTED_BY_METHOD."""
    if detected:
        return DETECTED, None
    if entry.unobserved:
        return UNREACHABLE, f"entry document unobservable ({entry.unobserved_reason})"
    if entry.observed_absent:
        return UNREACHABLE, f"entry document answered HTTP {entry.status}"
    p = summarise_partial(selected)
    if p:
        return UNREACHABLE, p
    return NOT_DETECTED, None
