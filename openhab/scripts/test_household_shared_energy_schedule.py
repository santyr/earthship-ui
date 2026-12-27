"""The existing scorer retains original shared outcomes under its fixed budget."""
from datetime import timedelta
from pathlib import Path
import json
import pytest
from test_household_forecast_preparation import energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake
from test_household_shared_energy_outcomes import published,observations
from household.codec import canonical
from household.state_fields import clock
from household_native_training import directory,save
from household.shared_energy_schedule import run,read_score,retained_source_packets


def setup(case,monkeypatch,tmp_path):
    state,source=published(case,monkeypatch);obs=observations(source)
    owner=directory(tmp_path/'score-owner');store=directory(owner/'outcomes')
    save(store/'index.json',{'legacy':'untouched'});calls=[];reserved=[]
    def hour(**kw):calls.append(('hour',kw));return obs['hour_sources']['1']
    def endpoint(**kw):calls.append(('endpoint',kw));return obs['endpoint_sources']['1']
    args=dict(owner_store=owner,view=tmp_path/'performance.json',shared_store=case.c.store,clock_now=lambda:obs['assessed_at'],guard=lambda:None,
        reserve=reserved.append,hour_reader=hour,endpoint_reader=endpoint)
    return state,source,obs,owner,store,calls,reserved,args


def test_original_selection_maturity_queries_retention_and_no_duplicate_read(energy_case,monkeypatch,tmp_path):
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    originals={p:p.read_bytes() for p in energy_case.c.store.rglob('*') if p.is_file()}
    def forbidden(*a,**kw):pytest.fail('scoring ran forecast inference')
    monkeypatch.setattr(energy_case.owner,'project',forbidden)
    early=dict(args,clock_now=lambda:clock(source['publication_confirmed_at']))
    result=run(**early)
    assert result['source_queries']==0 and not calls and result['selected_state_id']==state['state_id']
    report=json.loads(args['view'].read_bytes())
    assert report['schema'].endswith('/v4') and report['by_horizon']['1']['soc']['attempted_count']==0
    result=run(**args)
    assert result['source_queries']==2 and result['selected_state_id'] is None
    assert [kind for kind,_ in calls]==['hour','endpoint']
    assert calls[0][1]['end']==calls[1][1]['target_at']==clock(source['origin']['by_horizon']['1']['target_at'])
    index=json.loads((store/'shared-index.json').read_bytes());row=next(iter(index['origins'].values()))
    score=read_score(store,row)
    assert score['inputs']['forecast_origin']==source
    assert score['output']['by_horizon']['1']['soc']['status']=='scored'
    assert score['output']['by_horizon']['1']['load']['actual_known_ac_kwh']==pytest.approx(1)
    report=json.loads(args['view'].read_bytes())
    target = clock(source['origin']['by_horizon']['1']['target_at'])
    lookup = dict(owner_store=owner, shared_store=energy_case.c.store,
                  now=obs['assessed_at'], guard=lambda:None)
    assert retained_source_packets(target=target, **lookup) == (obs['hour_sources']['1'], obs['endpoint_sources']['1'])
    assert retained_source_packets(target=target + timedelta(seconds=1), **lookup) == (None, None)
    assert retained_source_packets(target=target, **{**lookup, 'now': clock(source['publication_confirmed_at'])}) == (None, None)
    assert len(calls) == 2
    assert report['forecast_population']==source['forecast_population']
    assert report['by_horizon']['1']['soc']['count']==report['by_horizon']['1']['soc']['attempted_count']==1
    assert report['by_horizon']['1']['load']['mae_kwh']['learned_ac']==pytest.approx(score['output']['by_horizon']['1']['load']['absolute_errors_kwh']['learned_ac'])
    before={p:p.read_bytes() for p in store.glob('*.gz')}
    again=run(**args)
    assert again['source_queries']==0 and len(calls)==2
    assert before=={p:p.read_bytes() for p in store.glob('*.gz')}
    assert json.loads((store/'index.json').read_bytes())=={'legacy':'untouched'}
    assert all(p.read_bytes()==raw for p,raw in originals.items())
    assert reserved and all(n>0 for n in reserved)


def test_source_failure_backs_off_without_zero_error_or_query_spin(energy_case,monkeypatch,tmp_path):
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    def missing(**kw):raise OSError('unavailable')
    args.update(hour_reader=missing,endpoint_reader=missing)
    result=run(**args)
    assert result['source_queries']==2 and result['deferred_source_reasons']==['OSError','OSError']
    row=next(iter(json.loads((store/'shared-index.json').read_bytes())['origins'].values()))
    assert clock(row['retry_after'])==obs['assessed_at']+timedelta(minutes=15)
    score=read_score(store,row)
    for metric in ('soc','load'):assert score['output']['by_horizon']['1'][metric]['status']=='pending_source'
    assert run(**args)['source_queries']==0


