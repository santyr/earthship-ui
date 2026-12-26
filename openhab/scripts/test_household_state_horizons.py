"""Multiday numerical/lineage fixtures; no production forecast or fit selection."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from math import fsum
import pytest
from household.codec import identity,canonical
from household.forecast_contracts import seal_product,seal_bundle
from household_ac_load_model import fit_profile,project_load
from household_profiled_storage import simulate_profiled_storage
from test_household_state_calendar_pv import state_at
from test_household_energy_configuration import BANK,TOPOLOGY
from household.energy_configuration import prepare_energy_configuration
import json

ORIGIN=datetime(2026,10,31,12,tzinfo=timezone.utc)


def case(*,hours=72,initial=80.,pv=None,delayed_sun=False):
    cutoff=ORIGIN.replace(hour=6)
    rows=[]
    for i in range(72):
        at=cutoff-timedelta(hours=72-i)
        rows.append(dict(start=at.isoformat(),end=(at+timedelta(hours=1)).isoformat(),known_ac_kwh=.4,covered_seconds=3600))
    profile=fit_profile(hourly_rows=rows,training_end=cutoff,trained_at=cutoff+timedelta(hours=1))
    assessment=ORIGIN+timedelta(seconds=1)
    near=project_load(profile,origin=ORIGIN,now=assessment)
    state=state_at(ORIGIN.isoformat(),hours,value=0.)
    configuration=prepare_energy_configuration(bank_config_raw=json.dumps(BANK),ac_policy_raw=json.dumps(TOPOLOGY),bank_available_at=ORIGIN,topology_available_at=ORIGIN,as_of=ORIGIN,created_at=ORIGIN).to_dict()
    snapshot=state['snapshot'];snapshot['operating_context']['bank_configuration']=dict(status='declared',epoch_id='discover_4_module_2026',nominal_bank_kwh=20.48,source_ref=configuration['bank_source']['sha256'],available_at=snapshot['known_at'])
    snapshot['snapshot_id']=identity({k:v for k,v in snapshot.items() if k!='snapshot_id'})
    template=state['forecast']['products'][0]
    template['input_snapshot_id']=snapshot['snapshot_id']
    for i,row in enumerate(template['intervals']):row['value']=0. if pv is None else pv[i]
    def product(**values):
        return seal_product({**{k:v for k,v in template.items() if k not in ('schema','product_id')},**values})
    if delayed_sun:
        row=template['intervals'][0]
        half=(ORIGIN+timedelta(minutes=30)).isoformat()
        template['intervals'][:1]=[dict(row,end=half,value=0.),dict(row,start=half)]
    potential=product()
    steps=[dict(start=r['start'],end=r['end'],potential_pv_kwh=r['value']) for r in potential['intervals'][:24+int(delayed_sun)]]
    storage=simulate_profiled_storage(steps=steps,initial_soc_pct=initial,nominal_bank_kwh=20.48,load_forecast=near,include_native_points=delayed_sun)
    from household_profiled_storage import storage_point_intervals,storage_turns
    if delayed_sun:storage['native_turns']=storage_turns(storage.pop('native_points'))
    demand=product(target='household_demand',entity_id='household',physical_scope='inverter_ac_output',unit='kWh',
        intervals=[dict(start=(ORIGIN+timedelta(hours=i)).isoformat(),end=r['at'],value=r['ac_kwh']) for i,r in enumerate(near['trajectory'])],
        horizon_end=near['trajectory'][-1]['at'],model_id=profile['model_sha256'])
    soc=product(target='reported_soc',entity_id='battery_bank',physical_scope='nominal_storage',unit='percent',temporal_kind='point',initial_value=initial,
        uncertainty=dict(qualification='provisional',assumptions=dict(nominal_bank_kwh=20.48,charge_completion_modeled=False,bank_epoch_id='discover_4_module_2026')),
        intervals=storage_point_intervals(storage,ORIGIN.isoformat()),
        horizon_end=near['trajectory'][-1]['at'])
    prior=0.;captured=[]
    for i,r in enumerate(storage['trajectory']):
        captured.append(dict(start=(ORIGIN+timedelta(hours=i)).isoformat(),end=r['at'],value=r['cumulative_modeled_captured_pv_kwh']-prior));prior=r['cumulative_modeled_captured_pv_kwh']
    capture=product(target='captured_pv',physical_scope='modeled_capture',intervals=captured,horizon_end=near['trajectory'][-1]['at'])
    bundle=state['forecast'];state['forecast']=seal_bundle({**{k:v for k,v in bundle.items() if k not in ('schema','bundle_id')},'input_snapshot_id':snapshot['snapshot_id'],'products':[potential,demand,soc,capture]})
    state['applicability'].update(current_snapshot_id=snapshot['snapshot_id'],
                                  forecast_input_snapshot_id=snapshot['snapshot_id'], same_snapshot=True)
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    return state,dict(profile=profile,forecast=near,configuration=configuration)


def evaluate(state,source,**options):
    from household.multiday_energy import evaluate_multiday_energy
    return evaluate_multiday_energy(state=state,load_source=source,now=state['published_at'],runtime_id='c'*64,cache={},guard=lambda:None,cutoff_soc_pct=10.,**options)


def rebind_snapshot(state):
    snapshot=state['snapshot'];snapshot['snapshot_id']=identity({k:v for k,v in snapshot.items() if k!='snapshot_id'})
    state['forecast']['products']=[seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},'input_snapshot_id':snapshot['snapshot_id']}) for p in state['forecast']['products']]
    state['forecast']=seal_bundle({**{k:v for k,v in state['forecast'].items() if k not in ('schema','bundle_id')},'input_snapshot_id':snapshot['snapshot_id']})
    state['applicability'].update(current_snapshot_id=snapshot['snapshot_id'],
                                  forecast_input_snapshot_id=snapshot['snapshot_id'], same_snapshot=True)
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})


def test_24h_cannot_claim_72h():
    state,source=case(hours=24);before=deepcopy(state)
    result=evaluate(state,source)
    assert result['status']=='unavailable' and result['reason']=='selected_pv_horizon_incomplete'
    assert result['storage'] is None and state==before


def test_missing_future_not_zero_pv():
    state,source=case();pv=state['forecast']['products'][0]
    pv['intervals'].pop(30)
    # A resealed discontinuity is invalid, not a zero-energy future hour.
    with pytest.raises(ValueError):evaluate(state,source)


def test_later_storm_after_partial_recharge():
    pv=[.6]*12+[0.]*60;state,source=case(initial=40.,pv=pv)
    result=evaluate(state,source)
    assert result['status']=='conditional' and len(result['storage']['trajectory'])==72
    assert result['horizons']['24']['minimum_soc_pct']>result['horizons']['72']['minimum_soc_pct']
    assert result['horizons']['72']['modeled_unserved_dc_kwh']>0
    assert result['horizons']['72']['first_cutoff_at'] is not None


def test_bright_interval_recovers_storage_without_erasing_prior_cutoff():
    state,source=case(initial=20.,pv=[0.]*62+[4.]*10)
    result=evaluate(state,source);last=result['horizons']['72']
    assert last['final_soc_pct']>90 and last['minimum_soc_pct']==0
    assert last['first_cutoff_at'] is not None and last['modeled_unserved_dc_kwh']>0
    storage=result['storage']
    assert storage['potential_pv_kwh']==pytest.approx(storage['modeled_captured_pv_kwh']+storage['modeled_unaccepted_pv_kwh'])
    assert all(0<=r['nominal_energy_kwh']<=20.48 for r in storage['trajectory'])


def test_taper_state_carried_across_steps():
    state,source=case(initial=95.,pv=[.8]*72)
    result=evaluate(state,source)
    # This nominal baseline has no qualified taper kernel. It must never invent
    # a completion event, extra capacity or future copies of an initial phase.
    assert result['charge_completion_modeled'] is False
    assert result['future_charge_phase']=='unknown'
    assert result['initial_charge_context'] is None
    assert result['storage']['trajectory'][23]['nominal_soc_pct']==100
    assert result['storage']['trajectory'][24]['nominal_soc_pct']==100
    assert result['action_effects_qualified'] is False and result['promotion_allowed'] is False


def test_dst_horizon_is_elapsed_hours():
    state,source=case();result=evaluate(state,source)
    end=datetime.fromisoformat(result['storage']['trajectory'][-1]['at'])
    assert end-ORIGIN==timedelta(hours=72)
    assert result['load']['horizon_hours']==72 and len(result['load']['trajectory'])==72
    assert result['load']['trajectory'][:24]==source['forecast']['trajectory']
    assert result['load']['model_valid_until']==source['forecast']['model_valid_until']


def test_old_load_projection_is_unchanged_and_unsupported_horizons_refuse():
    from household_ac_load_extension import project_load as extended
    _,source=case();profile=source['profile'];before=deepcopy(profile)
    same=extended(profile,origin=ORIGIN,now=ORIGIN+timedelta(seconds=1),horizon_hours=24)
    assert same==source['forecast'] and same['schema']=='earthship-ac-load-forecast/v1' and profile==before
    for horizon in (True,0,25,48,120):
        with pytest.raises(ValueError):extended(profile,origin=ORIGIN,now=ORIGIN,horizon_hours=horizon)


def test_prefix_parity_and_original_input_custody():
    state,source=case(pv=[.5]*72);before=deepcopy((state,source));cache={};calls=[]
    from household.multiday_energy import evaluate_multiday_energy
    options=dict(state=state,load_source=source,now=state['published_at'],runtime_id='c'*64,cache=cache,guard=lambda:calls.append(1),cutoff_soc_pct=10.)
    first=evaluate_multiday_energy(**options);cached=deepcopy(cache);second=evaluate_multiday_energy(**options)
    assert first==second and cache==cached and len(cache)==3 and calls
    # The independent unmet-demand calculation also owns a cache entry.
    from household.codec import loads
    assert sorted(identity(loads(raw)['value']) for raw in cache.values())==sorted(
        [identity(first['load']),identity(first['cutoff_unmet_demand']),
         identity(dict(storage=first['storage'],horizons=first['horizons'],near_turns=[]))])
    assert 'native_points' not in first['storage']
    assert (state,source)==before and first['near_term_parity_verified']
    assert first['state_id']==state['state_id'] and first['bundle_id']==state['forecast']['bundle_id']
    assert first['valid_until']==state['forecast']['valid_until']
    assert first['candidate_id']==identity({k:v for k,v in first.items() if k!='candidate_id'})


def test_missing_or_foreign_load_and_changed_near_term_are_not_promoted():
    state,source=case()
    assert evaluate(state,None)['reason']=='original_load_source_unavailable'
    damaged=deepcopy(source);damaged['forecast']['trajectory'][0]['ac_kwh']=100
    with pytest.raises(ValueError):evaluate(state,damaged)
    product=state['forecast']['products'][2];product['intervals'][0]['value']=99.
    product=seal_product({k:v for k,v in product.items() if k not in ('schema','product_id')})
    state['forecast']['products'][2]=product
    state['forecast']=seal_bundle({k:v for k,v in state['forecast'].items() if k not in ('schema','bundle_id')})
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    result=evaluate(state,source)
    assert result['reason']=='near_term_storage_parity_failed' and result['storage'] is None


def test_expired_or_withdrawn_selected_inputs_do_not_renew():
    from household.multiday_energy import evaluate_multiday_energy
    state,source=case()
    result=evaluate_multiday_energy(state=state,load_source=source,now=state['forecast']['valid_until'],runtime_id='c'*64,cache={},guard=lambda:None)
    assert result['status']=='unavailable' and result['storage'] is None
    assert result['valid_until']==state['forecast']['valid_until']
    state['applicability']['products']={'potential_pv':{'available':False}}
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    assert evaluate(state,source)['storage'] is None


def test_selected_intervals_split_at_load_boundaries_conserve_energy():
    from household.multiday_energy import storage_steps
    end=ORIGIN+timedelta(hours=72)
    rows=[dict(start=ORIGIN.isoformat(),end=(ORIGIN+timedelta(minutes=30)).isoformat(),value=.5)]
    rows += [dict(start=(ORIGIN+timedelta(hours=i,minutes=30)).isoformat(),end=(ORIGIN+timedelta(hours=i+1,minutes=30)).isoformat(),value=1.) for i in range(71)]
    rows.append(dict(start=(end-timedelta(minutes=30)).isoformat(),end=end.isoformat(),value=.5))
    steps=storage_steps(rows,origin=ORIGIN,hours=72)
    assert len(steps)==144 and fsum(r['potential_pv_kwh'] for r in steps)==pytest.approx(72.)
    assert steps[0]['potential_pv_kwh']==.5 and steps[1]['potential_pv_kwh']==.5


def test_multiday_kernel_cannot_consume_a_relabelled_24_hour_load():
    _,source=case();load=deepcopy(source['forecast']);load.update(schema='earthship-ac-load-forecast/v2',horizon_hours=72)
    load['forecast_sha256']=identity({k:v for k,v in load.items() if k!='forecast_sha256'})
    with pytest.raises(ValueError):simulate_profiled_storage(steps=[],initial_soc_pct=80,nominal_bank_kwh=20.48,load_forecast=load)


def test_daily_pv_total_cannot_invent_an_intraday_storage_path():
    from household.multiday_energy import storage_steps
    with pytest.raises(ValueError):storage_steps([dict(start=ORIGIN.isoformat(),end=(ORIGIN+timedelta(hours=72)).isoformat(),value=72.)],origin=ORIGIN,hours=72)


@pytest.mark.parametrize('damage',['bank_end','topology_end','bank_source','profile_source','future_configuration'])
def test_multiday_configuration_and_profile_support_are_bound_to_originals(damage):
    state,source=case()
    configuration=source['configuration']
    if damage in ('bank_end','topology_end'):
        key='bank_source' if damage=='bank_end' else 'load_topology_source';body=json.loads(configuration[key]['raw'])
        if damage=='bank_end':body['epochs'][1]['end_local_date_exclusive']='2026-11-02'
        else:body['topology']['effective_until']=(ORIGIN+timedelta(hours=48)).isoformat()
        from hashlib import sha256
        raw=json.dumps(body);configuration[key]['raw']=raw;configuration[key]['sha256']=sha256(raw.encode()).hexdigest()
        if damage=='bank_end':
            state['snapshot']['operating_context']['bank_configuration']['source_ref']=configuration[key]['sha256']
            rebind_snapshot(state)
        configuration['configuration_sha256']=identity({k:v for k,v in configuration.items() if k!='configuration_sha256'})
        assert evaluate(state,source)['reason']=='configuration_does_not_cover_requested_horizon'
    else:
        if damage=='bank_source':
            state['snapshot']['operating_context']['bank_configuration']['nominal_bank_kwh']=40.96;rebind_snapshot(state)
        elif damage=='profile_source':source['profile']['model_sha256']='a'*64
        else:configuration['created_at']=(ORIGIN+timedelta(seconds=10)).isoformat();configuration['configuration_sha256']=identity({k:v for k,v in configuration.items() if k!='configuration_sha256'})
        with pytest.raises(ValueError):evaluate(state,source)


def test_original_configuration_collected_before_issue_keeps_its_actual_clocks():
    state,source=case();config=source['configuration'];at=(ORIGIN-timedelta(seconds=7)).isoformat()
    config.update(as_of=at,created_at=at)
    for key in ('bank_source','load_topology_source'):config[key]['available_at']=at
    config['configuration_sha256']=identity({k:v for k,v in config.items() if k!='configuration_sha256'})
    state['snapshot']['operating_context']['bank_configuration']['available_at']=at;rebind_snapshot(state)
    before=deepcopy(source);result=evaluate(state,source)
    assert result['status']=='conditional' and source==before


def test_changed_capture_curve_is_not_hidden_by_soc_prefix_parity():
    state,source=case(pv=[1.]*72);p=state['forecast']['products'][3];p['intervals'][0]['value']+=.5
    state['forecast']['products'][3]=seal_product({k:v for k,v in p.items() if k not in ('schema','product_id')})
    state['forecast']=seal_bundle({k:v for k,v in state['forecast'].items() if k not in ('schema','bundle_id')})
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    assert evaluate(state,source)['reason']=='near_term_storage_parity_failed'


def test_initial_float_context_is_retained_without_a_future_phase_schedule():
    from household.state_fields import normalize_observation
    from household.power_snapshot import CHARGER_MAPPING
    state,source=case(initial=95.,pv=[.8]*72)
    key='energy/charge_controller/phase/source_update_context'
    spec=dict(key=key,kind='derived_estimate',value_type='enum',unit='enum',source_id='charger_phase',source_epoch=CHARGER_MAPPING,
        hardware_epoch=None,mapping_epoch=CHARGER_MAPPING,transform_version='charger_stage_context/v1',temporal_kind='enum_state',max_age_seconds=120,enum_values=['bulk','absorption','float'])
    raw=dict(value='float',source_id='charger_phase',source_ref='f'*64,source_epoch=CHARGER_MAPPING,dependencies=[CHARGER_MAPPING,'f'*64],
        observed_at=(ORIGIN-timedelta(seconds=5)).isoformat(),received_at=(ORIGIN-timedelta(seconds=1)).isoformat(),valid_until=(ORIGIN+timedelta(seconds=115)).isoformat())
    phase=normalize_observation(raw,field_spec=spec,available_at=ORIGIN.isoformat())
    state['snapshot']['fields'][key]=phase;rebind_snapshot(state);before=deepcopy(state)
    result=evaluate(state,source)
    assert result['status']=='conditional' and result['initial_charge_context']==phase
    assert result['initial_charge_context']['kind']=='derived_estimate'
    assert result['future_charge_phase']=='unknown' and result['charge_completion_modeled'] is False
    assert result['promotion_allowed'] is False and state==before


def test_between_hour_cutoff_matches_item_analytics_and_multiday_prefix():
    from household.state_views import openhab_projection
    from household.state_analytics import analytics_projection
    state,source=case(initial=11.,pv=[1.]*72,delayed_sun=True)
    result=evaluate(state,source)
    assert result['near_term_parity_verified']
    assert result['cutoff_unmet_demand']['cumulative_modeled_unserved_dc_kwh']['24']>0
    earliest=(ORIGIN+timedelta(minutes=30)).isoformat()
    item=openhab_projection(state,now=state['published_at'],version=2)
    assert item['minimum_at']==earliest and item['minimum_soc_pct']<10
    analytics=analytics_projection(state)['storage']
    assert analytics['minimum_at']==earliest and analytics['minimum']==item['minimum_soc_pct']
    for h in result['horizons'].values():
        assert h['minimum_at']==h['first_cutoff_at']==earliest
        assert h['minimum_soc_pct']==item['minimum_soc_pct']
    assert all(p['nominal_soc_pct']>11 for p in result['storage']['trajectory'])
    soc=next(p for p in state['forecast']['products'] if p['target']=='reported_soc')
    soc['intervals'][0]['value']+=.01
    rebind_snapshot(state)
    assert evaluate(state,source)['reason']=='near_term_storage_parity_failed'
