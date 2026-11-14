"""Bounded full-namespace readers retain originals beyond the old10k ceiling."""
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256
import os
import pytest
from household.codec import canonical,identity


def scan(monkeypatch,bucket,count,target=None,target_index=10001):
    original=os.scandir
    class Entries:
        def __enter__(self):
            for n in range(count):
                if target is not None and n==target_index:
                    yield SimpleNamespace(name=target.name,path=str(target),
                        is_file=lambda follow_symlinks=False:True,
                        stat=lambda follow_symlinks=False:target.stat())
                else:yield SimpleNamespace(name='unrelated-original-'+str(n),path=str(bucket/str(n)))
        def __exit__(self,*args):pass
    monkeypatch.setattr(os,'scandir',lambda path:Entries() if Path(path)==bucket else original(path))


def test_emission_duplicate_and_confirmation_readers_find_original_past_old_limit(tmp_path,monkeypatch):
    import component_household_worker as worker
    import component_household_confirmation as confirmation
    bucket=tmp_path/'forecasts';bucket.mkdir(mode=0o700)
    origin=datetime(2026,11,14,tzinfo=timezone.utc);profile='a'*64
    row=dict(schema='earthship-confirmed-component-household-emission/v1',issued_at=origin.isoformat(),owner_profile_sha256=profile)
    row['emission_sha256']=identity(row);raw=canonical(row)
    target=bucket/(sha256(raw).hexdigest()+worker.EMISSION_SUFFIX);target.write_bytes(raw);target.chmod(0o600)
    scan(monkeypatch,bucket,15000,target)
    assert worker._already_published(bucket,origin=origin,profile_sha256=profile,guard=lambda:None)==row
    assert confirmation._emission_paths(bucket,lambda:None)==[target]
    assert target.read_bytes()==raw


@pytest.mark.parametrize('reader',['duplicate','confirmation','candidate'])
@pytest.mark.parametrize('count,accepted',[(20000,True),(20001,False)])
def test_full_namespace_reader_has_finite_shared_ceiling(tmp_path,monkeypatch,reader,count,accepted):
    import component_household_worker as worker
    import component_household_confirmation as confirmation
    import household.multiday_schedule as schedule
    root=tmp_path/'owner';root.mkdir(mode=0o700);bucket=root/'forecasts';bucket.mkdir(mode=0o700)
    scan(monkeypatch,bucket,count)
    if reader=='duplicate':
        call=lambda:worker._already_published(bucket,origin=datetime.now(timezone.utc),profile_sha256='a'*64,guard=lambda:None)
    elif reader=='confirmation':call=lambda:confirmation._emission_paths(bucket,lambda:None)
    else:
        monkeypatch.setattr(schedule,'_save_index',lambda *args,**kwargs:None)
        def forbidden(*args,**kwargs):raise AssertionError('empty candidate discovery acquired or replayed data')
        call=lambda:schedule.run(owner_store=root,scratch=tmp_path/'scratch',interpreter=None,
            clock_now=lambda:datetime.now(timezone.utc),guard=lambda:None,remaining=lambda:30,reserve=forbidden,
            connect=forbidden,capture_hour=forbidden,fetch_endpoint=forbidden,collect_configuration=forbidden)
    if accepted:
        value=call()
        if reader=='duplicate':assert value is None
        elif reader=='confirmation':assert value==[]
        else:assert value['status']=='awaiting_mature_candidate' and value['source_queries']==0
    else:
        with pytest.raises(ValueError,match='inventory|namespace'):call()
