import copy
import json
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
import observe

class Observations(unittest.TestCase):
    def test_missing_revenue_is_unknown(self):
        result = observe.revenue_metrics({'status': 'UNAVAILABLE', 'data': None})
        self.assertIsNone(result['settled_usdc_atomic'])
        self.assertIsNone(result['distinct_nonlisted_payer_wallets_30d'])
        self.assertIsNone(result['five_nonlisted_wallets_30d_observed'])
        self.assertIsNone(result['organic_customer_independence'])

    def test_money_units_and_no_inferred_retention(self):
        row = {'status': 'OBSERVED', 'data': {'one_number': {'status': 'MEASURED', 'last_30d': 1, 'settlements': 8}, 'settled_usdc': {'status': 'MEASURED', 'count': 20000, 'excludes_self': True, 'unit': 'USDC atomic (6dp) on Base'}}}
        self.assertEqual(observe.revenue_metrics(row)['settled_usdc'], '0.02')
        self.assertIsNone(observe.revenue_metrics(row)['repeat_payers'])
        self.assertEqual(observe.revenue_metrics(row)['organic_customer_independence'], 'UNVERIFIED')
        self.assertIn('not proof', observe.revenue_metrics(row)['organic_customer_note'])
        row['data']['settled_usdc']['count'] = True
        self.assertIsNone(observe.revenue_metrics(row)['settled_usdc'])
        row['data']['settled_usdc']['count'] = 20000
        row['data']['settled_usdc']['excludes_self'] = False
        self.assertIsNone(observe.revenue_metrics(row)['settled_usdc'])

    def test_failure_preserves_last_good(self):
        first = {'status': 'OBSERVED', 'text_sha256': 'abc', 'observed_at': 'old'}
        state = observe.source_update(None, first)
        failed = observe.source_update(state, {'status': 'UNAVAILABLE', 'error': 'HTTP 503'})
        self.assertEqual(failed['last_good'], first)
        self.assertEqual(failed['latest_attempt']['status'], 'UNAVAILABLE')
        recovered = observe.source_update(failed, dict(first, text_sha256='def'))
        self.assertTrue(recovered['changed'])
        unchanged = observe.source_update(recovered, dict(first, text_sha256='def'))
        self.assertTrue(unchanged['changed'])
        failed_again = observe.source_update(unchanged, {'status': 'UNAVAILABLE'})
        self.assertTrue(failed_again['changed'])

    def test_source_failure_is_not_zero_growth(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            observe.write_json(state / 'latest.json', {'revenue': {'settled_usdc_atomic': 20000}})
            with patch('observe.fetch', return_value={'status': 'UNAVAILABLE', 'data': None, 'error': 'network'}):
                result = observe.run(state, {'period': {}, 'sources': [], 'events': []})
            self.assertIsNone(result['revenue_change_atomic_since_previous_observation'])
            self.assertIsNone(result['revenue']['settled_usdc'])
            self.assertTrue((state / 'DASHBOARD.md').exists())
            self.assertTrue(result['alerts'])

    def test_deadline_timezone_and_unspecified_time(self):
        event = {'deadline_at': '2026-09-15T21:59:00Z'}
        self.assertEqual(observe.deadline_state(event, datetime(2026, 9, 15, 22, tzinfo=timezone.utc)), 'PASSED')
        self.assertEqual(observe.deadline_state({'date': '2026-09-16'}, datetime(2026, 9, 16, 22, tzinfo=timezone.utc)), 'DUE_DATE_TODAY_TIME_UNSPECIFIED')


class RepeatWalletObservations(unittest.TestCase):
    def setUp(self):
        self.row = {'status': 'OBSERVED', 'data': {
            'schema': 'csoai.revenue/0.1',
            'one_number': {
                'id': 'distinct_nonself_payers', 'status': 'MEASURED',
                'all_time': 4, 'last_30d': 2, 'settlements': 8,
                'records_unreadable': 0, 'records_truncated': False,
                'repeat_nonself_payers': {
                    'all_time': 2, 'last_30d': 1,
                    'definition': 'Distinct non-self payer wallets with at least two different recorded transaction IDs for facilitator-confirmed, non-zero settlements. The 30-day count requires both settlements inside that window. A repeated wallet alone does not prove an independent customer.',
                },
            },
        }}

    def assert_unknown(self, row, reason):
        result = observe.revenue_metrics(row)
        self.assertIsNone(result['repeat_nonlisted_payer_wallets_all_time'])
        self.assertIsNone(result['repeat_nonlisted_payer_wallets_30d'])
        self.assertEqual(result['repeat_wallets_status'], 'UNMEASURED')
        self.assertIn(reason, result['repeat_wallets_reasons'])

    def test_qualified_source_metric_preserves_counts_definition_and_claim_limits(self):
        original = copy.deepcopy(self.row)
        result = observe.revenue_metrics(self.row)
        self.assertEqual(result['repeat_nonlisted_payer_wallets_all_time'], 2)
        self.assertEqual(result['repeat_nonlisted_payer_wallets_30d'], 1)
        self.assertEqual(result['repeat_wallets_status'], 'SOURCE_REPORTED')
        self.assertEqual(result['repeat_wallets_reasons'], [])
        self.assertEqual(result['repeat_wallets_definition'], self.row['data']['one_number']['repeat_nonself_payers']['definition'])
        for key in ('repeat_payers', 'arr', 'customer_retention', 'gross_margin'):
            self.assertIsNone(result[key])
        self.assertEqual(result['organic_customer_independence'], 'UNVERIFIED')
        self.assertEqual(self.row, original)

    def test_measured_zero_stays_zero_for_the_recorded_population(self):
        one = self.row['data']['one_number']
        one.update(all_time=0, last_30d=0, settlements=0)
        one['repeat_nonself_payers'].update(all_time=0, last_30d=0)
        result = observe.revenue_metrics(self.row)
        self.assertEqual(result['repeat_nonlisted_payer_wallets_all_time'], 0)
        self.assertEqual(result['repeat_nonlisted_payer_wallets_30d'], 0)
        self.assertIn('zero does not prove', result['repeat_wallets_note'])

    def test_missing_and_legacy_repeat_metric_remain_unknown(self):
        del self.row['data']['one_number']['repeat_nonself_payers']
        self.assert_unknown(self.row, 'REPEAT_COUNTS_INVALID_OR_MISSING')
        self.assert_unknown({'status': 'OBSERVED', 'data': {}}, 'REVENUE_SCHEMA_UNSUPPORTED')
        self.assert_unknown({'status': 'UNAVAILABLE', 'data': self.row['data']}, 'SOURCE_UNAVAILABLE')

    def test_schema_and_measurement_identity_must_be_qualified(self):
        for field, value, reason in (
                ('schema', 'csoai.revenue/9', 'REVENUE_SCHEMA_UNSUPPORTED'),
                ('error', 'read failed', 'REVENUE_SOURCE_ERROR')):
            with self.subTest(field=field):
                row = copy.deepcopy(self.row)
                row['data'][field] = value
                self.assert_unknown(row, reason)
        for field, value in (('status', 'UNMEASURED'), ('status', 'PARTIAL'), ('id', 'other')):
            with self.subTest(field=field, value=value):
                row = copy.deepcopy(self.row)
                row['data']['one_number'][field] = value
                self.assert_unknown(row, 'PAYER_METRIC_UNQUALIFIED')

    def test_missing_or_malformed_coverage_is_unknown(self):
        for value in (None, 0, 1, 'false', [], {}):
            with self.subTest(value=value):
                row = copy.deepcopy(self.row)
                row['data']['one_number']['records_truncated'] = value
                self.assert_unknown(row, 'RECORD_COVERAGE_UNKNOWN')
        del self.row['data']['one_number']['records_truncated']
        self.assert_unknown(self.row, 'RECORD_COVERAGE_UNKNOWN')

    def test_partial_populations_do_not_become_complete_repeat_counts(self):
        self.row['data']['one_number']['records_truncated'] = True
        self.assert_unknown(self.row, 'RECORDS_TRUNCATED')
        self.row['data']['one_number']['records_truncated'] = False
        self.row['data']['one_number']['records_unreadable'] = 1
        self.assert_unknown(self.row, 'RECORDS_UNREADABLE')

    def test_missing_or_malformed_readability_is_unknown(self):
        for value in (None, True, False, -1, '0', 0.0):
            with self.subTest(value=value):
                row = copy.deepcopy(self.row)
                row['data']['one_number']['records_unreadable'] = value
                self.assert_unknown(row, 'RECORD_READABILITY_UNKNOWN')

    def test_repeat_counts_require_nonnegative_integers(self):
        for key in ('all_time', 'last_30d'):
            for value in (None, True, False, -1, '1', 1.0, [], {}):
                with self.subTest(key=key, value=value):
                    row = copy.deepcopy(self.row)
                    row['data']['one_number']['repeat_nonself_payers'][key] = value
                    self.assert_unknown(row, 'REPEAT_COUNTS_INVALID_OR_MISSING')

    def test_missing_definition_and_malformed_objects_fail_closed(self):
        for value in (None, '', ' ', 1, {}):
            with self.subTest(definition=value):
                row = copy.deepcopy(self.row)
                row['data']['one_number']['repeat_nonself_payers']['definition'] = value
                self.assert_unknown(row, 'REPEAT_DEFINITION_MISSING')
        for key in ('one_number', 'settled_usdc'):
            for value in ('invalid', [1]):
                with self.subTest(key=key, value=value):
                    row = copy.deepcopy(self.row)
                    row['data'][key] = value
                    result = observe.revenue_metrics(row)
                    if key == 'one_number':
                        self.assertIsNone(result['repeat_nonlisted_payer_wallets_all_time'])
                    else:
                        self.assertEqual(result['repeat_nonlisted_payer_wallets_all_time'], 2)

    def test_inconsistent_repeat_and_payer_totals_fail_closed(self):
        for repeat_all, repeat_recent in ((5, 1), (1, 2), (3, 3)):
            with self.subTest(all_time=repeat_all, last_30d=repeat_recent):
                row = copy.deepcopy(self.row)
                row['data']['one_number']['repeat_nonself_payers'].update(all_time=repeat_all, last_30d=repeat_recent)
                self.assert_unknown(row, 'REPEAT_COUNTS_INCONSISTENT')
        for key, value in (('all_time', None), ('last_30d', True), ('settlements', -1)):
            with self.subTest(key=key, value=value):
                row = copy.deepcopy(self.row)
                row['data']['one_number'][key] = value
                self.assert_unknown(row, 'PAYER_COUNTS_INVALID_OR_MISSING')
        self.row['data']['one_number'].update(all_time=3, last_30d=2, settlements=3)
        self.assert_unknown(self.row, 'REPEAT_COUNTS_INCONSISTENT')
        # Four distinct wallets plus two repeats require at least six settlements.
        # This passes the weaker max(distinct, 2 * repeats) bound and must be held.
        self.row['data']['one_number'].update(all_time=4, last_30d=2, settlements=4)
        self.assert_unknown(self.row, 'REPEAT_COUNTS_INCONSISTENT')

    def test_duplicate_settlement_totals_cannot_create_repeat_wallets(self):
        one = self.row['data']['one_number']
        one.update(all_time=1, last_30d=1, settlements=99)
        # The producer's transaction-ID deduplication remains authoritative.
        one['repeat_nonself_payers'].update(all_time=0, last_30d=0)
        result = observe.revenue_metrics(self.row)
        self.assertEqual(result['repeat_nonlisted_payer_wallets_all_time'], 0)
        self.assertEqual(result['repeat_nonlisted_payer_wallets_30d'], 0)

    def test_repeat_readback_reuses_canonical_counts_and_renders_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            def fetch(url):
                return self.row if url == observe.ENDPOINTS['revenue'] else {'status': 'OBSERVED', 'data': {}}
            with patch('observe.fetch', side_effect=fetch):
                first = observe.run(state, {'period': {}, 'sources': [], 'events': []})
                second = observe.run(state, {'period': {}, 'sources': [], 'events': []})
            self.assertEqual(first['revenue'], second['revenue'])
            dashboard = (state / 'DASHBOARD.md').read_text()
            self.assertIn('Reported repeat non-listed payer wallets, all recorded time: 2', dashboard)
            self.assertIn('Reported repeat non-listed payer wallets, 30 days: 1', dashboard)
            self.assertIn('Repeat wallet measurement: SOURCE_REPORTED', dashboard)
            self.assertIn('Repeat buyers, ARR, retention and gross margin: unmeasured.', dashboard)
            self.assertIn('zero does not prove', dashboard)

    def test_unqualified_metric_reaches_dashboard_and_measurement_alerts(self):
        self.row['data']['one_number']['records_truncated'] = True
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            with patch('observe.fetch', return_value=self.row):
                result = observe.run(state, {'period': {}, 'sources': [], 'events': []})
            alert = next(item for item in result['alerts'] if item['id'] == 'revenue:repeat-wallets-unmeasured')
            self.assertIn('RECORDS_TRUNCATED', alert['detail'])
            dashboard = (state / 'DASHBOARD.md').read_text()
            self.assertIn('Reported repeat non-listed payer wallets, 30 days: None', dashboard)
            self.assertIn('RECORDS_TRUNCATED', dashboard)

if __name__ == '__main__':
    unittest.main()

class CronSafety(unittest.TestCase):
    def test_preserve_unrelated_and_idempotent(self):
        import install
        before = 'HOME=/root\n0 7 * * * /bin/bash /old/revenue.sh\n*/2 * * * * /worker/watchdog.sh\n0 6 * * * /bin/bash /keep.sh\n'
        rendered = install.render_cron(before, 'observer', ['/bin/bash /old/revenue.sh'], '/worker/watchdog.sh')
        self.assertIn('0 6 * * * /bin/bash /keep.sh\n', rendered)
        self.assertIn('# retired by CSOAI observer: 0 7', rendered)
        self.assertIn('OLLAMA_MODELS=/workspace/ollama-models /worker/watchdog.sh', rendered)
        self.assertEqual(install.render_cron(rendered, 'observer', ['/bin/bash /old/revenue.sh'], '/worker/watchdog.sh'), rendered)

class IndexFailures(unittest.TestCase):
    def test_incomplete_read_keeps_historical_result_not_current_absence(self):
        import indexes
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            good = {'observed_at': '2026-09-11T00:00:00Z', 'indexes': [{'ours': ['example']}]}
            observe.write_json(state / ('indexes' + observe.index_selection_suffix(['PayAI']) + '.json'), {'status': 'OBSERVED', 'last_good': good})
            with patch('sys.argv', ['indexes.py', '--state', directory, '--now']), patch('indexes.subprocess.run', return_value=subprocess.CompletedProcess([], 2, '', 'incomplete population')):
                indexes.main()
            latest = json.loads((state / ('indexes' + observe.index_selection_suffix(['PayAI']) + '.json')).read_text())
            self.assertEqual(latest['status'], 'UNAVAILABLE')
            self.assertEqual(latest['last_good'], good)
            self.assertIn('incomplete', latest['error'])
