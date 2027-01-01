from copy import deepcopy
from datetime import timedelta
from pathlib import Path
import pytest
from test_household_shared_thermal_origin import case,source_context,originals,published
from test_native_thermal_score_sources import queried
from test_household_thermal_preparation import numeric_calls
from household.shared_thermal_outcomes import seal_shared_thermal_outcome,replay_shared_thermal_outcome
from household.codec import identity


@pytest.mark.parametrize('hours',[1,6,12,24])
def test_shared_thermal_scores_replay_actual_queries_and_all_baselines(case,tmp_path,monkeypatch,originals,hours):
    _,_,state=published(case);(tmp_path/'queries').mkdir(mode=0o700)
    data=queried(tmp_path/'queries',monkeypatch,originals,hours=hours)
    args={k:data[k] for k in ('horizon_hours','outcome','recent_cycle_grid','source_paths','assessed_at')}
    with numeric_calls() as calls:
        score=seal_shared_thermal_outcome(store=case[1].store,state_id=state['state_id'],guard=lambda:None,**args)
        assert calls['numeric']==0
        assert score['output']['actual_air_f']==75
        assert score['output']['recent_cycle']['status']=='available'
        assert score['output']['errors_f']['model']==score['output']['predictions_f']['model']-75
        assert replay_shared_thermal_outcome(score,store=case[1].store,guard=lambda:None)==score
        assert calls['numeric']==0 and score['output']['automatic_actuation'] is False
    # A byte-identical result cannot stand in for the original reader code.
    wrong = deepcopy(score)
    del wrong['runtime_manifest']['openhab/scripts/household/preparation_contract.py']
    wrong['receipt_sha256'] = identity({k:v for k,v in wrong.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError, match='original shared thermal score/runtime'):
        replay_shared_thermal_outcome(wrong, store=case[1].store, guard=lambda:None)
    bad=deepcopy(score);bad['output']['errors_f']['model']+=1
    bad['receipt_sha256']=identity({k:v for k,v in bad.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError,match='replay differs'):replay_shared_thermal_outcome(bad,store=case[1].store,guard=lambda:None)
    bad_args={**args,'outcome':{**args['outcome'],'temperatureF':99}}
    with pytest.raises(ValueError,match='original queries'):
        seal_shared_thermal_outcome(store=case[1].store,state_id=state['state_id'],guard=lambda:None,**bad_args)
    with pytest.raises(ValueError,match='mature'):
        seal_shared_thermal_outcome(store=case[1].store,state_id=state['state_id'],guard=lambda:None,
            **{**args,'assessed_at':args['assessed_at']-timedelta(minutes=6)})
    Path(args['source_paths'][0]).unlink()
    with pytest.raises((ValueError,OSError)):replay_shared_thermal_outcome(score,store=case[1].store,guard=lambda:None)


def test_missing_recent_cycles_keep_null_baseline_errors(case,tmp_path,monkeypatch,originals):
    _,_,state=published(case);(tmp_path/'queries').mkdir(mode=0o700)
    data=queried(tmp_path/'queries',monkeypatch,originals,history='missing')
    args={k:data[k] for k in ('horizon_hours','outcome','recent_cycle_grid','source_paths','assessed_at')}
    score=seal_shared_thermal_outcome(store=case[1].store,state_id=state['state_id'],guard=lambda:None,**args)
    assert score['output']['recent_cycle']['status']=='insufficient_qualified_history'
    assert score['output']['predictions_f']['recent_cycle'] is None
    assert score['output']['errors_f']['recent_cycle'] is None

    from household.shared_thermal_performance import validate_score,performance
    assert validate_score(score)==score
    source=score['inputs']['forecast_origin']
    row={k:source[k] for k in ('state_id','origin_id')}
    row.update(cohort_id=source['origin']['cohort_id'],issued_at=source['origin']['issued_at'],
        horizons={str(h):dict(score_file_sha256='a'*64 if h==1 else None) for h in (1,6,12,24)})
    report=performance([row],source=source,read_score=lambda row,h:score,generated_at=args['assessed_at'],guard=lambda:None)
    assert report['by_horizon']['1']['scored_count']==1
    assert report['by_horizon']['1']['models']['model']['count']==1
    assert report['by_horizon']['1']['models']['recent_cycle']==dict(count=0,mae_f=None,bias_f=None)