def test_capacity_refusal_leaves_index_and_legacy_bytes_unchanged(energy_case,monkeypatch,tmp_path):
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    run(**dict(args,clock_now=lambda:clock(source['publication_confirmed_at'])))
    before={p:p.read_bytes() for p in store.iterdir() if p.is_file()}
    def full(size):raise ValueError('capacity exhausted')
    with pytest.raises(ValueError,match='capacity'):run(**dict(args,reserve=full))
    assert before=={p:p.read_bytes() for p in store.iterdir() if p.is_file()}


@pytest.mark.parametrize('damage',['index_origin','score_bytes'])
def test_changed_original_or_retained_score_refuses(energy_case,monkeypatch,tmp_path,damage):
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    run(**args);path=store/'shared-index.json';index=json.loads(path.read_bytes());row=next(iter(index['origins'].values()))
    if damage=='index_origin':row['origin_id']='f'*64;save(path,index)
    else:
        from household.shared_energy_schedule import SUFFIX
        score=store/(row['score_file_sha256']+SUFFIX);score.write_bytes(score.read_bytes()+b'changed')
    later=obs['assessed_at']+timedelta(hours=5)
    with pytest.raises(ValueError,match='origin|bytes'):run(**dict(args,clock_now=lambda:later))
    assert len(calls)==2


def test_existing_worker_routes_shared_selection_without_legacy_model_operation(monkeypatch,tmp_path):
    import household_calibrated_score as worker
    called=[]
    monkeypatch.setattr(worker,'_run_shared',lambda **kw:called.append(kw) or {'status':'shared'})
    def forbidden(*a,**kw):pytest.fail('legacy model operation was called')
    monkeypatch.setattr(worker,'model_operation',forbidden)
    assert worker.run(state=tmp_path,view=tmp_path/'view',shared_state_store=tmp_path/'shared')['status']=='shared'
    assert called[0]['shared_store']==tmp_path/'shared'


def test_confirmation_arriving_during_scan_is_deferred_to_next_snapshot(energy_case,monkeypatch):
    from household.shared_energy_schedule import _candidate
    from household.state_confirmation import BUCKET
    import json
    state,_=published(energy_case,monkeypatch)
    store=energy_case.c.store
    marker=json.loads((store/BUCKET/(state['state_id']+'.json')).read_bytes())
    confirmed=clock(marker['confirmed_at'])
    cutoff=confirmed-timedelta(milliseconds=1)
    assert _candidate(store,set(),cutoff,lambda:None,confirmation_frontier=()) is None
    with pytest.raises(ValueError,match='future'):
        _candidate(store,set(),cutoff,lambda:None)
    assert _candidate(store,set(),confirmed,lambda:None)==state['state_id']


def test_report_timeout_preserves_acquisition_for_retry(energy_case,monkeypatch,tmp_path):
    from household import shared_energy_performance
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    run(**dict(args,clock_now=lambda:clock(source['publication_confirmed_at'])))
    before=args['view'].read_bytes()
    def timeout(*args,**kwargs):
        raise TimeoutError('shared outcome deadline elapsed')
    with monkeypatch.context() as patch:
        patch.setattr(shared_energy_performance,'performance',timeout)
        with pytest.raises(TimeoutError):run(**args)
    assert args['view'].read_bytes()==before
    row=next(iter(json.loads((store/'shared-index.json').read_bytes())['origins'].values()))
    assert read_score(store,row)['output']['by_horizon']['1']['load']['status']=='scored'
    assert run(**args)['source_queries']==0 and len(calls)==2
    assert json.loads(args['view'].read_bytes())['by_horizon']['1']['load']['count']==1


def test_continuity_audit_reads_the_selected_score_without_refresh(energy_case,monkeypatch,tmp_path):
    from household_state_audit import score_continuity

    state,source,obs,owner,store,calls,_,args=setup(energy_case,monkeypatch,tmp_path)
    run(**args)
    before={p:p.read_bytes() for p in store.iterdir() if p.is_file()}
    query_count=len(calls)
    start=clock(source['origin']['issued_at']).replace(minute=0,second=0,microsecond=0)
    report=score_continuity(owner,args['shared_store'],start=start,hours=1,
                            now=obs['assessed_at'],guard=lambda:None)
    row,=report['rows']
    assert row['state_id']==state['state_id'] and row['origin_id']==source['origin_id']
    assert row['targets']['1']['soc']==row['targets']['1']['load']=='scored'
    assert before=={p:p.read_bytes() for p in store.iterdir() if p.is_file()}
    assert len(calls)==query_count
