import unittest
from unittest.mock import patch
from hashlib import sha256
from pathlib import Path

import revision_drill as drill
import test_revisions as fixtures


class TestRevisionDrill(fixtures.TestRevisions):
    def setUp(self):
        super().setUp()
        self.fixture = self.owner / 'copy'
        self.fixture.mkdir(mode=0o700)
        for name in ('active', 'archive'):
            (self.fixture / name).mkdir(mode=0o700)
        original = Path(self.prior['reference']['report_path'])
        self.active = self.fixture / 'active' / original.name
        self.cold = self.fixture / 'archive' / original.name
        data = original.read_bytes()
        self.active.write_bytes(data)
        self.active.chmod(0o600)
        self.row = dict(signature=drill.signature(self.active), bytes=len(data),
                        bytes_sha256=sha256(data).hexdigest())

    def inspect(self, ref):
        return drill.census(self.owner, lambda: None, inspect_pin=ref['reference']['report_sha256'])

    def test_latest_rejects_different_inputs(self):
        self.report(1, candidate='f' * 64)
        found = drill.census(self.owner, lambda: None, inspect_pin='latest_matching')
        self.assertEqual(found['inspected']['report'], self.prior['report_id'])
        self.index(archived=True)
        with self.assertRaisesRegex(ValueError, 'no matching'):
            drill.census(self.owner, lambda: None, inspect_pin='latest_matching')

    def test_selection(self):
        self.assertEqual(self.inspect(self.prior)['inspected']['later'], self.head['report_id'])
        with self.assertRaisesRegex(ValueError, 'unreferenced'):
            self.inspect(self.head)
        with self.assertRaisesRegex(ValueError, 'matching earlier'):
            self.inspect(self.report(1, packet=15))
        self.index(archived=True)
        with self.assertRaisesRegex(ValueError, 'unreferenced'):
            self.inspect(self.prior)

    def test_interruption_after_rename_and_repeat_return(self):
        rename = drill._rename
        def interrupted(a, b):
            rename(a, b)
            raise TimeoutError
        with patch.object(drill, '_rename', interrupted), self.assertRaises(TimeoutError):
            drill.select_fixture(self.fixture, self.row, 'archive')
        for stage in ('archive', 'active', 'active'):
            drill.select_fixture(self.fixture, self.row, stage)
        self.assertEqual(drill.signature(self.active)[:7], self.row['signature'][:7])
        self.assertFalse(self.cold.exists())

    def test_collision_preserved(self):
        self.cold.write_bytes(b'unrelated')
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            drill.select_fixture(self.fixture, self.row, 'archive')
        self.assertEqual(self.cold.read_bytes(), b'unrelated')
        self.assertTrue(self.active.exists())

    def test_changed_data(self):
        self.active.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            drill.select_fixture(self.fixture, self.row, 'archive')

    def test_no_original_fallback(self):
        with self.assertRaisesRegex(ValueError, 'fixture mount'):
            drill.verify(self.owner, self.fixture, dict(fixture=self.row), 'active', lambda: None)


if __name__ == '__main__':
    unittest.main()
