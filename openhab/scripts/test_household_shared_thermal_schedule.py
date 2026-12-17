"""Real forecast/query custody in a disposable scheduler owner."""
from datetime import timedelta
from pathlib import Path
import pytest
from test_household_shared_thermal_origin import case,source_context,originals,published
from test_native_thermal_score_sources import queried
from household.shared_thermal_schedule import run,acquire,read_score,SUFFIX
from household.shared_thermal_outcomes import replay_shared_thermal_outcome
from household.codec import loads,canonical
from household.state_fields import clock
from household_native_training import directory


def setup(case,tmp_path,monkeypatch,originals):
    _,_,state=published(case);queries=directory(tmp_path/'queries');data=queried(queries,monkeypatch,originals)
    owner=directory(tmp_path/'score-owner');(owner/'legacy.json').write_bytes(b'legacy history')
    calls=[];reserved=[]
    def obtain(**kw):
        calls.append(kw)
        return {k:data[k] for k in ('outcome','recent_cycle_grid','source_paths')}
    args=dict(owner_store=owner,shared_store=case[1].store,clock_now=lambda:data['assessed_at'],guard=lambda:None,
        reserve=reserved.append,acquire_outcome=obtain)
    return state,data,owner,calls,reserved,args


def test_fixed_origin_one_horizon_no_duplicate_query_and_exact_replay(case,tmp_path,monkeypatch,originals):
    state,data,owner,calls,reserved,args=setup(case,tmp_path,monkeypatch,originals)
    before={p:p.read_bytes() for p in case[1].store.rglob('*') if p.is_file()}
    early=clock(state['published_at'])+timedelta(seconds=1)
    result=run(**dict(args,clock_now=lambda:early))
    assert result['selected_state_id']==state['state_id'] and result['attempted'] is None and not calls
    result=run(**args)
    assert result['scored']==dict(state_id=state['state_id'],horizon_hours=1) and len(calls)==1
    folder=owner/'shared-thermal-outcomes';index=loads((folder/'index.json').read_bytes());row=next(iter(index['origins'].values()))
    score=read_score(folder,row,1)
    assert replay_shared_thermal_outcome(score,store=case[1].store,guard=lambda:None)==score
    assert run(**args)['attempted'] is None and len(calls)==1
    assert len(list(folder.glob('*'+SUFFIX)))==1 and reserved
    assert (owner/'legacy.json').read_bytes()==b'legacy history'
    assert before=={p:p.read_bytes() for p in case[1].store.rglob('*') if p.is_file()}


def test_missing_endpoint_backs_off_and_other_horizons_remain_due(case,tmp_path,monkeypatch,originals):
    _,data,owner,calls,_,args=setup(case,tmp_path,monkeypatch,originals)
    def missing(**kw):calls.append(kw);return None
    args['acquire_outcome']=missing
    result=run(**args);assert result['attempted']['horizon_hours']==1 and result['scored'] is None
    assert run(**args)['attempted'] is None and len(calls)==1
    later=data['assessed_at']+timedelta(hours=5)
    result=run(**dict(args,clock_now=lambda:later));assert result['attempted']['horizon_hours']==1
    result=run(**dict(args,clock_now=lambda:later));assert result['attempted']['horizon_hours']==6
    assert not list((owner/'shared-thermal-outcomes').glob('*'+SUFFIX))


def test_capacity_and_origin_changes_leave_index_unmodified(case,tmp_path,monkeypatch,originals):
    state,data,owner,calls,_,args=setup(case,tmp_path,monkeypatch,originals)
    run(**dict(args,clock_now=lambda:clock(state['published_at'])+timedelta(seconds=1)))
    path=owner/'shared-thermal-outcomes/index.json';before=path.read_bytes()
    def full(size):raise ValueError('capacity exhausted')
    with pytest.raises(ValueError,match='capacity'):run(**dict(args,reserve=full))
    assert path.read_bytes()==before
    index=loads(before);next(iter(index['origins'].values()))['origin_id']='f'*64;path.write_bytes(canonical(index))
    with pytest.raises(ValueError,match='origin changed'):run(**args)
    assert len(calls)==1


def test_native_acquisition_uses_original_issue_for_history(case,tmp_path,monkeypatch,originals):
    _,data,_,calls,_,args=setup(case,tmp_path,monkeypatch,originals)
    source_holder=[]
    def obtain(**kw):
        source_holder.append(kw['source']);return {k:data[k] for k in ('outcome','recent_cycle_grid','source_paths')}
    run(**dict(args,acquire_outcome=obtain));source=source_holder[0]
    issue=clock(source['origin']['issued_at']);target=clock(source['origin']['by_horizon']['1']['target_at'])
    grid={clock(at):value for at,value in data['recent_cycle_grid']}
    class Reader:
        native_source_paths=data['source_paths']
        def native(self,targets,*,assessed_at,sensor_epoch):
            calls.append((targets,assessed_at))
            if targets==[target]:return [(target,data['outcome'])]
            assert assessed_at==issue and sensor_epoch==source['origin']['cohort']['air_sensor_epoch']
            return [(at,None if grid[at] is None else {k:clock(v) if k in ('receivedAt','storedAt','validUntil') else v for k,v in grid[at].items()}) for at in targets]
        def verify_unchanged(self):pass
    packet=acquire(source=source,horizon=1,reader=Reader(),assessed_at=data['assessed_at'],guard=lambda:None)
    assert packet['outcome']==data['outcome'] and packet['source_paths']==data['source_paths']
    assert calls[0]==([target],data['assessed_at']) and all(at==issue for _,at in calls[1:])


