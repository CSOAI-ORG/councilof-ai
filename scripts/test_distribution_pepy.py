"""Offline coverage for the PyPI counter in both distribution runners."""
import datetime as dt
from pathlib import Path
import runpy
import unittest


class PepyTest(unittest.TestCase):
    def test_lookup(self):
        day = dt.date(2026, 12, 29)
        name = "meok-.github-profile"
        canonical = "meok-github-profile"
        data = dict(id=canonical, total_downloads=7, downloads={str(day): {"1": 3}})
        for directory in (Path(__file__).parent, Path(__file__).parent / "pod-loops"):
            runner = runpy.run_path(str(directory / "distribution-measure.py"))
            def lookup(original, retry=None, project=name):
                calls = []
                class Client:
                    def get(self, url):
                        calls.append(url.rsplit("/", 1)[-1])
                        return original if len(calls) == 1 else retry
                result = runner["pypi_package"](Client(), project, day, day)
                return result, calls
            missing = (None, "http 404")
            result, calls = lookup(missing, (data, None))
            self.assertEqual(calls, [name, canonical])
            self.assertEqual(result["name"], name)
            self.assertTrue(result["source_url"].endswith("/" + canonical))
            self.assertEqual((result["downloads_30d"], result["downloads_all_time"]), (3, 7))
            self.assertEqual(lookup((data, None))[1], [name])
            self.assertEqual(lookup((None, "http 429"))[1], [name])
            self.assertEqual(lookup(missing, project=canonical)[1], [canonical])
            for retry in (missing, (dict(data, id="other"), None)):
                self.assertIsNone(lookup(missing, retry)[0]["downloads_30d"])
            with self.assertRaises(ValueError):
                runner["measure_pypi"](None, [{"name": name}, {"name": canonical}], dt.datetime.now(dt.timezone.utc), 0)


if __name__ == "__main__":
    unittest.main()
