import json
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

import audit_multiday_coverage as audit


class CoverageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.owner = Path(tmp.name).resolve()
        for folder in ('forecasts', 'outcomes'):
            (self.owner / folder).mkdir()
        self.path = self.owner / 'outcomes' / audit.schedule.INDEX_NAME
        self.index = dict(schema=audit.schedule.SCHEMA, cursor=None, origins={})
        self.save()
        self.start = audit.clock('2026-12-01T00:00:00Z')
        self.end = self.start + audit.timedelta(hours=1)
        self.marker = dict(retention_id='e' * 64, available_at=self.start.isoformat())
        self.file = self.owner / 'forecasts' / ('a' * 64 + '.multiday-retention-v2.json')
        self.raw = json.dumps(self.marker).encode()
        self.file.write_bytes(self.raw)
        self.file.chmod(0o600)
        self.ref = dict(marker_path=str(self.file), marker_sha256=sha256(self.raw).hexdigest())

    def save(self):
        self.path.write_text(json.dumps(self.index))
        self.path.chmod(0o600)

    def read(self, selection=None):
        return audit.coverage(self.owner, self.start, self.end, selection, lambda: None)

    def test_full_index_still_finds_omissions_without_persisting(self):
        self.index['origins'] = {str(i): {} for i in range(audit.schedule.MAX_ORIGINS)}
        self.save()
        before = self.path.read_bytes()

        def enroll(owner, probe, name, guard, selection):
            probe['origins'][self.marker['retention_id']] = self.ref
            return True

        with patch.object(audit.schedule, '_enroll_marker', enroll), patch.object(
                audit.schedule, '_original', return_value=(self.marker, {}, self.start, None)):
            result = self.read()
            self.assertEqual(result['membership'], {'unscheduled': 1})
            self.assertFalse(result['issues'][0]['has_report'])
            hint = audit.coverage(self.owner, self.start, self.end, None, lambda: None, priority=True)
            self.assertEqual(hint, audit.identity({}) + ',' + 'a' * 64 + ':' + self.ref['marker_sha256'])
            self.assertEqual(result, self.read())
        self.assertEqual(before, self.path.read_bytes())

    def test_cursor_distances_include_ineligible_markers_and_wrap(self):
        for prefix in ('4', 'd', 'e'):
            path = self.file.with_name(prefix * 64 + '.multiday-retention-v2.json')
            path.write_text(json.dumps(dict(available_at=self.end.isoformat())))
            path.chmod(0o600)
        with patch.object(audit, 'inspect_marker', return_value=dict(
                origin=self.start.isoformat(), marker_sha256=self.ref['marker_sha256'],
                membership='unscheduled', has_report=False)):
            for cursor, distance in ((None, 2), ('4', 1), ('8', 1), ('a', 4), ('d', 3), ('f', 2)):
                self.index['cursor'] = cursor and cursor * 64 + '.multiday-retention-v2.json'
                self.save()
                result = audit.coverage(self.owner, self.start, self.end, None,
                                        lambda: None, progress=True)
                self.assertEqual(result['markers'], 4)
                self.assertEqual(result['issues'][0]['cursor_distance'], distance)
                self.assertEqual(result['active_slots_free'], audit.schedule.MAX_ORIGINS)
                self.assertNotIn('cursor_distance', self.read()['issues'][0])

    def test_archived_and_active_are_distinct(self):
        key = self.marker['retention_id']
        self.index.update(schema=audit.schedule.ARCHIVED_SCHEMA, archive={'aa': 'b'*64})
        self.save()
        entries = {self.file.name: dict(retention_id=key, reference=self.ref)}
        with patch.object(audit.schedule, '_read_archive_page', return_value=(None, entries)), \
                patch.object(audit.schedule, '_original', return_value=(self.marker, {}, self.start, {})):
            result = self.read()
            self.assertEqual(result['membership'], {'archived': 1})
            self.assertEqual(audit.coverage(self.owner, self.start, self.end, None,
                                             lambda: None, priority=True), '')
            self.assertTrue(result['issues'][0]['has_report'])
            self.index['origins'][key] = self.ref
            self.save()
            with self.assertRaisesRegex(ValueError, 'membership'):
                self.read()
            self.index['archive'].clear()
            self.save()
            self.assertEqual(self.read()['membership'], {'active': 1})
            self.ref['marker_sha256'] = 'f'*64
            self.save()
            with self.assertRaisesRegex(ValueError, 'differs'):
                self.read()

    def test_end_excluded_and_checkpoint_change_refused(self):
        self.file.write_text(json.dumps(dict(self.marker, available_at=self.end.isoformat())))
        self.assertEqual(self.read()['in_window'], 0)
        selection = Mock()
        self.index['origins']['new'] = {}
        selection.verify.side_effect = self.save
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.read(selection)

    def test_inventory_changes_during_probe(self):
        for change in (lambda: self.file.write_bytes(self.raw + b' '),
                       lambda: (self.file.parent / 'later').touch()):
            def mutate(*args):
                change()

            with patch.object(audit, 'inspect_marker', side_effect=mutate):
                with self.assertRaisesRegex(ValueError, 'changed'):
                    self.read()

    def test_bounds(self):
        with patch.object(audit, 'forecast_entry_limit', return_value=0):
            with self.assertRaisesRegex(ValueError, 'capacity'):
                self.read()
        self.end += audit.timedelta(hours=48)
        with self.assertRaisesRegex(ValueError, 'window'):
            self.read()


if __name__ == '__main__':
    unittest.main()
