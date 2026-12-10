"""Synthetic privacy controls; never commits or prints a third-party contact."""
import hashlib
import json
import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from derive_xrpscan_public import derive

def fixture(idx=63, extra=False):
    rows = [{"id":f"unit-{i}", "meta":{"token":{"desc":"ordinary description"}}}
            for i in range(100)]
    rows[idx]["meta"]["token"]["desc"] = "text " + "person.test" + "@" + "agency-x.eu" + " more text"
    if extra:
        rows[2]["issuer"] = "another.test" + "@" + "agency-x.eu"
    return (json.dumps(rows, sort_keys=True)+"\n").encode()

class Contract(unittest.TestCase):
    def test_actual_shape_redacts_description_and_leaves_source_unchanged(self):
        raw=fixture(); before=bytes(raw)
        derived, audit=derive(raw,hashlib.sha256(raw).hexdigest())
        self.assertEqual(raw,before)
        self.assertEqual(audit["redaction_count"],1)
        self.assertEqual(audit["redaction_locations"][0]["json_pointer"],"/63/meta/token/desc")
        self.assertIn("[contact redacted]",json.loads(derived)[63]["meta"]["token"]["desc"])
        self.assertNotIn(b"person.test",derived)
        self.assertFalse(audit["release_gate_approval_granted"])
    def test_same_source_sensitive_value_different_row_position(self):
        raw=fixture(70); derived, audit=derive(raw,hashlib.sha256(raw).hexdigest())
        self.assertEqual(audit["redaction_locations"][0]["row_index"],70)
        self.assertEqual(len(json.loads(derived)),100)
    def test_wrong_sha_fails_closed(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_SHA256_NOT_PINNED"):
            derive(fixture(),"0"*64)
    def test_malformed_or_partial_source_fails_closed(self):
        raw=b'{}'
        with self.assertRaisesRegex(ValueError,"SOURCE_ROW_ROSTER_CHANGED"):
            derive(raw,hashlib.sha256(raw).hexdigest())
    def test_email_outside_permitted_token_description_fails_closed(self):
        raw=fixture(extra=True)
        with self.assertRaisesRegex(ValueError,"PRIVACY_SOURCE_STILL_HAS_OUTSIDE_ADDRESS"):
            derive(raw,hashlib.sha256(raw).hexdigest())
    def test_no_contact_means_no_claimed_redaction(self):
        rows=[{"meta":{"token":{"desc":"no contact"}}} for _ in range(100)]
        raw=json.dumps(rows).encode()
        with self.assertRaisesRegex(ValueError,"NO_CONTACT_CHANGE_TO_AUDIT"):
            derive(raw,hashlib.sha256(raw).hexdigest())
    def test_extra_row_count_fails_closed(self):
        rows=json.loads(fixture());rows.append({})
        raw=json.dumps(rows).encode()
        with self.assertRaisesRegex(ValueError,"SOURCE_ROW_ROSTER_CHANGED"):
            derive(raw,hashlib.sha256(raw).hexdigest())
    def test_unexpected_binary_nul_refused(self):
        raw=fixture()+b"\\x00"
        with self.assertRaisesRegex(ValueError,"UNQUALIFIED_SOURCE_FORMAT"):
            derive(raw,hashlib.sha256(raw).hexdigest())

if __name__ == "__main__":
    unittest.main()
