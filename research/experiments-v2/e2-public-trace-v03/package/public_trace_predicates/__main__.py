"""CLI.
  python -m public_trace_predicates selftest
  python -m public_trace_predicates run <predicate|all> <domain-or-url> [--out FILE]
A shared fetcher is used across predicates in one `run all` so each URL is fetched once.
Exit codes: 0 ok, 2 self-test failed (no measurement emitted), 1 usage error.
"""
import argparse
import json
import sys

from . import PREDICATES, self_test_all
from .core import HttpFetcher, SelfTestFailed


def main(argv=None):
    ap = argparse.ArgumentParser(prog="public_trace_predicates")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    r = sub.add_parser("run")
    r.add_argument("predicate", choices=sorted(PREDICATES) + ["all"])
    r.add_argument("target")
    r.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        st = self_test_all()
        print(json.dumps(st, indent=2, ensure_ascii=False))
        return 0 if st["ok"] else 2
    names = sorted(PREDICATES) if a.predicate == "all" else [a.predicate]
    fetcher = HttpFetcher()
    try:
        out = [PREDICATES[n].measure(a.target, fetcher) for n in names]
    except SelfTestFailed as e:
        print(f"SELF-TEST FAILED: {e}", file=sys.stderr)
        return 2
    doc = out[0] if len(out) == 1 else out
    s = json.dumps(doc, indent=2, ensure_ascii=False)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(s)
    else:
        print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
