import copy, json, pathlib, unittest
from groq_summary_observation import qualify_summary_metadata as qualify
from gspc_daily_freshness import report, ROSTER, MODELS, FACTS

RAW=json.loads(pathlib.Path(__file__).with_name('groq_summary_observation_fixture.json').read_text())
class SummaryControls(unittest.TestCase):
 def test_01_actual_aggregate(self):
  x=qualify(RAW);a=x['aggregate_counts']
  self.assertEqual(x['observed_lane_count'],6);self.assertEqual(x['planned_lane_count'],6)
  self.assertEqual(a,dict(panel_planned=320,recorded_attempt_rows=320,missing_panel_rows=0,transport_error_rows=235,unparsed_nontransport_rows=0,parsed_label_rows=85,correct_label_rows=49))
  self.assertEqual(x['row_qualification'],'HOLD');self.assertEqual(x['board_promotion'],'NONE')
 def test_02_governance_denominator(self):
  x=qualify(RAW)['pulse_aggregate_for_existing_review'];self.assertEqual(x['governance'][0]['legacy_n_graded'],120);self.assertEqual(x['governance'][0]['parsed_label_rows'],81);self.assertEqual(x['continuity'][0]['legacy_n_graded'],2)
 def test_03_missing_summary_not_unrun(self):
  d=copy.deepcopy(RAW);d['summaries']=[r for r in d['summaries'] if r['lane']!='safety'];x=qualify(d)
  self.assertEqual(x['missing_summary_lanes'],[{'lane':'safety','state':'UNRUN_OR_ARTIFACT_MISSING_UNCHECKABLE','attempts':None}])
 def test_04_duplicate(self):
  d=copy.deepcopy(RAW);d['summaries'].append(d['summaries'][0]);self.assertRaises(ValueError,qualify,d)
 def test_05_wrong_denominator(self):
  d=copy.deepcopy(RAW);s=next(s for s in d['summaries'] if s['lane']=='governance');next(iter(s['providers'].values()))['n_graded']=20;self.assertRaises(ValueError,qualify,d)
 def test_06_transport_count_inconsistent(self):
  d=copy.deepcopy(RAW);r=next(iter(d['summaries'][0]['providers'].values()));r['transport_errors']=r['unparsed']+1;self.assertRaises(ValueError,qualify,d)
 def test_07_bool_not_int(self):
  d=copy.deepcopy(RAW);next(iter(d['summaries'][0]['providers'].values()))['n']=True;self.assertRaises(ValueError,qualify,d)
 def test_08_wrong_comparability(self):
  d=copy.deepcopy(RAW);d['summaries'][0]['comparable_to_board']=True;self.assertRaises(ValueError,qualify,d)
 def test_09_plan_changed(self):
  d=copy.deepcopy(RAW);d['plan']['planned_lane_names'].remove('safety');self.assertRaises(ValueError,qualify,d)
 def test_10_provider_missing(self):
  d=copy.deepcopy(RAW);d['summaries'][0]['providers'].popitem();self.assertRaises(ValueError,qualify,d)
 def test_11_nontransport_and_missing_distinct(self):
  d=copy.deepcopy(RAW);r=next(iter(d['summaries'][0]['providers'].values()));r.update(n=20,unparsed=5,transport_errors=3,correct=10,n_graded=20,parse_rate=.75,status='LIVE')
  x=qualify(d);a=x['pulse_aggregate_for_existing_review']['governance'][0]['provider_details'];detail=next(iter(a.values()))
  self.assertEqual((detail['missing_panel_rows'],detail['transport_error_rows'],detail['unparsed_nontransport_rows'],detail['parsed_label_rows']),(10,3,2,15))
 def test_12_existing_report_no_promotion(self):
  # Constructed synthetic board projection only, never a true current GSPC board.
  s={'source':'SYNTHETIC_BOARD_ONLY','fetched_at':'2027-01-01T00:00:00Z','as_of_day':'2027-01-01','board_max_age_policy':'TEST','axes':[
   {'axis':v,'kind':'model-comparison' if v in MODELS else 'deterministic-facts' if v in FACTS else 'measured-subject','evidence_date':'2027-01-01','precision':'EXACT','age_days':0,'n':None,'status':'SYNTHETIC','separation':None} for v in sorted(ROSTER)]}
  x=report(s,qualify(RAW)['pulse_aggregate_for_existing_review'])
  self.assertEqual(x['counts']['axes'],34);self.assertEqual(x['counts']['pulse_observed'],6);self.assertEqual(x['counts']['verified_today'],0)
  self.assertTrue(all(r['last_independently_valid_measurement_date'] is None for r in x['axes']))
if __name__=='__main__': unittest.main(verbosity=2)
