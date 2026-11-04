"""Synthetic origin vectors: temporal fitting tests, never physical evidence."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import pytest
from household.codec import identity

TRAINED='2026-11-04T22:00:00+00:00'
PROTOCOL=dict(train_episode_count=2,embargo_seconds=86400,minimum_training_rows=2,ridge=1.,correction_limit_f=6.,cohort_policy='exact_forecast_cohort')

def seal(body,key):return {**body,key:identity(body)}
def dataset(days=8):
    from household.thermal_residual_experiment import FEATURES
    rows=[]
    cohort=dict(forecast_population='confirmed_shared_independent_thermal/v1',artifact_sha256='c'*64,
        fitted_runtime_sha256='f'*64,model_rule='synthetic_native_rule',execution_runtime_sha256='0'*64,
        coordinator_runtime_sha256='1'*64,air_sensor_epoch='synthetic-air-v1',target='indoor_air_temperature',
        unit='degF',evaluation='qualified_endpoint_temperature')
    cohort_id=identity(cohort)
    for i in range(days):
        origin=datetime(2026,10,20,15,tzinfo=timezone.utc)+timedelta(days=i)
        values={name:float(i+1) for names in FEATURES.values() for name in names}
        values.update(air=70.,mass_proxy=68.,outdoor=55.,shade_open=50.,vent_open=25.)
        features=seal(dict(schema='earthship-thermal-action-candidate-features/v2',
            origin=origin.isoformat(),known_at=origin.isoformat(),snapshot_id=identity(['snapshot',i]),
            cohort_id='b'*64,values=values),'candidate_features_id')
        rows.append(dict(row_id=identity(['row',i]),episode_id=origin.date().isoformat(),origin=origin.isoformat(),
            target_end=(origin+timedelta(hours=1)).isoformat(),label_available_at=(origin+timedelta(hours=2)).isoformat(),
            target=72.+i*.2,baseline=70.,baseline_artifact_sha256='c'*64,
            cohort_id=identity(dict(forecast_cohort=cohort_id,feature_cohort='b'*64,horizon_hours=1)),
            forecast_cohort_id=cohort_id,forecast_cohort=deepcopy(cohort),horizon_hours=1,features=features,input_snapshot_id=features['snapshot_id'],
            forecast_origin_id=identity(['forecast',i]),source_score_receipt_sha256=identity(['score',i]),regime='synthetic_fixture',target_scope='air_sensor_location_not_mass_proxy'))
    return reseal(dict(schema='earthship-thermal-action-dataset/v1',classification='as_known_reconstruction',
        cutoff='2026-11-03T00:00:00+00:00',target='qualified_shared_air_endpoint_degF',rows=rows,excluded=[],source_score_receipts=[]))

def reseal(d):return seal({k:v for k,v in d.items() if k!='dataset_id'},'dataset_id')
def run(d,**kwargs):
    from household.thermal_residual_experiment import evaluate_thermal_residuals
    return evaluate_thermal_residuals(dataset=d,protocol=PROTOCOL,trained_at=TRAINED,evaluation_policy={},**kwargs)

def test_fits_existing_residual_kernel_and_keeps_authority_off():
    d=dataset();r=run(d)
    assert r==run(d) and r['dataset_id']==d['dataset_id']
    assert set(r['hypotheses'])=={'H02','H03'}
    for report in r['hypotheses'].values():
        c=report['cohorts'][0]
        assert c['folds'] and c['comparison']['comparison']['matched_count']
        assert c['comparison']['comparison']['candidate_mae']<c['comparison']['comparison']['baseline_mae']
        assert c['matched_ablation_row_ids']==c['matched_candidate_row_ids']
        assert not c['comparison']['predictive_eligible_for_review']
        for fold in c['folds']:
            assert fold['models']['candidate']['schema']=='earthship-site-calibration/v2'
            assert fold['models']['candidate']['trained_at']==TRAINED
            assert set(fold['train']).isdisjoint(fold['test'])
    assert r['decision']=='retain_baseline' and not r['selected_model_changed'] and not r['action_effect_qualified']
    assert r['as_served_predictions'] is False


def test_test_outcomes_and_scaling_cannot_change_earlier_fitted_models():
    d=dataset();first=run(d);changed=deepcopy(d);changed['rows'][-1]['target']+=100
    changed['rows'][-1]['features']['values']['wind']=1000000.
    f=changed['rows'][-1]['features'];changed['rows'][-1]['features']=seal({k:v for k,v in f.items() if k!='candidate_features_id'},'candidate_features_id')
    second=run(reseal(changed))
    for name in ['H02','H03']:
        assert [f['models'] for f in first['hypotheses'][name]['cohorts'][0]['folds']]==[f['models'] for f in second['hypotheses'][name]['cohorts'][0]['folds']]


def test_missing_action_value_does_not_become_zero_or_expand_ablation_coverage():
    d=dataset();row=d['rows'][-1];f=row['features'];f['values']['vent_open']=None
    row['features']=seal({k:v for k,v in f.items() if k!='candidate_features_id'},'candidate_features_id')
    r=run(reseal(d))['hypotheses']['H02']['cohorts'][0]
    assert row['row_id'] not in r['matched_candidate_row_ids']
    assert r['matched_ablation_row_ids']==r['matched_candidate_row_ids']
    assert r['comparison']['comparison']['coverage']<1
    assert r['missing_features']['vent_open']==1


def test_empty_original_dataset_reports_missing_evidence_without_fitting():
    d=dataset(0);d['excluded']=[dict(reason='original_origin_features_missing')];r=run(reseal(d))
    assert all(v['cohorts']==[] for v in r['hypotheses'].values())
    assert not r['fit_executed'] and r['source_exclusions']==d['excluded']
    assert r['limitations']['physical_action_episode_independence_verified'] is False
    assert r['unevaluated_targets']['H05']


@pytest.mark.parametrize('damage',['identity','snapshot','future_feature','immature_target','duplicate','wrong_scope'])
def test_inconsistent_original_inputs_are_refused(damage):
    d=dataset();row=d['rows'][0]
    if damage=='identity':row['target']+=1
    elif damage=='snapshot':row['input_snapshot_id']='f'*64
    elif damage=='future_feature':
        f=row['features'];f['known_at']=row['target_end'];row['features']=seal({k:v for k,v in f.items() if k!='candidate_features_id'},'candidate_features_id')
    elif damage=='immature_target':row['label_available_at']='2026-11-05T00:00:00Z'
    elif damage=='duplicate':d['rows'].append(deepcopy(row))
    else:row['target_scope']='mass_proxy'
    if damage!='identity':d=reseal(d)
    with pytest.raises(ValueError):run(d)


def test_late_training_label_is_purged_before_fitting():
    d=dataset();d['rows'][1]['label_available_at']='2026-10-25T17:00:00+00:00';d=reseal(d)
    r=run(d)
    for hypothesis in r['hypotheses'].values():
        for fold in hypothesis['cohorts'][0]['folds']:
            cutoff=datetime.fromisoformat(fold['training_cutoff'])
            for row in d['rows']:
                if row['episode_id'] in fold['train']:assert datetime.fromisoformat(row['label_available_at'])<=cutoff


def test_original_epoch_and_model_cohorts_are_never_pooled():
    d=dataset(12)
    for row in d['rows'][6:]:
        row['baseline_artifact_sha256']='e'*64;row['forecast_cohort']['artifact_sha256']='e'*64
        row['forecast_cohort_id']=identity(row['forecast_cohort'])
        row['cohort_id']=identity(dict(forecast_cohort=row['forecast_cohort_id'],feature_cohort='b'*64,horizon_hours=1))
    r=run(reseal(d))
    for hypothesis in r['hypotheses'].values():
        assert len(hypothesis['cohorts'])==2
        assert all(c['row_count']==6 for c in hypothesis['cohorts'])


@pytest.mark.parametrize('damage',['early_label','horizon','episode','mixed_model','missing_forecast_origin'])
def test_label_and_grouping_contract_cannot_be_weakened(damage):
    d=dataset();row=d['rows'][0]
    if damage=='early_label':row['label_available_at']=row['origin']
    elif damage=='horizon':row['horizon_hours']=24
    elif damage=='episode':row['episode_id']='unrelated-episode'
    elif damage=='mixed_model':row['baseline_artifact_sha256']='f'*64
    else:del row['forecast_origin_id']
    with pytest.raises(ValueError):run(reseal(d))


def test_deadline_guard_prevents_fitting_and_unset_protocol_is_refused():
    from household.thermal_residual_experiment import evaluate_thermal_residuals
    def stop():raise TimeoutError('fixture deadline')
    with pytest.raises(TimeoutError):run(dataset(),guard=stop)
    with pytest.raises(ValueError):evaluate_thermal_residuals(dataset=dataset(),protocol={},trained_at=TRAINED,evaluation_policy={})
    with pytest.raises(ValueError):evaluate_thermal_residuals(dataset=dataset(),protocol=PROTOCOL,trained_at='2026-10-01T00:00:00Z',evaluation_policy={})


def test_caller_guard_cannot_mutate_training_inputs_between_folds():
    from household.thermal_residual_experiment import evaluate_thermal_residuals
    d=dataset();protocol=dict(PROTOCOL);policy={};expected=run(d)
    def changing_guard():
        d['rows'][0]['target']=999.;protocol['ridge']=100000.;policy['target']='changed'
    actual=evaluate_thermal_residuals(dataset=d,protocol=protocol,trained_at=TRAINED,evaluation_policy=policy,guard=changing_guard)
    assert actual==expected


def test_cli_preserves_originals_and_replays_with_exact_recorded_context(tmp_path):
    import json,os,subprocess,sys
    from pathlib import Path
    from household.codec import canonical
    source=tmp_path/'dataset.json';protocol=tmp_path/'protocol.json'
    source.write_bytes(canonical(dataset()));protocol.write_bytes(canonical(PROTOCOL))
    source.chmod(0o600);protocol.chmod(0o600);original=source.read_bytes()
    cli=Path(__file__).resolve().parents[2]/'scripts/run-household-thermal-residual-experiment.py'
    outputs=[]
    for name in ['first','replay']:
        out=tmp_path/name
        process=subprocess.run([sys.executable,str(cli),'--dataset',str(source),'--protocol',str(protocol),
            '--trained-at',TRAINED,'--output',str(out)],capture_output=True,text=True,timeout=30)
        assert process.returncode==0,process.stderr
        summary=json.loads(process.stdout);outputs.append(next(out.glob('*.thermal-experiment.json')).read_bytes())
        assert summary['fit_executed'] and summary['decision']=='retain_baseline'
        assert out.stat().st_mode&0o777==0o700
        assert all(p.stat().st_mode&0o777==0o600 for p in out.iterdir())
    assert source.read_bytes()==original and outputs[0]==outputs[1]


def test_explicit_family_policy_handles_routine_refits_without_pooling_sensor_epochs():
    from household.thermal_residual_experiment import evaluate_thermal_residuals
    d=dataset(12)
    for i,row in enumerate(d['rows']):
        artifact=identity(['refit',i]);row['baseline_artifact_sha256']=artifact;row['forecast_cohort']['artifact_sha256']=artifact
        if i>=6:row['forecast_cohort']['air_sensor_epoch']='moved-air-sensor'
        row['forecast_cohort_id']=identity(row['forecast_cohort'])
        row['cohort_id']=identity(dict(forecast_cohort=row['forecast_cohort_id'],feature_cohort='b'*64,horizon_hours=1))
    d=reseal(d);strict=run(d)
    assert not strict['fit_executed']
    protocol={**PROTOCOL,'cohort_policy':'compatible_baseline_family'}
    r=evaluate_thermal_residuals(dataset=d,protocol=protocol,trained_at=TRAINED,evaluation_policy={})
    assert r['fit_executed']
    for hypothesis in r['hypotheses'].values():
        assert len(hypothesis['cohorts'])==2
        assert all(len(c['baseline_artifact_sha256s'])==6 for c in hypothesis['cohorts'])
        assert all(c['row_count']==6 for c in hypothesis['cohorts'])


def test_family_comparison_requires_original_cohort_not_guessed_metadata():
    from household.thermal_residual_experiment import evaluate_thermal_residuals
    d=dataset();del d['rows'][0]['forecast_cohort'];d=reseal(d)
    assert run(d)['fit_executed'] # Exact-artifact policy still has its original hashed cohort.
    with pytest.raises(ValueError,match='complete original baseline cohort'):
        evaluate_thermal_residuals(dataset=d,protocol={**PROTOCOL,'cohort_policy':'compatible_baseline_family'},trained_at=TRAINED,evaluation_policy={})
