from datetime import datetime,timedelta,timezone
from hashlib import sha256
from copy import deepcopy
import sqlite3
import pytest
from household.codec import canonical,identity
from household.forecast_contracts import seal_product,seal_bundle
from test_household_state_pv_scoring import original,custody
from daily_pv_shared_score import choose_inputs,score_hour,run,POLICY_ID

START=datetime(2026,11,1,8,tzinfo=timezone.utc)
END=START+timedelta(hours=1)


def archive(tmp_path, *, origin=START-timedelta(minutes=5), step_minutes=5):
    s,m,paths=custody(tmp_path)
    for p in paths:p.unlink()
    s=original(origin.isoformat(), step_minutes=step_minutes);b=s['forecast'];p=dict(b['products'][0]);p['model_id']='a'*64
    p=seal_product({k:v for k,v in p.items() if k not in ('schema','product_id')})
    s['forecast']=seal_bundle({**{k:v for k,v in b.items() if k not in ('schema','bundle_id')},'products':[p]})
    s['state_id']=identity({k:v for k,v in s.items() if k!='state_id'})
    m.pop('emission_id');m.update(state_id=s['state_id'],bundle_id=s['forecast']['bundle_id'],
        state_bytes_sha256=sha256(canonical(s)).hexdigest(),root_published_at=s['published_at'],
        confirmed_at=(origin+timedelta(seconds=3)).isoformat());m['emission_id']=identity(m)
    for p,v in ((tmp_path/'objects'/(s['state_id']+'.json'),s),(tmp_path/'weather-emissions'/(m['emission_id']+'.json'),m)):
        p.write_bytes(canonical(v));p.chmod(0o600)
    return s,m


def power(monkeypatch,soc=70):
    import test_weather_energy_history as fixture
    monkeypatch.setattr(fixture,'START',START);monkeypatch.setattr(fixture,'END',END)
    return fixture.source(soc)


def test_latest_confirmed_root_is_fixed_before_outcome_and_future_roots_are_excluded(tmp_path):
    s,m=archive(tmp_path)
    out=choose_inputs(tmp_path,START,guard=lambda:None)
    assert out['state_id']==s['state_id'] and out['publication_emission_id']==m['emission_id']
    newer=deepcopy(m);newer.pop('emission_id');newer['confirmed_at']=(START+timedelta(seconds=1)).isoformat();newer['emission_id']=identity(newer)
    p=tmp_path/'weather-emissions'/(newer['emission_id']+'.json');p.write_bytes(canonical(newer));p.chmod(0o600)
    assert choose_inputs(tmp_path,START,guard=lambda:None)==out


def test_expired_latest_root_is_not_substituted_for_operational_selection(tmp_path):
    archive(tmp_path,origin=START-timedelta(minutes=30))
    assert choose_inputs(tmp_path,START,guard=lambda:None) is None


@pytest.mark.parametrize(('age', 'step_minutes'), [(timedelta(days=3), 5), (timedelta(minutes=5), 60)])
@pytest.mark.parametrize('generic', [False, True])
def test_worker_skips_hours_without_original_five_minute_forecast(tmp_path, age, step_minutes, generic):
    shared = tmp_path / 'shared'
    shared.mkdir(mode=0o700)
    make_archive = generic_archive if generic else archive
    make_archive(shared, origin=START-age, step_minutes=step_minutes)
    scores = tmp_path / 'scores'
    scores.mkdir(mode=0o700)
    result = run(shared_state_store=shared, state_root=scores, score_from=START.isoformat(),
        clock_now=lambda: END+timedelta(minutes=6),
        hour_reader=lambda *args: pytest.fail('ineligible hour requested observations'))
    assert result['status'] == 'awaiting_confirmed_selected_origin'
    with sqlite3.connect(scores / 'scores.sqlite3') as db:
        assert db.execute('SELECT COUNT(*) FROM selected_hours').fetchone() == (0,)


def test_missing_forecast_coverage_does_not_hide_wrong_confirmation_bundle(tmp_path):
    _, marker = archive(tmp_path, origin=START-timedelta(days=3))
    path = tmp_path / 'weather-emissions' / (marker.pop('emission_id')+'.json')
    path.unlink()
    marker['bundle_id'] = 'f'*64
    marker['emission_id'] = identity(marker)
    path = path.with_name(marker['emission_id']+'.json')
    path.write_bytes(canonical(marker))
    path.chmod(0o600)
    with pytest.raises(ValueError, match='PV root confirmation'):
        choose_inputs(tmp_path, START, guard=lambda: None)


