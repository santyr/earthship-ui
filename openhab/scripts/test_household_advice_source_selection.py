"""Production-contract products in an isolated advice-policy exercise."""
import json
from pathlib import Path
import pytest
from household.advisories import coordinate_advice
from household.forecast_contracts import seal_product,seal_bundle,validate_forecast_bundle


PRE_BINDING_CONTRACT = '87657f26d19c37a665e79e7b8490d75047a83eaab4896c9dea5892e8d530cae9'


def arguments(**changes):
    fixture=Path(__file__).resolve().parents[2]/'tests/fixtures/shared-state-forecast.json'
    bundle=json.loads(fixture.read_bytes())['forecast']
    original,=[p for p in bundle['products'] if p['target']=='reported_soc']
    product=seal_product({**{k:v for k,v in original.items() if k!='product_id'},**changes})
    bundle=seal_bundle({**{k:v for k,v in bundle.items() if k!='bundle_id'},'products':[product]})
    validate_forecast_bundle(bundle)
    return dict(snapshot={'fields':{},'operating_context':{}},forecast_bundle=bundle,
                candidate_scenarios=[],capability_registry={},previous_report=None,
                policy=dict(approved=True,energy={'reserve_soc_pct':20}),now=bundle['available_at'])


@pytest.mark.parametrize('changes',[
    dict(quality='unavailable',reason='missing_history'),
    dict(entity_id='other'),dict(unit='kWh'),dict(physical_scope='unknown_bank'),
    dict(temporal_kind='interval_mean'),dict(available_at='2026-10-31T12:01:00Z')])
def test_unusable_storage_cannot_reassure(changes):
    report=coordinate_advice(**arguments(**changes))
    assert report['outlook']['minimum_soc_pct'] is None
    assert report['outlook']['status']=='unavailable'
    assert not report['automatic_actuation']


def test_multiple_storage_streams_do_not_select_by_input_order():
    args=arguments()
    bundle=args['forecast_bundle']
    other=arguments(entity_id='other')['forecast_bundle']['products'][0]
    for products in ([other,*bundle['products']],[*bundle['products'],other]):
        args['forecast_bundle']=seal_bundle({**{k:v for k,v in bundle.items() if k!='bundle_id'},'products':products})
        assert coordinate_advice(**args)['outlook']['minimum_soc_pct'] is None


def test_expired_storage_must_not_suppress_live_measured_alarm():
    args=arguments(valid_until='2026-10-31T12:01:00Z')
    args['now']='2026-10-31T12:01:00Z'
    args['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']=dict(
        value=12,status='available',observed_at=args['now'],available_at=args['now'],
        valid_until='2026-10-31T12:03:00Z',max_age_seconds=30)
    report=coordinate_advice(**args)
    assert report['outlook']['status']=='actual_critical'
    from household.advisories import INCLUSIVE_AGE_DEADLINE
    deadline = '12:01:30.000001' if INCLUSIVE_AGE_DEADLINE else '12:01:30'
    assert report['valid_until'] == f'2026-10-31T{deadline}+00:00'
    assert len(report['suggestions'])==1 and report['scenario_id'] is None
    assert report['automatic_actuation'] is False


@pytest.mark.parametrize(('second', 'valid_until', 'status', 'expired_at'), [
    ('29.999999', '03:00', 'actual_critical', '01:30.000001'),
    ('30', '03:00', 'actual_critical', '01:30.000001'),
    ('30.000001', '03:00', 'unavailable', None),
    ('29.999999', '01:30', 'actual_critical', '01:30'),
    ('30', '01:30', 'unavailable', None),
])
def test_measured_critical_inclusive_age_respects_exclusive_source_expiry(
        second, valid_until, status, expired_at):
    # An expired projection cannot suppress a fresh independent alarm.
    # The field's own expiry always wins, including at the native age limit.
    args = arguments(valid_until='2026-10-31T12:01:00Z')
    args['now'] = f'2026-10-31T12:01:{second}Z'
    args['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate'] = dict(
        value=12, status='available', observed_at='2026-10-31T12:01:00Z',
        available_at='2026-10-31T12:01:00Z',
        valid_until=f'2026-10-31T12:{valid_until}Z', max_age_seconds=30)
    report = coordinate_advice(**args, _inclusive_age=True)
    assert report['outlook']['status'] == status
    assert report['automatic_actuation'] is False
    if expired_at is not None:
        assert report['valid_until'] == f'2026-10-31T12:{expired_at}+00:00'
        assert len(report['suggestions']) == 1
    else:
        assert not report['suggestions']


def test_valid_conditional_report_retains_original_bounded_horizon():
    args=arguments()
    report=coordinate_advice(**args)
    assert report['outlook']['minimum_soc_pct'] is not None
    assert report['valid_until']==args['forecast_bundle']['valid_until']


def test_refused_storage_withdraws_discretionary_action():
    from test_household_advice_arbitration import Arbitration
    params=Arbitration().args()
    args=arguments(quality='unavailable',reason='source_gap')
    option=params['candidate_scenarios'][0]
    for key in ('bundle_id','input_snapshot_id','scenario_id'):
        option[key]=args['forecast_bundle'][key]
    args.update(candidate_scenarios=[option],capability_registry=params['capability_registry'],
                policy={'approved':True,'scenario_preference':[option['scenario_id']]})
    assert coordinate_advice(**args,_replay_v2=True)['suggestions']
    report=coordinate_advice(**args)
    assert report['suggestions']==[] and report['scenario_id'] is None
    assert 'storage_forecast_unavailable' in report['reasons']


def test_first_storage_runtime_is_a_pair_not_a_mix_and_match(tmp_path):
    from household.state_advice_originals import FIRST_STORAGE_RUNTIME,prepare_advice_original,replay_advice_original
    from household.codec import identity
    from test_household_state_advice_originals import made
    from copy import deepcopy
    state,context,_,_=made(tmp_path)
    original=prepare_advice_original(state,policy_context=context,previous_state=None)
    for keys in (tuple(FIRST_STORAGE_RUNTIME), ('advisories.py',), ('state_advice_originals.py',)):
        value=deepcopy(original)
        value['runtime_manifest']['state_contracts.py'] = PRE_BINDING_CONTRACT
        value['runtime_manifest'].pop('advice/policy.py')
        value['runtime_manifest'].update({key:FIRST_STORAGE_RUNTIME[key] for key in keys})
        value['evidence_id']=identity({k:v for k,v in value.items() if k!='evidence_id'})
        if len(keys)==2:
            assert replay_advice_original(value,state=state)==state['advisories']
        else:
            with pytest.raises(ValueError,match='context/runtime differs'):
                replay_advice_original(value,state=state)


def test_v2_replay_preserves_original_age_and_hysteresis_behavior():
    args=arguments(quality='unavailable',reason='out_of_support')
    before=coordinate_advice(**args,_replay_v2=True)
    assert before['outlook']['minimum_soc_pct'] is not None
    assert coordinate_advice(**args)['outlook']['minimum_soc_pct'] is None
