from copy import deepcopy
from pathlib import Path
from unittest import TestCase
import measurement_scope as scope


class ScopeTest(TestCase):
    def test_complete_denominator_and_age_at_use(self):
        r = scope.read_report()
        ts = '2099-01-01T00:00:00+00:00'
        actual = scope.screen(r, ts)
        self.assertEqual(417, sum(actual['counts'].values()))
        self.assertEqual('UNESTABLISHED', actual['worldwide_coverage'])
        self.assertEqual(0, actual['observed_within_target'])
        self.assertEqual('SNAPSHOT_UNAVAILABLE', scope.screen(None, ts)['state'])
        removed = deepcopy(r)
        removed['by_provision'].pop('32024R1689:50')
        with self.assertRaisesRegex(ValueError, 'denominator'):
            scope.screen(removed, ts)
        with self.assertRaisesRegex(ValueError, 'Missing required'):
            scope.validate_record({}, required=True)
        with self.assertRaisesRegex(ValueError, 'postdates'):
            scope.screen(r, '2000-01-01T00:00:00Z')

    def test_reject_unsubstantiated_wider_coverage(self):
        r = scope.read_report()
        r['global_spine']['worldwide_completeness'] = 'COMPLETE'
        with self.assertRaisesRegex(ValueError, 'coverage claim'):
            scope.screen(r, r['observed_at'])