def test_valid_legacy_emissions_are_retained_but_not_requalified(tmp_path):
    s,m=archive(tmp_path);old=deepcopy(m);old.pop('emission_id');old['schema']='earthship-confirmed-shared-weather-emission/v1'
    old['emission_id']=identity(old)
    p=tmp_path/'weather-emissions'/(old['emission_id']+'.json');p.write_bytes(canonical(old));p.chmod(0o600)
    assert choose_inputs(tmp_path,START,guard=lambda:None)['publication_emission_id']==m['emission_id']


def test_latest_withdrawn_pv_does_not_fall_back_to_an_older_forecast(tmp_path):
    s,m=archive(tmp_path)
    s['applicability']={'products':{'potential_pv':{'available':False}}}
    s['state_id']=identity({k:v for k,v in s.items() if k!='state_id'})
    m.pop('emission_id');m.update(state_id=s['state_id'],state_bytes_sha256=sha256(canonical(s)).hexdigest(),confirmed_at='2026-11-01T07:55:04+00:00');m['emission_id']=identity(m)
    for p,v in ((tmp_path/'objects'/(s['state_id']+'.json'),s),(tmp_path/'weather-emissions'/(m['emission_id']+'.json'),m)):
        p.write_bytes(canonical(v));p.chmod(0o600)
    assert choose_inputs(tmp_path,START,guard=lambda:None) is None


def test_root_generation_breaks_equal_clock_ties_without_lexical_selection(tmp_path):
    s,m=archive(tmp_path);s['generation_sequence']+=1
    s['state_id']=identity({k:v for k,v in s.items() if k!='state_id'})
    m.pop('emission_id');m.update(state_id=s['state_id'],state_bytes_sha256=sha256(canonical(s)).hexdigest());m['emission_id']=identity(m)
    for p,v in ((tmp_path/'objects'/(s['state_id']+'.json'),s),(tmp_path/'weather-emissions'/(m['emission_id']+'.json'),m)):
        p.write_bytes(canonical(v));p.chmod(0o600)
    assert choose_inputs(tmp_path,START,guard=lambda:None)['state_id']==s['state_id']


def test_selected_score_has_no_fabricated_baseline_and_censors_high_soc(tmp_path,monkeypatch):
    archive(tmp_path);inputs=choose_inputs(tmp_path,START,guard=lambda:None)
    out=score_hour(inputs,power(monkeypatch),assessed_at=END+timedelta(minutes=6))
    assert out['eligible_bins']==12 and out['candidate_mae_w']==pytest.approx(0)
    assert out['baseline_mae_w'] is None and out['baseline_available'] is False
    assert all(r['baseline_w'] is None and r['calibration_applied'] is False for r in out['pairs'])
    high=score_hour(inputs,power(monkeypatch,99),assessed_at=END+timedelta(minutes=6))
    assert high['status']=='awaiting_eligible_evidence' and high['bin_accounting']['censored_bins']==12


def test_score_refuses_changed_inputs_and_immature_outcomes(tmp_path,monkeypatch):
    archive(tmp_path);inputs=choose_inputs(tmp_path,START,guard=lambda:None);source=power(monkeypatch)
    with pytest.raises(ValueError):score_hour(inputs,source,assessed_at=END)
    inputs['steps'][0]['potential_w']=7
    with pytest.raises(ValueError):score_hour(inputs,source,assessed_at=END+timedelta(minutes=6))


def test_performance_separates_selected_population_and_keeps_baseline_null(tmp_path,monkeypatch):
    from daily_pv_performance import build_view
    archive(tmp_path);inputs=choose_inputs(tmp_path,START,guard=lambda:None)
    score=score_hour(inputs,power(monkeypatch),assessed_at=END+timedelta(minutes=6))
    score.update(runtime_manifest={'daily_pv_shared_score.py':'b'*64},original_file_sha256='c'*64,selected_score_from=START.isoformat())
    score['score_sha256']=identity({k:v for k,v in score.items() if k!='score_sha256'})
    view=build_view([score],generated_at=END+timedelta(minutes=10))
    assert view['schema']=='earthship-pv-potential-performance/v3'
    c=view['cohorts'][0]
    assert c['baseline_mae_w'] is None and c['candidate_mae_w']==pytest.approx(0)
    assert c['procedure_sha256']==POLICY_ID and c['metric_population']=='selected_array_dc_original_five_minute_power'
    score['baseline_mae_w']=0;score['score_sha256']=identity({k:v for k,v in score.items() if k!='score_sha256'})
    with pytest.raises(ValueError,match='baseline'):build_view([score],generated_at=END+timedelta(minutes=10))


