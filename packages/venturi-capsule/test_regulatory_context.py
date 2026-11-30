import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import venturi_capsule as v


class RegulatoryContextTests(unittest.TestCase):
    def test_batch_pins_comparison_by_capsule_and_detects_relabeling(self):
        _, manifest = v.provision_files.load()
        provision = "32024R1689:50"
        kind = "csoai.art50.marking-evidence/0.1"
        rows = [{"source": "route", "kind": kind, "provision_id": provision,
                 "provision_sha256": manifest["anchors"][provision], "relation": "PREDICATE"}]
        capsule = v.make_capsule(kind, "fixture", "marking", {}, {}, {}, {},
                                 "VERIFIED", [], "2026-11-29T00:00:00Z")
        capture = {"source_url": "https://publications.europa.eu/resource/celex/example",
                   "source_version": "example", "source_sha256": "b" * 64,
                   "fetched_at": "2026-11-29T00:00:00Z", "normaliser_version": "1.0.0",
                   "normalised_sha256": manifest["anchors"][provision]}
        with TemporaryDirectory() as folder:
            result = v.write_batch(folder, "fixture", kind, [capsule], {},
                                   provision_map=({"mappings": rows}, manifest),
                                   regulatory_captures={provision: capture}, capture_for_run=None)
            context = result["regulatory_context"]
            self.assertEqual(context["mapped_capsules"], 1)
            self.assertEqual(context["by_provision"][provision]["comparison"], "MATCHED_FROZEN_DIGEST_AT_CAPTURE")
            self.assertEqual(context["current_law_claim_state"], "REVIEW_REQUIRED")
            self.assertEqual(v.verify_batch(folder, check_signature=False)[0]["regulatory_context"],
                             "COVERAGE_AND_COMPARISONS_VERIFIED")
            verifier = Path(__file__).resolve().parents[1] / "evidence-fabric" / "portable_skill_verify.py"
            receipt = json.loads(subprocess.check_output([sys.executable, str(verifier), "--artifact", folder]))
            self.assertEqual(receipt["verdict_state"], "STRUCTURE_VALID")
            self.assertEqual(receipt["regulatory_observations"], context)
            context["by_provision"][provision]["comparison"] = "DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE"
            (Path(folder) / "record.json").write_text(json.dumps(result))
            with self.assertRaisesRegex(ValueError, "Regulatory context differs"):
                v.verify_batch(folder, check_signature=False)

    def test_unmapped_and_legacy_remain_distinct(self):
        capsule = v.make_capsule("local", "fixture", "test", {}, {}, {}, {},
                                 "VERIFIED", [], "2026-11-29T00:00:00Z")
        with TemporaryDirectory() as folder:
            result = v.write_batch(folder, "unmapped", "local", [capsule], {}, capture_for_run=None)
            self.assertEqual(result["regulatory_context"]["unmapped_capsules"], 1)
            self.assertEqual(result["regulatory_context"]["unmapped_state"], "PROVISION_MAPPING_UNESTABLISHED")
            for key in ('regulatory_context', 'charter_context', 'regulatory_snapshot', 'regulatory_screen'):
                result.pop(key)
            (Path(folder) / "record.json").write_text(json.dumps(result))
            self.assertEqual(v.verify_batch(folder, check_signature=False)[0]["regulatory_context"],
                             "LEGACY_CONTEXT_ABSENT")


if __name__ == "__main__":
    unittest.main()
