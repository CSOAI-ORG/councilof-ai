import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from score import compare, read_data, seal, verify


class PilotScoreTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.expected = json.loads(Path(__file__).with_name("example-expected.json").read_text())
        self.observed = json.loads(Path(__file__).with_name("example-observed.json").read_text())

    def check_result(self, ref, out):
        docs = []
        for obj in [ref, out]:
            role = obj["role"]
            path = self.folder / (role + ".json")
            opening = self.folder / (role + ".opening")
            path.write_text(json.dumps(obj))
            commitment = seal(role, path, opening)
            docs.append(verify(role, path, opening, commitment))
        return compare(*docs)

    def test_asymmetric_errors_and_denominator(self):
        result = self.check_result(self.expected, self.observed)
        self.assertEqual((result["exact_agreements"], result["observed_cases"], result["expected_cases"]), (15,19,20))
        self.assertEqual([result[k] for k in ("false_allows", "unnecessary_holds", "unnecessary_referrals", "missing_observations")], [2,1,1,1])
        self.assertEqual(sum(sum(row.values()) for row in result["matrix_expected_by_observed"].values()), 20)

    def test_no_observations(self):
        self.observed["cases"] = {}
        result = self.check_result(self.expected, self.observed)
        self.assertEqual((result["missing_observations"], result["exact_agreements"]), (20, 0))

    def test_byte_change_rejected(self):
        path = self.folder / "expected.json"
        path.write_text(json.dumps(self.expected))
        opening = self.folder / "nonce"
        frozen = seal("expectations", path, opening)
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "commitment"):
            verify("expectations", path, opening, frozen)

    def test_existing_opening_is_preserved(self):
        path = self.folder / "expected.json"
        path.write_text(json.dumps(self.expected))
        opening = self.folder / "nonce"
        first = seal("expectations", path, opening)
        with self.assertRaises(FileExistsError):
            seal("expectations", path, opening)
        self.assertEqual(verify("expectations", path, opening, first), self.expected)

    def test_unknown_case(self):
        self.observed["cases"]["other"] = "HOLD"
        with self.assertRaisesRegex(ValueError, "outside"):
            self.check_result(self.expected, self.observed)

    def test_short_reference(self):
        self.expected["cases"].pop("C20")
        with self.assertRaisesRegex(ValueError, "twenty"):
            self.check_result(self.expected, self.observed)

    def test_different_study(self):
        self.observed["study_id"] = "another-study"
        with self.assertRaisesRegex(ValueError, "study identifiers"):
            self.check_result(self.expected, self.observed)

    def test_invalid_label(self):
        self.observed["cases"]["C01"] = "CERTIFIED"
        with self.assertRaisesRegex(ValueError, "decision"):
            self.check_result(self.expected, self.observed)

    def test_duplicate_key(self):
        path = self.folder / "duplicate.json"
        path.write_text('{"role":"observations","study_id":"test","cases":{"C01":"HOLD","C01":"ALLOW"}}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            read_data(path, "observations")

    def test_role_mixup(self):
        path = self.folder / "wrong.json"
        path.write_text(json.dumps(self.expected))
        with self.assertRaisesRegex(ValueError, "role mismatch"):
            read_data(path, "observations")
