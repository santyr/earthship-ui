from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import household_recovery_capacity as capacity

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'openhab/scripts'))
import household_job_pool as pool
from household_job_budget import AdmissionDeferred, MiB


class HandoffCapacity(unittest.TestCase):
    def setUp(self):
        self.parent = 'earthship-job-' + 'a' * 32 + '.service'
        self.jobs = {}
        self.snapshot = dict(pool_limit_bytes=6144 * MiB, pool_used_bytes=0, jobs=self.jobs)
        self.health = self.mock('check_host_pressure')
        self.available = self.mock('available_memory', 5120 * MiB)
        self.read = self.mock('read_pool', self.snapshot)

    def mock(self, name, result=None):
        p = patch.object(pool, name, return_value=result)
        self.addCleanup(p.stop)
        return p.start()

    def test_before_dispatch_and_after_drain(self):
        first = capacity.check_capacity('pool')
        self.assertEqual(first['pending_mib'], 2048)
        self.jobs[self.parent] = dict(used_bytes=491 * MiB, limit_bytes=512 * MiB)
        self.snapshot['pool_used_bytes'] = 491 * MiB
        second = capacity.check_capacity('pool', parent=self.parent)
        self.assertEqual(second['pending_mib'], 1536)
        self.assertEqual(first['host_minimum_bytes'], second['host_minimum_bytes'])
        self.assertEqual(self.read.call_count, 2)
        self.available.return_value -= 1
        with self.assertRaises(AdmissionDeferred):
            capacity.check_capacity('pool', parent=self.parent)

    def test_observed_shortfall_with_no_other_jobs(self):
        self.available.return_value = 5166960640
        with self.assertRaisesRegex(AdmissionDeferred, 'host minimum 5368709120 B'):
            capacity.check_capacity('pool')

    def test_previous_worker_budget_is_insufficient(self):
        self.available.return_value = 4992 * MiB
        with self.assertRaises(AdmissionDeferred):
            capacity.check_capacity('pool')
        self.jobs[self.parent] = dict(used_bytes=128 * MiB, limit_bytes=512 * MiB)
        self.snapshot['pool_used_bytes'] = 128 * MiB
        with self.assertRaises(AdmissionDeferred):
            capacity.check_capacity('pool', parent=self.parent)

    def test_unrelated_jobs_are_charged_in_full(self):
        self.jobs['other.scope'] = dict(used_bytes=0, limit_bytes=256 * MiB)
        with self.assertRaises(AdmissionDeferred):
            capacity.check_capacity('pool')
        self.available.return_value += 256 * MiB
        capacity.check_capacity('pool')

    def test_unattributed_pool_memory_cannot_be_borrowed(self):
        self.snapshot['pool_used_bytes'] = (6144 - 2048) * MiB + 1
        with self.assertRaises(AdmissionDeferred):
            capacity.check_capacity('pool')

    def test_wrong_or_missing_parent(self):
        with self.assertRaises(ValueError):
            capacity.check_capacity('pool', parent=self.parent)
        self.jobs[self.parent] = dict(used_bytes=0, limit_bytes=511 * MiB)
        with self.assertRaises(ValueError):
            capacity.check_capacity('pool', parent=self.parent)

    def test_pressure_and_invalid_counters_propagate(self):
        self.health.side_effect = AdmissionDeferred('pressure')
        with self.assertRaisesRegex(AdmissionDeferred, 'pressure'):
            capacity.check_capacity('pool')
        self.read.assert_not_called()
        self.health.side_effect = None
        self.available.return_value = -1
        with self.assertRaises(ValueError):
            capacity.check_capacity('pool')
