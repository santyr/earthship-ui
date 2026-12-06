import unittest,tempfile,os,fcntl
import pytest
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
            self.assertEqual(result['accounting_scope'],'loose')
            self.assertEqual(result['used_bytes'],10);self.assertEqual(result['remaining_bytes'],2)
            from household.weather_originals import archive_size, archive_inventory
            self.assertEqual(sum(size for _, size in archive_inventory(root)), 10)
            with patch('household.weather_originals._archive_entries', side_effect=AssertionError('size needs no path list')):
                self.assertEqual(archive_size(root), 10)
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
            retained={'standby-weather-blobs': dict(objects=1,bytes=13),
                      'archive-custody': dict(objects=250,bytes=sum(range(1,251)))}
            def metadata(*_,**kwargs):
                return ((path.parent,path.name,size) for path,size in rows[:3])
            with (patch('household.weather_originals._archive_entries',return_value=iter(rows)),
                  patch('household.weather_originals._ordinary_archive_metadata',side_effect=metadata),
                  patch('household.weather_originals.archive_monitoring_packed_groups',return_value=retained)):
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

    def test_dangling_handoff_marker_cannot_produce_loose_health(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            (root/'publication.lock').touch(mode=0o600)
            (root/'packed-handoff.lock').symlink_to(root/'missing')
            with self.assertRaisesRegex(ValueError,'requires the pinned rollover selection'):
                audit_state_archive(root,maximum_store_bytes=10,now=NOW)

    def test_metadata_walk_stops_at_the_read_deadline(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            lock=root/'publication.lock';lock.touch(mode=0o600)

            def iter_entries(*args, **kwargs):
                yield root/'objects'/'original.json',2
                self.fail('walk continued past its deadline')

            def deadline():
                raise TimeoutError('archive deadline')

            with patch('household.weather_originals._archive_entries',side_effect=iter_entries):
                with self.assertRaisesRegex(TimeoutError,'archive deadline'):
                    audit_state_archive(root,maximum_store_bytes=10,now=NOW,guard=deadline)
            with lock.open('rb') as stream:
                fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)

@pytest.mark.parametrize('health_mode',['available','busy','failure','deadline','disabled'])
def test_existing_result_owner_observes_archive_without_changing_publication_truth(monkeypatch,tmp_path,capsys,health_mode):
 import component_household_worker as worker
 import household.state_monitoring as monitoring
 calls=[];saved=[]
 original=dict(status='component_household_published',production_states_written=True,production_retention_status='CONFIRMED')
 monkeypatch.setattr(worker,'run',lambda **kwargs:dict(original))
 def inspect(store,**kwargs):
  calls.append((store,kwargs))
  if health_mode=='deadline':
   start=worker.time.monotonic()
   monkeypatch.setattr(worker.time,'monotonic',lambda:start+11)
   kwargs['guard']()
  if health_mode=='failure':raise OSError('synthetic unreadable archive')
  return dict(status='writer_active' if health_mode=='busy' else 'within_quota',sample_available=health_mode!='busy')
 monkeypatch.setattr(monitoring,'audit_state_archive',inspect)
 monkeypatch.setattr(worker,'save',lambda path,value:saved.append((path,value)))
 args=['--state',str(tmp_path/'state'),'--profile',str(tmp_path/'profile'),'--profile-sha256','a'*64]
 if health_mode!='disabled':args+=['--shared-state-store',str(tmp_path/'shared'),'--shared-state-max-bytes','123456']
 assert worker.main(args)==0
 result=__import__('json').loads(capsys.readouterr().out)
 assert all(result[k]==v for k,v in original.items())
 assert saved[0][0]==tmp_path/'state/last-result.json'
 if health_mode=='disabled':assert not calls and 'shared_archive_health' not in result
 else:
  assert len(calls)==1 and calls[0][1]['maximum_store_bytes']==123456
  assert calls[0][1]['summarize_buckets'] is True
  assert saved[0][1]['shared_archive_health']==result['shared_archive_health']
  assert result['shared_archive_health']['status']==('inspection_unavailable' if health_mode in ('failure','deadline') else 'writer_active' if health_mode=='busy' else 'within_quota')
  if health_mode=='deadline':assert result['shared_archive_health']['reason']=='read_deadline'


if __name__=='__main__':unittest.main()