def test_full_worker_retains_originals_publishes_and_replays_without_reacquisition(tmp_path,monkeypatch):
    shared=tmp_path/'shared';shared.mkdir(mode=0o700);archive(shared)
    import gzip
    state=tmp_path/'scores';state.mkdir(mode=0o700);(state/'originals').mkdir(mode=0o700)
    source=power(monkeypatch);p=state/'originals'/(START.strftime('%Y%m%dT%H')+'.energy.json.gz')
    p.write_bytes(gzip.compress(canonical(source),mtime=0));p.chmod(0o600)
    calls=[]
    def reader(start):calls.append(start);return source,p
    args=dict(shared_state_store=shared,state_root=state,score_from=START.isoformat(),
        performance_output=tmp_path/'performance.json',clock_now=lambda:END+timedelta(minutes=6),hour_reader=reader)
    from test_household_cycle_pressure import fixture as pressure_fixture
    monitor,_,_,checks=pressure_fixture(tmp_path,monkeypatch)
    monkeypatch.setattr('household_cycle_pressure.PublicationHeadroom',lambda:monitor)
    first=run(**args);assert first['status']=='scored' and calls==[START]
    assert checks, 'publication must check resource headroom'
    second=run(**args);assert second['status']=='already_scored' and calls==[START]
    assert first['score_sha256']==second['score_sha256']
    with sqlite3.connect(state/'scores.sqlite3') as db:
        assert db.execute('SELECT count(*) FROM hours').fetchone()==(0,)
        assert db.execute('SELECT count(*) FROM selected_hours').fetchone()==(1,)
    p.write_bytes(b'changed original')
    with pytest.raises(ValueError,match='power file'):run(**args)


def test_prospective_boundary_does_not_backfill_old_hours(tmp_path):
    result=run(shared_state_store=tmp_path/'unused',state_root=tmp_path/'scores',
        score_from=END.isoformat(),clock_now=lambda:END+timedelta(minutes=6),
        hour_reader=lambda start:pytest.fail('historical outcome acquisition'))
    assert result['status']=='awaiting_prospective_handoff_hour'


def test_handoff_does_not_overwrite_an_existing_legacy_hour(tmp_path):
    state=tmp_path/'scores';state.mkdir(mode=0o700)
    with sqlite3.connect(state/'scores.sqlite3') as db:
        db.execute('CREATE TABLE hours (start TEXT PRIMARY KEY,score_sha256 TEXT NOT NULL,model_sha256 TEXT NOT NULL)')
        db.execute('INSERT INTO hours VALUES(?,?,?)',(START.isoformat(),'a'*64,'b'*64))
    (state/'scores.sqlite3').chmod(0o600)
    result=run(shared_state_store=tmp_path/'unused',state_root=state,
        score_from=START.isoformat(),clock_now=lambda:END+timedelta(minutes=6),
        hour_reader=lambda start:pytest.fail('duplicate operational outcome acquisition'))
    assert result['status']=='legacy_population_already_scored'
    with sqlite3.connect(state/'scores.sqlite3') as db:
        assert db.execute('SELECT * FROM hours').fetchall()==[(START.isoformat(),'a'*64,'b'*64)]
        assert db.execute('SELECT count(*) FROM selected_hours').fetchone()==(0,)


@pytest.mark.parametrize('before_boundary',[True,False])
def test_existing_cli_keeps_legacy_coverage_until_the_fixed_handoff_hour(monkeypatch,tmp_path,before_boundary):
    import daily_pv_monitor as monitor
    import daily_pv_shared_score as shared
    class FixedDate(datetime):
        @classmethod
        def now(cls,tz=None):return END+timedelta(minutes=6)
    monkeypatch.setattr(monitor,'datetime',FixedDate)
    calls=[]
    monkeypatch.setattr(monitor,'run',lambda **kw:calls.append('legacy') or {'status':'legacy_test'})
    monkeypatch.setattr(shared,'run',lambda **kw:calls.append('selected') or {'status':'selected_test'})
    effective=END if before_boundary else START
    assert monitor.main(['--forecasts',str(tmp_path),'--state',str(tmp_path),
        '--shared-state-store',str(tmp_path),'--shared-score-from',effective.isoformat()])==0
    assert calls==(['legacy'] if before_boundary else ['selected'])


