from copy import deepcopy
import pytest
from test_household_shared_thermal_outcomes import case,source_context,originals,published,queried
from test_household_state_thermal_actions import fixture
from household.thermal_action_features import build_action_candidate_features,build_action_candidate_inputs
from household.thermal_action_dataset import build_thermal_action_dataset
from household.shared_thermal_outcomes import seal_shared_thermal_outcome
from household.codec import identity


def test_original_score_join_keeps_baseline_maturity_and_snapshot(case,tmp_path,monkeypatch,originals):
    _,_,state=published(case);(tmp_path/'queries').mkdir(mode=0o700)
    data=queried(tmp_path/'queries',monkeypatch,originals,hours=1)
    score=seal_shared_thermal_outcome(store=case[1].store,state_id=state['state_id'],guard=lambda:None,
        **{k:data[k] for k in ('horizon_hours','outcome','recent_cycle_grid','source_paths','assessed_at')})
    source=score['inputs']['forecast_origin'];origin=source['origin']['issued_at'];cutoff=data['assessed_at'].isoformat()
    build=lambda features,**kw:build_thermal_action_dataset(scores=kw.get('scores',[score]),feature_sets=features,cutoff=kw.get('cutoff',cutoff))
    absent=build({});assert not absent['rows'] and absent['excluded'][0]['reason']=='original_origin_features_missing'
    registry,_=fixture()
    candidate=build_action_candidate_features(snapshot={'snapshot_id':source['input_snapshot_id']},history_reader=lambda **kw:[],registry=registry,origin=origin,known_at=origin,glazing_scope='glazing_plane')
    features={source['origin_id']:candidate};result=build(features);row=result['rows'][0]
    assert row['baseline']==score['output']['predictions_f']['model']
    assert row['forecast_origin_id']==source['origin_id']
    assert row['forecast_cohort']==source['origin']['cohort']
    assert row['target']==score['output']['actual_air_f']
    assert row['features']['values']['shade_open'] is None
    assert not result['action_effect_qualified'] and not result['original_query_replay_qualified']
    assert build(features)==result
    combined=build_action_candidate_inputs(snapshot={'snapshot_id':source['input_snapshot_id']},history_reader=lambda **kw:[],
        registry=registry,origin=origin,known_at=origin,glazing_scope='glazing_plane',
        duration_policy=dict(lookback_seconds=600,maximum_gap_seconds=120))
    combined_row=build({source['origin_id']:combined})['rows'][0]
    assert combined_row['baseline']==row['baseline'] and combined_row['target']==row['target']
    assert combined_row['features']['values']['shade_open_observed_duration_seconds'] is None
    assert combined_row['features']==combined
    assert row['input_snapshot_id']==source['input_snapshot_id']
    assert row['published_state_snapshot_id']==source['snapshot_id']
    # This fixture need not naturally separate the two snapshots. Seal a
    # different published-state reference without altering forecast inputs.
    different=deepcopy(score)
    different_source=different['inputs']['forecast_origin']
    different_source['snapshot_id']='d'*64
    different_source['origin_id']=identity({k:v for k,v in different_source.items() if k!='origin_id'})
    different['receipt_sha256']=identity({k:v for k,v in different.items() if k!='receipt_sha256'})
    accepted=build({different_source['origin_id']:candidate},scores=[different])
    assert accepted['rows'][0]['input_snapshot_id']==candidate['snapshot_id']
    wrong=deepcopy(candidate);wrong['snapshot_id']='d'*64
    wrong['candidate_features_id']=identity({k:v for k,v in wrong.items() if k!='candidate_features_id'})
    with pytest.raises(ValueError,match='snapshot/clock'):
        build({different_source['origin_id']:wrong},scores=[different])
    assert build(features,cutoff=origin)['excluded'][0]['reason']=='label_not_mature'
    with pytest.raises(ValueError,match='duplicate'):build(features,scores=[score,score])
    changed=deepcopy(candidate);changed['snapshot_id']='c'*64
    changed['candidate_features_id']=identity({k:v for k,v in changed.items() if k!='candidate_features_id'})
    with pytest.raises(ValueError,match='snapshot/clock'):build({source['origin_id']:changed})
    damaged=deepcopy(score);damaged['output']['actual_air_f']+=5
    damaged['receipt_sha256']=identity({k:v for k,v in damaged.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError):build(features,scores=[damaged])


def test_retained_input_cli_joins_original_score_and_replays_without_writes(case,tmp_path,monkeypatch,originals):
    import gzip,runpy,sys
    from hashlib import sha256
    from pathlib import Path
    from household.codec import canonical,loads
    _,_,state=published(case);(tmp_path/'queries').mkdir(mode=0o700)
    data=queried(tmp_path/'queries',monkeypatch,originals,hours=1)
    score=seal_shared_thermal_outcome(store=case[1].store,state_id=state['state_id'],guard=lambda:None,
        **{k:data[k] for k in ('horizon_hours','outcome','recent_cycle_grid','source_paths','assessed_at')})
    original=gzip.compress(canonical(score),mtime=0);score_path=tmp_path/'score.json.gz'
    score_path.write_bytes(original);score_path.chmod(0o600)
    manifest=dict(schema='earthship-retained-thermal-score-sources/v1',scores=[dict(path=str(score_path),sha256=sha256(original).hexdigest())])
    policy=dict(registry=[],receiver_roles=['air','mass_proxy','outdoor'],
        unbound_reasons={role:'not_bound_in_original_input_contract' for role in ['wind','glazing_irradiance','shade_open','vent_open','fan_power']},
        duration_policy=dict(lookback_seconds=120,maximum_gap_seconds=120),glazing=None)
    for name,value in [('sources',manifest),('policy',policy)]:
        path=tmp_path/(name+'.json');path.write_bytes(canonical(value));path.chmod(0o600)
    command=[str(Path(__file__).resolve().parents[2]/'scripts/reconstruct-household-thermal-features.py'),
        '--sources',str(tmp_path/'sources.json'),'--binding-policy',str(tmp_path/'policy.json'),
        '--store',str(case[1].store),'--output',str(tmp_path/'reconstructed'),
        '--cutoff',data['assessed_at'].isoformat(),'--interpreted-at',data['assessed_at'].isoformat()]
    # This synthetic archive fixture normalizes file clocks. Keep its existing
    # clock adapter in process; actual retained archives are checked separately
    # by the unmodified CLI in a fresh interpreter.
    def run():
        monkeypatch.setattr(sys,'argv',command)
        with pytest.raises(SystemExit) as status:runpy.run_path(command[0],run_name='__main__')
        assert status.value.code==0
    run()
    result=loads((tmp_path/'reconstructed/RECONSTRUCTION.json').read_bytes())
    dataset=loads((tmp_path/'reconstructed'/(result['dataset_id']+'.dataset.json')).read_bytes())
    assert len(dataset['rows'])==1
    row=dataset['rows'][0];source=score['inputs']['forecast_origin']
    assert row['baseline']==score['output']['predictions_f']['model']
    assert row['target']==score['output']['actual_air_f']
    assert row['input_snapshot_id']==row['features']['snapshot_id']==source['input_snapshot_id']
    assert row['features']['schema']=='earthship-thermal-action-candidate-features/v3'
    assert row['features']['values']['shade_open'] is None
    assert not result['history_facts_created'] and not result['forecast_inference_executed']
    before={p.name:p.read_bytes() for p in (tmp_path/'reconstructed').iterdir()}
    run()
    assert before=={p.name:p.read_bytes() for p in (tmp_path/'reconstructed').iterdir()}
    assert score_path.read_bytes()==original
    manifest['scores'][0]['sha256']='f'*64
    (tmp_path/'sources.json').write_bytes(canonical(manifest))
    with pytest.raises(ValueError,match='original score bytes differ'):run()
