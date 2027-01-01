"""public_trace_predicates — deterministic public-trace predicates (measurement only).

    from public_trace_predicates import PREDICATES, measure
    m = measure("gdpr-13", "example.com")

Results: DETECTED | NOT_DETECTED_BY_METHOD | UNREACHABLE. Never a compliance finding.
"""
from .core import DETECTED, NOT_DETECTED, UNREACHABLE, SelfTestFailed, HttpFetcher, StubFetcher  # noqa: F401
from .gdpr import Gdpr13, Gdpr14, Gdpr37
from .cra import Cra13Cvd, Cra13SupportPeriod, Cra19Importer

__version__ = "0.3.0"

PREDICATES = {
    "gdpr-13": Gdpr13(),
    "gdpr-14": Gdpr14(),
    "gdpr-37": Gdpr37(),
    "cra-13-cvd": Cra13Cvd(),
    "cra-13-support-period": Cra13SupportPeriod(),
    "cra-19-importer": Cra19Importer(),
}


def measure(predicate: str, target: str, fetcher=None) -> dict:
    return PREDICATES[predicate].measure(target, fetcher)


def self_test_all(force: bool = False) -> dict:
    out = {k: p.self_test(force=force) for k, p in PREDICATES.items()}
    return {"ok": all(v["ok"] for v in out.values()), "predicates": out}