def test_existing_owner_wrapper_keeps_reader_lazy_and_capacity_bounded(tmp_path,monkeypatch):
    import household_forecast_score as owner
    import household.shared_thermal_schedule as schedule
    from datetime import datetime,timezone
    root=directory(tmp_path/'native');folder=directory(root/'shared-thermal-outcomes')
    (root/'legacy-delivery.json').write_bytes(b'legacy')
    now=datetime.now(timezone.utc);guards=[]
    def fake(**kw):
        assert kw['owner_store']==root and kw['clock_now']()==now
        kw['reserve'](1024);kw['guard']()
        return dict(scored=None)
    monkeypatch.setattr(schedule,'run',fake)
    result=owner.score_shared_thermal(dict(evidence_directory=str(root)),shared_store=tmp_path/'shared',
        guard=lambda:(guards.append(True) or 60.),clock=lambda:now)
    assert result['status']=='waiting' and result['scored']==0 and guards
    assert (root/'legacy-delivery.json').read_bytes()==b'legacy'
    (folder/'foreign').mkdir(mode=0o700)
    with pytest.raises(ValueError,match='capacity directories'):
        owner.score_shared_thermal(dict(evidence_directory=str(root)),shared_store=tmp_path/'shared',guard=lambda:60.,clock=lambda:now)


def test_shared_cli_routes_only_current_owner(tmp_path,monkeypatch,capsys):
    import household_forecast_score as owner
    seen=[]
    def run(*a,**kw):seen.append(kw);return dict(status='waiting')
    monkeypatch.setattr(owner,'run',run)
    args=['--config',str(tmp_path/'config'),'--shared-state-store',str(tmp_path/'shared')]
    assert owner.main(args)==0 and seen[0]['shared_state_store']==tmp_path/'shared'
    assert owner.main(args+['--worker-script',str(tmp_path/'old.py')])==1
    assert len(seen)==1 and 'validation_refused' in capsys.readouterr().out


def test_confirmation_arriving_during_scan_is_deferred_to_next_snapshot(case):
    from household.shared_thermal_schedule import _candidate
    from household.state_confirmation import BUCKET
    import json
    _,_,state=published(case)
    store=case[1].store
    marker=json.loads((store/BUCKET/(state['state_id']+'.json')).read_bytes())
    confirmed=clock(marker['confirmed_at'])
    cutoff=confirmed-timedelta(milliseconds=1)
    assert _candidate(store,set(),cutoff,lambda:None,lambda:confirmed) is None
    with pytest.raises(ValueError,match='future'):
        _candidate(store,set(),cutoff,lambda:None,lambda:cutoff)
    assert _candidate(store,set(),confirmed,lambda:None,lambda:confirmed)==state['state_id']


def test_confirmation_at_scan_boundary_remains_eligible(case, monkeypatch):
    from contextlib import contextmanager
    from itertools import chain, repeat
    from types import SimpleNamespace
    from household import shared_thermal_schedule as schedule

    _, _, state = published(case)
    store = case[1].store
    bucket = store / schedule.BUCKET
    original_scan = schedule.os.scandir
    with original_scan(bucket) as stream:
        entries = tuple(stream)
    assert len(entries) == 1
    marker = loads((bucket / entries[0].name).read_bytes())
    confirmed = clock(marker['confirmed_at'])
    padding = schedule.MAX_CONFIRMATION_SCAN_ENTRIES - 1

    @contextmanager
    def scan(path):
        if Path(path) == bucket:
            yield chain(repeat(SimpleNamespace(name='ignored'), padding), entries)
        else:
            with original_scan(path) as stream:
                yield stream

    monkeypatch.setattr(schedule.os, 'scandir', scan)
    assert schedule._candidate(store, set(), confirmed, lambda:None, lambda:confirmed) == state['state_id']
    padding += 1
    with pytest.raises(ValueError, match='bounded thermal confirmation inventory'):
        schedule._candidate(store, set(), confirmed, lambda:None, lambda:confirmed)


def test_sampled_hour_skip_needs_both_possible_issue_hours(case, monkeypatch):
    from household import shared_thermal_schedule as schedule
    _, _, state = published(case)
    store = case[1].store
    marker = loads((store/schedule.BUCKET/(state['state_id']+'.json')).read_bytes())
    now = clock(marker['confirmed_at'])
    hour = now.replace(minute=0, second=0, microsecond=0)
    current, previous = hour.isoformat(), (hour-timedelta(hours=1)).isoformat()
    issue_hour = clock(state['forecast']['origin']).replace(minute=0,second=0,microsecond=0).isoformat()
    read = schedule.read_confirmed_state
    reads = []
    def observed(store, key, **kwargs):
        reads.append(key)
        return read(store,key,**kwargs)
    monkeypatch.setattr(schedule, 'read_confirmed_state', observed)
    for seen in ({current}, {previous}, {current,previous}):
        reads.clear()
        selected = schedule._candidate(store, seen, now, lambda:None, lambda:now)
        assert selected == (None if issue_hour in seen else state['state_id'])
        assert (state['state_id'] in reads) == (len(seen) == 1)
