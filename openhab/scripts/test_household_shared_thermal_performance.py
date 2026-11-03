from datetime import datetime,timedelta,timezone
from copy import deepcopy
import pytest
from test_household_shared_thermal_schedule import setup,case,source_context,originals
from household.shared_thermal_schedule import run,read_score
from household.shared_thermal_performance import performance,validate_score,POPULATION
from household.codec import loads,identity
from household.state_fields import clock


def unscored():
    now=datetime(2026,11,1,11,tzinfo=timezone.utc)
    source=dict(forecast_population=POPULATION,origin=dict(issued_at='2026-11-01T08:00:15+00:00',cohort_id='a'*64,cohort=dict(artifact_sha256='b'*64)))
    rows=[dict(issued_at=f'2026-11-01T0{h}:00:15+00:00',cohort_id='a'*64,
        horizons={str(n):dict(score_file_sha256=None) for n in (1,6,12,24)}) for h in (7,8)]
    return source,rows,now


def test_repeated_dst_hours_and_missing_mature_outcomes_are_not_zero_error():
    source,rows,now=unscored()
    report=performance(rows,source=source,read_score=lambda *a:pytest.fail('unscored source read'),generated_at=now,guard=lambda:None)
    assert report['independent_origin_days']==1
    first=report['by_horizon']['1'];assert first['attempted_count']==first['pending_count']==2 and first['scored_count']==0
    assert first['models']['model']==dict(count=0,mae_f=None,bias_f=None)
    assert report['by_horizon']['6']['attempted_count']==0
    assert clock(report['valid_until'])==now+timedelta(hours=1)


@pytest.mark.parametrize('damage',['duplicate','future','expired','bound','population'])
def test_reporting_population_and_window_refusals(damage):
    source,rows,now=unscored()
    if damage=='duplicate':rows.append(deepcopy(rows[0]))
    elif damage=='future':rows[0]['issued_at']=(now+timedelta(hours=1)).isoformat()
    elif damage=='expired':rows[0]['issued_at']=(now-timedelta(days=8)).isoformat()
    elif damage=='bound':rows=[dict(rows[0],cohort_id='c'*64) for _ in range(513)]
    else:source['forecast_population']='legacy'
    with pytest.raises(ValueError):performance(rows,source=source,read_score=lambda *a:None,generated_at=now,guard=lambda:None)


def test_other_cohort_is_not_merged():
    source,rows,now=unscored();other=dict(rows[0],cohort_id='c'*64)
    kwargs=dict(source=source,read_score=lambda *a:pytest.fail('other cohort read'),generated_at=now,guard=lambda:None)
    assert performance(rows,**kwargs)==performance([other,*rows],**kwargs)


def test_scheduler_publishes_actual_metrics_and_rejects_resealed_arithmetic(case,tmp_path,monkeypatch,originals):
    state,data,owner,calls,reserved,args=setup(case,tmp_path,monkeypatch,originals)
    folder=owner/'shared-thermal-outcomes';view=folder/'performance.json';args['view']=view
    early=clock(state['published_at'])+timedelta(seconds=1)
    assert run(**dict(args,clock_now=lambda:early))['performance_published']
    assert loads(view.read_bytes())['by_horizon']['1']['attempted_count']==0
    assert run(**args)['performance_published']
    row=next(iter(loads((folder/'index.json').read_bytes())['origins'].values()));score=read_score(folder,row,1)
    report=loads(view.read_bytes());metric=report['by_horizon']['1']
    assert metric['attempted_count']==metric['scored_count']==1 and metric['pending_count']==0
    assert report['artifact_sha256']==score['inputs']['forecast_origin']['origin']['cohort']['artifact_sha256']
    for model in ('model','persistence','recent_cycle'):
        assert metric['models'][model]['mae_f']==abs(score['output']['errors_f'][model])
        assert metric['models'][model]['bias_f']==score['output']['errors_f'][model]
    assert report['automatic_actuation'] is False and report['physical_calibration_qualified'] is False
    before=len(calls);assert run(**args)['attempted'] is None and len(calls)==before
    for change in ('error','recent_cycle','horizon'):
        bad=deepcopy(score)
        if change=='error':bad['output']['errors_f']['model']+=1
        elif change=='recent_cycle':bad['output']['recent_cycle']['prediction_f']+=1
        else:bad['inputs']['horizon_hours']=6
        bad['receipt_sha256']=identity({k:v for k,v in bad.items() if k!='receipt_sha256'})
        with pytest.raises(ValueError):validate_score(bad)
