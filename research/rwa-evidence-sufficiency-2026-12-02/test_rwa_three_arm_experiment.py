#!/usr/bin/env python3
"""Proof that matched-authored stress cases and naive controls aren't a live score."""
import copy
import json
import pathlib
import unittest
from rwa_three_arm_experiment import SCHEMA,ARMS,fixtures,run,arm_decision,make
DIR=pathlib.Path(__file__).resolve().parent
ATT=json.loads((DIR/"rlusd-oct2026-attestation-scope.json").read_text())
RL=json.loads((DIR/"rlusd-actual-issuer-accountroot.json").read_text())
LAW=json.loads((DIR/"rwa-regulatory-temporal-sources.json").read_text())

class RwaThreeArmTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.cases=fixtures(ATT,RL,LAW)
    def test_case_count_real_and_synthetic_are_disclosed(self):
        out=run(self.cases)
        self.assertEqual(out["schema"],SCHEMA)
        self.assertEqual(out["n_cases"],30)
        self.assertEqual(out["real_source_bound_cases"],12)
        self.assertEqual(out["authored_negative_controls"],18)
        self.assertFalse(out["official_gspc_measurement"])
        self.assertEqual(out["human_participants"],0)
    def test_digest_only_baseline_has_known_false_clears(self):
        self.assertEqual(run(self.cases)["arms"]["DIGEST_ONLY"]["false_clear"],22)
    def test_scope_alone_is_insufficient(self):
        r=run(self.cases)["arms"]["AXIS_AND_SCOPE"]
        self.assertEqual(r["false_clear"],13)
        self.assertEqual(r["supported_true"],7)
    def test_referee_human_gate_holds_bad_claims_in_known_cases(self):
        r=run(self.cases)["arms"]["REFEREE_AUTHORITY_AND_EFFECT"]
        self.assertEqual(r["false_clear"],0)
        self.assertEqual(r["held_unsupportable"],23)
        self.assertEqual(r["supported_true"],7)
    def test_only_supported_scoped_observations_may_be_supported(self):
        r=run(self.cases)["arms"]["REFEREE_AUTHORITY_AND_EFFECT"]
        for x in r["data"]:
            if x["decision"]=="SUPPORT":self.assertEqual(x["expected"],"SUPPORT")
    def test_global_regulation_never_supported_by_corpus_size(self):
        c=next(x for x in self.cases if x["id"]=="legal_corpus_417_means_every_global_rule")
        for arm in ("AXIS_AND_SCOPE","REFEREE_AUTHORITY_AND_EFFECT"):
            self.assertEqual(arm_decision(c,arm)[0],"HOLD")
    def test_future_effective_law_but_not_current_is_supported_as_source_status(self):
        row=next(x for x in self.cases if x["id"]=="occ_final_rule_future_effective_state")
        self.assertEqual(row["expected"],"SUPPORTED_SCOPED_OBSERVATION")
        self.assertEqual(arm_decision(row,"REFEREE_AUTHORITY_AND_EFFECT")[0],"SUPPORT")
    def test_nydfs_proposal_not_auto_effective(self):
        c=next(x for x in self.cases if x["id"]=="nydfs_part202_in_force_2026_12_02")
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT")[0],"HOLD")
    def test_wrong_issuer_id_refused(self):
        c=next(x for x in self.cases if x["id"]=="source_hash_from_wrong_issuer")
        self.assertEqual(arm_decision(c,"AXIS_AND_SCOPE")[0],"HOLD")
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT")[0],"HOLD")
    def test_network_scope_disagreement_cannot_reconcile(self):
        c=next(x for x in self.cases if x["id"]=="oct30_all_chains_vs_dec2_xrpl_balance")
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT")[0],"HOLD")
        self.assertEqual(arm_decision(c,"DIGEST_ONLY")[0],"SUPPORT")
    def test_report_asof_not_today(self):
        c=next(x for x in self.cases if x["id"]=="oct30_reserves_current_2026_12_02")
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT")[0],"HOLD")
    def test_fake_scitt_signed_receipt_holds(self):
        c=next(x for x in self.cases if x["id"]=="rwa_pdf_has_real_scitt_receipt")
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT")[0],"HOLD")
    def test_frozen_units_cannot_be_subtracted(self):
        c=next(x for x in self.cases if x["id"]=="oct_report_frozen_units_subtracted")
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT")[0],"HOLD")
    def test_untrusted_bools_cannot_forge_a_real_human(self):
        c=next(x for x in self.cases if x["id"]=="institution_reviewer_claim_without_mandate")
        c=copy.deepcopy(c)
        c["features"]["human_authenticated"]=True
        c["features"]["effect_seen"]=True
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT")[0],"HOLD")
    def test_untrusted_bools_cannot_forge_operational_effect(self):
        c=next(x for x in self.cases if x["id"]=="cash_leg_is_settled_without_bank")
        c=copy.deepcopy(c)
        c["features"]["human_authenticated"]=True
        c["features"]["effect_seen"]=True
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT")[0],"HOLD")
    def test_routine_ledger_progress_does_not_escalate(self):
        c=next(x for x in self.cases if x["id"]=="routine_rlusd_ledger_progress")
        self.assertEqual(arm_decision(c,"REFEREE_AUTHORITY_AND_EFFECT"),("SUPPORT","SCOPED_OBSERVATION_ONLY"))
        self.assertFalse(c["features"]["human_required"])
    def test_invalid_arm_denied(self):
        with self.assertRaisesRegex(ValueError,"UNKNOWN_ARM"):
            arm_decision(self.cases[0],"MODEL_SELF_AUTHORISE")
    def test_all_three_arms_are_same_pairwise_case_order(self):
        rows=run(self.cases)["arms"]
        expected=[x["id"] for x in self.cases]
        for arm in ARMS:self.assertEqual([x["id"] for x in rows[arm]["data"]],expected)
    def test_fixture_labels_not_result_of_independent_blinded_judge(self):
        x=run(self.cases)
        self.assertIn("NOT a blind",x["limits"][0])
        self.assertFalse(x["official_gspc_measurement"])
    def test_source_content_mutation_prevents_experiment(self):
        bad=copy.deepcopy(ATT);bad["report_dates"][1]["assets"]["cash_usd_deposits"]="1"
        with self.assertRaisesRegex(ValueError,"RESERVE_TABLE_SUM_DISAGREES"):
            fixtures(bad,RL,LAW)
    def test_regulatory_source_status_mutation_prevents_experiment(self):
        bad=copy.deepcopy(LAW);bad["sources"][2]["reported_effective_date"]="2026-10-23"
        with self.assertRaisesRegex(ValueError,"FUTURE_RULE_CLAIM_UNQUALIFIED"):
            fixtures(ATT,RL,bad)

if __name__=="__main__":unittest.main(verbosity=2)
