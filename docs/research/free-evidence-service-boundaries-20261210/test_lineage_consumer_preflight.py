"""Synthetic negative controls for the non-authoritative AIBOM preflight."""
import copy
import json
import unittest
from lineage_consumer_preflight import preflight

SUBJECT = "a" * 64
MODEL = "example/x"


def sample():
    return {
        "components": [{
            "type": "machine-learning-model", "name": MODEL,
            "hashes": [{"alg": "SHA-256", "content": SUBJECT}],
            "properties": [
                {"name": "k8s-aibom:security:signing:status", "value": "verified"},
                {"name": "k8s-aibom:lineage:record", "value": "synthetic-01"},
                {"name": "k8s-aibom:lineage:binding", "value": "digest"},
                {"name": "k8s-aibom:lineage:subject", "value": "sha256:" + SUBJECT},
                {"name": "k8s-aibom:lineage:issuer:status", "value": "verified"},
                {"name": "k8s-aibom:lineage:outcome", "value": "satisfied"},
            ],
        }],
    }


def prop(doc, name):
    return next(x for x in doc["components"][0]["properties"] if x["name"] == name)


class TestPreflight(unittest.TestCase):
    def check(self, doc, expected):
        self.assertEqual(preflight(doc, MODEL), expected)

    def test_normal_declaration_is_not_an_approval(self):
        self.check(sample(), "DECLARATIONS_UNAMBIGUOUS_BUT_UNVERIFIED")

    def test_never_says_pass(self):
        self.assertNotEqual(preflight(sample(), MODEL), "pass")

    def test_inconclusive_stays_unverified(self):
        d = sample()
        prop(d, "k8s-aibom:lineage:outcome")["value"] = "inconclusive"
        self.check(d, "DECLARATIONS_UNAMBIGUOUS_BUT_UNVERIFIED")

    def test_contradicted_is_not_coerced(self):
        d = sample()
        prop(d, "k8s-aibom:lineage:outcome")["value"] = "contradicted"
        self.check(d, "DECLARATIONS_UNAMBIGUOUS_BUT_UNVERIFIED")

    def test_duplicate_issuer_status(self):
        d = sample()
        d["components"][0]["properties"].append({"name": "k8s-aibom:lineage:issuer:status", "value": "unverified"})
        self.check(d, "HOLD_DUPLICATE_CRITICAL_PROPERTY")

    def test_duplicate_outcome(self):
        d = sample()
        d["components"][0]["properties"].append({"name": "k8s-aibom:lineage:outcome", "value": "contradicted"})
        self.check(d, "HOLD_DUPLICATE_CRITICAL_PROPERTY")

    def test_duplicate_signing_status(self):
        d = sample()
        d["components"][0]["properties"].append({"name": "k8s-aibom:security:signing:status", "value": "claimed"})
        self.check(d, "HOLD_DUPLICATE_CRITICAL_PROPERTY")

    def test_duplicate_model(self):
        d = sample()
        d["components"].append(copy.deepcopy(d["components"][0]))
        self.check(d, "HOLD_AMBIGUOUS_MODEL_SELECTION")

    def test_wrong_model_name(self):
        self.check(sample(), "DECLARATIONS_UNAMBIGUOUS_BUT_UNVERIFIED")
        self.assertEqual(preflight(sample(), "other"), "HOLD_AMBIGUOUS_MODEL_SELECTION")

    def test_missing_property(self):
        d = sample()
        d["components"][0]["properties"].pop()
        self.check(d, "HOLD_MISSING_DECLARATION")

    def test_unknown_outcome(self):
        d = sample()
        prop(d, "k8s-aibom:lineage:outcome")["value"] = "unknown"
        self.check(d, "HOLD_UNKNOWN_OUTCOME")

    def test_unverified_issuer_claim(self):
        d = sample()
        prop(d, "k8s-aibom:lineage:issuer:status")["value"] = "unverified"
        self.check(d, "HOLD_ISSUER_NOT_DECLARED_VERIFIED")

    def test_unsigned_model_claim(self):
        d = sample()
        prop(d, "k8s-aibom:security:signing:status")["value"] = "claimed"
        self.check(d, "HOLD_MODEL_NOT_DECLARED_VERIFIED")

    def test_subject_mismatch(self):
        d = sample()
        prop(d, "k8s-aibom:lineage:subject")["value"] = "sha256:" + "b"*64
        self.check(d, "HOLD_SUBJECT_DIGEST_MISMATCH")

    def test_invalid_sha_length(self):
        d = sample()
        d["components"][0]["hashes"][0]["content"] = "bad"
        self.check(d, "HOLD_AMBIGUOUS_OR_INVALID_SHA256")

    def test_duplicate_sha(self):
        d = sample()
        d["components"][0]["hashes"].append(copy.deepcopy(d["components"][0]["hashes"][0]))
        self.check(d, "HOLD_AMBIGUOUS_OR_INVALID_SHA256")

    def test_nonlist_hash_collection_holds(self):
        d = sample()
        d["components"][0]["hashes"] = {"alg": "SHA-256", "content": SUBJECT}
        self.check(d, "HOLD_AMBIGUOUS_OR_INVALID_SHA256")

    def test_missing_binding(self):
        d = sample()
        prop(d, "k8s-aibom:lineage:binding")["value"] = "name"
        self.check(d, "HOLD_NO_DIGEST_BINDING")

    def test_malformed_json(self):
        self.assertEqual(preflight("{", MODEL), "HOLD_MALFORMED_JSON")

    def test_duplicate_raw_json_key(self):
        self.assertEqual(preflight('{"components":[],"components":[]}', MODEL), "HOLD_DUPLICATE_JSON_KEY")

    def test_missing_components(self):
        self.check({}, "HOLD_MALFORMED_DOCUMENT")

    def test_malformed_property(self):
        d = sample()
        d["components"][0]["properties"].append(123)
        self.check(d, "HOLD_MALFORMED_PROPERTIES")


if __name__ == "__main__":
    unittest.main()
