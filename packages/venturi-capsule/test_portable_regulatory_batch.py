import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import venturi_capsule as venturi


class PortableRegulatoryBatchTests(unittest.TestCase):
    def test_standalone_unmapped_batch_verifies_with_local_manifest(self):
        capsule = venturi.make_capsule("test", "fixture", "limit", {}, {}, {}, {},
                                       "UNMEASURED", [], "2026-11-29T00:00:00Z")
        with TemporaryDirectory() as folder:
            record = venturi.write_batch(folder, "unmapped", "test", [capsule], {},
                                         provision_map=(None, None), capture_for_run=None)
            self.assertIsNone(record["regulatory_context"]["frozen_normaliser_version"])
            self.assertIsNotNone(venturi.provision_files.load()[1])
            venturi.verify_batch(folder, check_signature=False)

    def test_receipt_retains_ordered_states_and_distinct_limits(self):
        capsules = [
            venturi.make_capsule("test", "a", "one", {}, {}, {}, {}, "UNMEASURED",
                                 ["No production measurement", "Fixture only"], "2026-11-29T00:00:00Z"),
            venturi.make_capsule("test", "b", "two", {}, {}, {}, {}, "VERIFIED",
                                 ["Fixture only"], "2026-11-29T00:00:00Z")
        ]
        ordered = sorted(capsules, key=lambda item: item["capsule_id"])
        expected_limits = list(dict.fromkeys(limit for item in ordered for limit in item["limitations"]))
        verifier = Path(__file__).resolve().parents[1] / "evidence-fabric" / "portable_skill_verify.py"
        with TemporaryDirectory() as folder:
            venturi.write_batch(folder, "unmapped", "test", capsules, {}, capture_for_run=None)
            receipt = json.loads(subprocess.check_output([sys.executable, str(verifier), "--artifact", folder]))
            self.assertEqual(receipt["verdict_state"], "STRUCTURE_VALID")
            self.assertEqual(receipt["preserved_states"], [item["measurement_state"] for item in ordered])
            self.assertEqual(receipt["preserved_limits"], expected_limits)


if __name__ == "__main__":
    unittest.main()
