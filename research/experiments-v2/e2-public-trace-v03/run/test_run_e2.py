"""Offline test of run_e2.py: the HTTP layer is replaced by fixture pages (no network)."""
import csv
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.environ.get("PTP_PKG", os.path.join(HERE, "..", "..", "ptp", "v03"))
sys.path.insert(0, PKG)
sys.path.insert(0, HERE)
from public_trace_predicates import core, fixtures  # noqa: E402
import run_e2  # noqa: E402

PRIV = fixtures.page("Privacy Notice", "<h1>Privacy Notice</h1><p>The controller responsible for processing your personal "
                     "data is Test Co GmbH, Hauptstraße 5, 80331 München, email privacy@test.example. "
                     "Data Protection Officer: dpo@test.example.</p>")
PAGES = {
    "https://good.example/": (200, fixtures.H, fixtures.page("Good", '<h1>Good</h1><a href="/privacy">Privacy Notice</a>')),
    "https://good.example/privacy": (200, fixtures.H, PRIV),
    "https://waf.example/": (403, fixtures.H, fixtures.page("Access Denied", "<h1>Access Denied</h1>")),
    "https://chal.example/": (200, fixtures.H, "<html><head><title>Just a moment...</title></head><body>cf-chl</body></html>"),
    "https://reserve.example/": (200, fixtures.H, fixtures.page("Reserve", "<h1>Reserve</h1>")),
}
CALLS = []


class FakeHttp:
    def __init__(self, *a, **k):
        self._cache = {}

        class S:
            headers = {}
        self.session = S()

    def get(self, url):
        if url in self._cache:
            return self._cache[url]
        CALLS.append((url, time.monotonic(), self.session.headers.get("User-Agent")))
        rec = core.StubFetcher(PAGES).get(url)
        self._cache[url] = rec
        return rec


class Runner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        core.HttpFetcher = FakeHttp
        run_e2.MIN_GAP = 0.3
        cls.out = tempfile.mkdtemp()
        sites = os.path.join(cls.out, "sites.csv")
        with open(sites, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["stratum", "role", "order", "name", "country", "declared_url", "entry_url", "host", "registrable",
                        "n_he_projects", "source", "org_id"])
            for i, h in enumerate(["good.example", "waf.example", "chal.example"], 1):
                w.writerow(["A", "selected", i, "", "", "", f"https://{h}/", h, h, "", "", ""])
            w.writerow(["A", "reserve", 4, "", "", "", "https://reserve.example/", "reserve.example", "reserve.example", "", "", ""])
        sys.argv = ["run_e2.py", "--pkg", PKG, "--sites", sites, "--out", cls.out, "--workers", "3"]
        run_e2.main()
        cls.rows = list(csv.DictReader(open(os.path.join(cls.out, "e2_results.csv"))))
        cls.subs = list(csv.DictReader(open(os.path.join(cls.out, "e2_substitutions.csv"))))

    def outcome(self, host, pred):
        return next(r["outcome"] for r in self.rows if r["host"] == host and r["predicate"] == pred)

    def test_detected_on_good_site(self):
        self.assertEqual(self.outcome("good.example", "gdpr-13"), "DETECTED")
        self.assertEqual(self.outcome("good.example", "gdpr-37"), "DETECTED")

    def test_403_is_blocked_not_evaded(self):
        for p in ("gdpr-13", "cra-13-cvd"):
            self.assertEqual(self.outcome("waf.example", p), "BLOCKED")
        self.assertEqual(sum(1 for u, _, _ in CALLS if u == "https://waf.example/"), 1)  # one GET, no retry

    def test_challenge_page_is_blocked(self):
        self.assertEqual(self.outcome("chal.example", "gdpr-13"), "BLOCKED")
        r = next(r for r in self.rows if r["host"] == "chal.example" and r["predicate"] == "gdpr-13")
        self.assertIn("challenge-page", r["blocked_signal"])

    def test_honest_user_agent(self):
        self.assertTrue(CALLS)
        self.assertTrue(all(ua == run_e2.UA for _, _, ua in CALLS))

    def test_min_gap_per_host(self):
        by = {}
        for u, t, _ in CALLS:
            by.setdefault(u.split("/")[2], []).append(t)
        for h, ts in by.items():
            for a, b in zip(ts, ts[1:]):
                self.assertGreaterEqual(b - a, run_e2.MIN_GAP - 0.02, h)

    def test_reserve_replaces_unreachable_entry_only(self):
        repl = {s["replaced"]: s["by"] for s in self.subs}
        self.assertEqual(repl.get("waf.example"), "reserve.example")
        self.assertNotIn("good.example", repl)
        an = {r["host"] for r in self.rows if r["in_analysis_set"] == "True"}
        self.assertIn("reserve.example", an)
        self.assertNotIn("waf.example", an)


if __name__ == "__main__":
    unittest.main(verbosity=2)
