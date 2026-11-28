import unittest,tempfile,os,fcntl
from pathlib import Path
from unittest.mock import patch
from household.state_monitoring import audit_state_archive

NOW='2026-11-01T01:12:00+00:00'
class ArchiveMonitoring(unittest.TestCase):
    def test_every_custody_bucket_counts_and_monitor_does_not_write(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);lock=root/'publication.lock';lock.touch(mode=0o600)
            for bucket in ('objects','weather-originals','weather-emissions','weather-blobs','advice-originals'):
                folder=root/bucket;folder.mkdir(mode=0o700);p=folder/'original.json';p.write_bytes(b'{}');p.chmod(0o600)
            before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            result=audit_state_archive(root,maximum_store_bytes=12,now=NOW)
            self.assertEqual(result['used_bytes'],10);self.assertEqual(result['remaining_bytes'],2)
            self.assertEqual(result['used_objects'],5);self.assertEqual(len(result['buckets']),5)
            self.assertEqual(before,{str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()})
            self.assertEqual(audit_state_archive(root,maximum_store_bytes=10,now=NOW)['status'],'quota_exhausted')

    def test_worker_rollup_retains_charges_without_one_bucket_per_archive_directory(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            (root/'publication.lock').touch(mode=0o600)
            rows=[
                (root/'forecast-opportunity.json',3),
                (root/'objects'/'original.json',7),
                (root/'weather-blobs'/'loose.json',11),
                (root.parent/'standby-weather-blobs'/'retained.json',13),
                *((root.parent/f'attempt-{i:032x}'/'copy.json', i+1) for i in range(250)),
            ]
            maximum=sum(size for _,size in rows)
            with patch('household.weather_originals.archive_inventory',return_value=rows):
                detailed=audit_state_archive(root,maximum_store_bytes=maximum,now=NOW)
                summary=audit_state_archive(root,maximum_store_bytes=maximum,now=NOW,
                                            summarize_buckets=True)
            self.assertEqual(summary['bucket_scope'],'archive_groups')
            self.assertEqual(summary['buckets'],{
                'root-checkpoints':dict(objects=1,bytes=3),
                'objects':dict(objects=1,bytes=7),
                'weather-blobs':dict(objects=1,bytes=11),
                'standby-weather-blobs':dict(objects=1,bytes=13),
                'archive-custody':dict(objects=250,bytes=sum(range(1,251))),
            })
            self.assertGreater(len(detailed['buckets']),250)
            self.assertNotIn('bucket_scope',detailed)
            for key in ('status','used_bytes','remaining_bytes','used_objects','remaining_objects'):
                self.assertEqual(summary[key],detailed[key])
            self.assertEqual(summary['status'],'quota_exhausted')

    def test_busy_writer_is_not_reported_as_healthy_empty_archive(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);p=root/'publication.lock';p.touch(mode=0o600)
            fd=os.open(p,os.O_RDWR)
            try:
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                result=audit_state_archive(root,maximum_store_bytes=10,now=NOW)
                self.assertEqual(result['status'],'writer_active');self.assertFalse(result['sample_available'])
                self.assertNotIn('used_bytes',result)
            finally:os.close(fd)

    def test_observer_never_creates_missing_lock(self):
        with tempfile.TemporaryDirectory() as name:
            with self.assertRaises(FileNotFoundError):audit_state_archive(name,maximum_store_bytes=10,now=NOW)
            self.assertEqual(list(Path(name).iterdir()),[])

if __name__=='__main__':unittest.main()
