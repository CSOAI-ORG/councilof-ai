#!/usr/bin/env python3
"""Synthetic negative controls for the public academic source-replay handoff."""
import copy
import hashlib
import json
import unittest
from quest_receiver import (
    SCHEMA, sha256, canonical, evaluate, submission_for, pin_source
)

RAW = b"<OfficialSource id='demonstration'>public source bytes</OfficialSource>"
def base_task():
    return {
        "schema": SCHEMA,
        "task_id": "test-quest-source-001",
        "subject_id": "test-public-document:no-real-conclusion",
        "subject_scope": "PUBLIC_SOURCE_REPLAY",
        "source": {
            "url": "https://www.legislation.gov.uk/ukpga/2018/12/section/1/data.xml",
            "sha256": sha256(RAW),
            "source_observed_at": "2026-11-30T06:10:00Z"
        },
        "gspc_axis": "continuity",
        "method": "SHA256_EXACT_SOURCE_READBACK",
        "rights_scope": "PUBLIC_RESEARCH_NO_REDISTRIBUTION",
        "regulatory_context": {"mode": "NO_LEGAL_CLAIM"}
    }

class AcademicQuestReceiverTest(unittest.TestCase):
    def setUp(self):
        self.task = base_task()
        self.source = RAW
        self.submission = submission_for(self.task, self.source)

    def judge(self, change_task=None, change_submission=None, source=RAW):
        t=copy.deepcopy(self.task); s=copy.deepcopy(self.submission)
        if change_task: change_task(t)
        if change_submission: change_submission(s)
        return evaluate(t, source, s)

    def test_source_match_is_not_authority(self):
        r=self.judge()
        self.assertEqual(r["state"], "REPRODUCED_SOURCE_ONLY")
        self.assertFalse(any(r[key] for key in (
            "authenticated_human", "operational_authority",
            "legal_applicability_established", "compliance_certified",
            "institution_accepted", "council_signed", "measurement_admission"
        )))

    def test_changed_source_requires_correction(self):
        self.assertEqual(self.judge(source=RAW+b"edited")["state"], "HOLD_CHANGED_SOURCE_CORRECTION_NEEDED")

    def test_missing_source_stays_hold(self):
        self.assertEqual(self.judge(source=None)["state"], "HOLD_SOURCE_UNAVAILABLE")

    def test_wrong_observation(self):
        r=self.judge(change_submission=lambda s:s.update(observed_sha256="0"*64))
        self.assertEqual(r["state"], "REJECT_WRONG_OBSERVATION")

    def test_wrong_task_reject(self):
        r=self.judge(change_submission=lambda s:s.update(task_sha256="1"*64))
        self.assertEqual(r["state"], "REJECT_WRONG_TASK_BINDING")

    def test_tampered_task_preserved(self):
        r=self.judge(change_task=lambda t:t.update(subject_id="another-asset"))
        self.assertEqual(r["state"], "REJECT_WRONG_TASK_BINDING")

    def test_approval_claim_refused(self):
        r=self.judge(change_submission=lambda s:s.update(claims_execution_approval=True))
        self.assertEqual(r["state"], "REJECT_UNSUPPORTED_AUTHORITY_CLAIM")

    def test_certification_claim_refused(self):
        r=self.judge(change_submission=lambda s:s.update(claims_accredited_certification=True))
        self.assertEqual(r["state"], "REJECT_UNSUPPORTED_CERTIFICATION_CLAIM")

    def test_credential_badge_never_grants_authority(self):
        r=self.judge(change_submission=lambda s:s.update(badge="ORB-V",reviewer_role="institutional"))
        self.assertEqual(r["state"], "REPRODUCED_SOURCE_ONLY")
        self.assertFalse(r["authenticated_human"])

    def test_claimed_transaction_scope_refused(self):
        for scope in ("TOKEN_OWNERSHIP", "FINANCIAL_SETTLEMENT", "LIVE_AGENT_EFFECT"):
            with self.subTest(scope=scope):
                t=copy.deepcopy(self.task);t["subject_scope"]=scope
                s=submission_for(t, RAW)
                r=evaluate(t, RAW, s)
                self.assertEqual(r["state"],"HOLD_INSTITUTIONAL_AUTHORITY")
                self.assertFalse(r["operational_authority"])

    def test_regulatory_as_of_version_not_automatically_applicable(self):
        t=copy.deepcopy(self.task)
        t["regulatory_context"]={
            "mode":"AS_OF_REVIEW_REQUIRED","jurisdiction":"UK",
            "instrument_id":"ukpga-2018-12","provision_id":"section-1",
            "claimed_effective_at":"2026-11-30",
            "edition_sha256":sha256(RAW)
        }
        r=evaluate(t,RAW,submission_for(t,RAW))
        self.assertEqual(r["state"],"HOLD_QUALIFIED_LEGAL_REVIEW")
        self.assertFalse(r["legal_applicability_established"])

    def test_missing_legal_version_cannot_green(self):
        t=copy.deepcopy(self.task)
        t["regulatory_context"]={"mode":"AS_OF_REVIEW_REQUIRED","jurisdiction":"UK"}
        r=evaluate(t,RAW,submission_for(t,RAW))
        self.assertEqual(r["state"],"HOLD_REGULATORY_VERSION_UNQUALIFIED")

    def test_unsupported_regulatory_mode_cannot_green(self):
        t=copy.deepcopy(self.task)
        t["regulatory_context"]={"mode":"ALL_GLOBAL_COMPLIANT"}
        r=evaluate(t,RAW,submission_for(t,RAW))
        self.assertEqual(r["state"],"HOLD_UNSUPPORTED_REGULATORY_MODE")

    def test_missing_method_cannot_green(self):
        self.assertEqual(self.judge(change_task=lambda t:t.update(method="AI_SELF_ATTEST"))["state"],
                         "HOLD_UNQUALIFIED_METHOD")

    def test_unmapped_axis_cannot_green(self):
        self.assertEqual(self.judge(change_task=lambda t:t.update(gspc_axis="imaginary"))["state"],
                         "HOLD_AXIS_APPLICABILITY")

    def test_missing_rights_cannot_green(self):
        self.assertEqual(self.judge(change_task=lambda t:t.update(rights_scope="UNKNOWN"))["state"],
                         "HOLD_SOURCE_RIGHTS")

    def test_wrong_domain_rejected(self):
        t=copy.deepcopy(self.task)
        t["source"]["url"]="https://localhost/private"
        self.assertEqual(evaluate(t,RAW,submission_for(t,RAW))["state"],
                         "REJECT_UNAPPROVED_SOURCE_HOST")

    def test_too_big_or_bad_shape_refused(self):
        self.assertEqual(self.judge(source=b"x"*2_000_001)["state"],"HOLD_SOURCE_TOO_LARGE")
        self.assertEqual(evaluate({},RAW,{} )["state"],"REJECT_INVALID_TASK")

    def test_missing_environment(self):
        self.assertEqual(self.judge(change_submission=lambda s:s.update(environment=""))["state"],
                         "HOLD_REPLAY_ENVIRONMENT_MISSING")

    def test_invalid_provenance(self):
        self.assertEqual(self.judge(change_submission=lambda s:s.update(provenance_kind="APPROVED"))["state"],
                         "HOLD_UNQUALIFIED_PROVENANCE")

    def test_disallow_unpinned_http(self):
        with self.assertRaises(ValueError):
            pin_source("http://www.legislation.gov.uk/")
        with self.assertRaises(ValueError):
            pin_source("https://127.0.0.1/")

    def test_two_identical_replays(self):
        self.assertEqual(self.judge(),self.judge())
        self.assertEqual(sha256(canonical(self.task)),sha256(canonical(json.loads(canonical(self.task)))))

if __name__=="__main__":
    unittest.main(verbosity=2)