def generic_archive(tmp_path,*,keep_weather=False, **forecast):
    from household.state_publication import publish_household_state
    from household.state_confirmation import read_confirmed_state
    s,m=archive(tmp_path, **forecast)
    publish_household_state(s,store=tmp_path,expected_current_id=None,guard=lambda:None,
        confirm_publication=True,clock_now=lambda:datetime.fromisoformat(m['confirmed_at']))
    if not keep_weather:
        (tmp_path/'weather-emissions'/(m['emission_id']+'.json')).unlink()
        (tmp_path/'weather-emissions').rmdir()
    marker,_=read_confirmed_state(tmp_path,s['state_id'],guard=lambda:None)
    return s,marker


def test_domain_independent_confirmation_supplies_same_pv_without_weather_marker(tmp_path,monkeypatch):
    s,m=generic_archive(tmp_path)
    inputs=choose_inputs(tmp_path,START,guard=lambda:None)
    assert inputs['schema']=='earthship-selected-pv-score-inputs/v2'
    assert inputs['publication_emission_id']==m['confirmation_id']
    assert inputs['publication_custody']=='domain_independent_full_state_readback'
    score=score_hour(inputs,power(monkeypatch),assessed_at=END+timedelta(minutes=6))
    assert score['eligible_bins']==12 and score['candidate_mae_w']==pytest.approx(0)
    assert score['baseline_mae_w'] is None and not score['physical_calibration_qualified']


def test_newer_generic_withdrawal_cannot_fall_back_to_weather_root(tmp_path):
    from household.state_publication import publish_household_state
    s,m=generic_archive(tmp_path,keep_weather=True)
    newer=deepcopy(s);newer.update(previous_state_id=s['state_id'],generation_sequence=s['generation_sequence']+1)
    newer['applicability']={'products':{'potential_pv':{'available':False}}}
    newer['state_id']=identity({k:v for k,v in newer.items() if k!='state_id'})
    publish_household_state(newer,store=tmp_path,expected_current_id=s['state_id'],guard=lambda:None,
        confirm_publication=True,clock_now=lambda:datetime.fromisoformat(m['confirmed_at'])+timedelta(seconds=1))
    assert choose_inputs(tmp_path,START,guard=lambda:None) is None


def test_generic_full_worker_replays_retained_outcome_without_new_queries(tmp_path,monkeypatch):
    import gzip
    shared=tmp_path/'shared';shared.mkdir(mode=0o700);generic_archive(shared)
    state=tmp_path/'scores';state.mkdir(mode=0o700);(state/'originals').mkdir(mode=0o700)
    source=power(monkeypatch);path=state/'originals'/(START.strftime('%Y%m%dT%H')+'.energy.json.gz')
    path.write_bytes(gzip.compress(canonical(source),mtime=0));path.chmod(0o600)
    calls=[]
    def reader(start):calls.append(start);return source,path
    args=dict(shared_state_store=shared,state_root=state,score_from=START.isoformat(),clock_now=lambda:END+timedelta(minutes=6),hour_reader=reader)
    first=run(**args);assert first['status']=='scored' and len(calls)==1
    second=run(**args);assert second['score_sha256']==first['score_sha256'] and len(calls)==1


def test_confirmation_inventory_crosses_old_limit_without_changing_selection(tmp_path,monkeypatch):
    import daily_pv_shared_score as score
    from household.state_confirmation import BUCKET
    from types import SimpleNamespace
    from contextlib import contextmanager
    from itertools import chain,repeat
    archive(tmp_path)
    expected=choose_inputs(tmp_path,START,guard=lambda:None)
    assert expected is not None
    other=tmp_path/BUCKET
    other.mkdir(mode=0o700,exist_ok=True)
    scan=score.os.scandir
    padding=23429
    @contextmanager
    def padded(path):
        with scan(path) as entries:
            yield chain(repeat(SimpleNamespace(name='.interrupted'),padding if path==other else 0),entries)
    monkeypatch.setattr(score.os,'scandir',padded)
    assert choose_inputs(tmp_path,START,guard=lambda:None)==expected
    monkeypatch.setattr(score,'MAX_DIRECTORY_OBJECTS',padding)
    monkeypatch.setattr(score,'MAX_ARCHIVE_OBJECTS',padding)
    with pytest.raises(ValueError,match='bounded original root'):
        choose_inputs(tmp_path,START,guard=lambda:None)
    monkeypatch.setattr(score,'MAX_ARCHIVE_OBJECTS',padding+2)
    padding+=1
    with pytest.raises(ValueError,match='bounded original root'):
        choose_inputs(tmp_path,START,guard=lambda:None)
