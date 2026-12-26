"""Conditional 72-hour extension of the selected energy graph for qualification.

Read original selected PV intervals and the original load/profile/configuration.
Reuse the existing integrator, preserve near-term parity, and never extend thermal
dynamics or publish/select a model. No provider acquisition, new fit or transport.
"""
from datetime import timedelta
from math import isclose,isfinite
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_contracts import validate_household_state
from .forecast_views import select_state_product
from .forecast_graph import evaluate_forecast_products
from household_profiled_storage import storage_steps,storage_turns,storage_point_intervals

SCHEMA='earthship-multiday-energy-candidate/v1'


def _summaries(storage,origin,cutoff,native_points):
    # Keep the integration grid private to this evaluation. The hourly energy
    # totals stay on their original grid, even if the lowest SoC was earlier.
    result={}
    start=clock(origin)
    for horizon in (24,48,72):
        end=start+timedelta(hours=horizon)
        points=[p for p in native_points if clock(p['at'])<=end]
        last=storage['trajectory'][horizon-1]
        if clock(points[-1]['at'])!=end or points[-1]['soc_pct']!=last['nominal_soc_pct']:
            raise ValueError('native storage endpoints differ from hourly trajectory')
        low=min(points,key=lambda r:r['soc_pct'])
        crossing=next((r['at'] for r in points if cutoff is not None and r['soc_pct']<=cutoff),None)
        result[str(horizon)]=dict(extrema_grid='pv_and_load_boundaries/v1',
            minimum_soc_pct=low['soc_pct'],minimum_at=low['at'],final_soc_pct=last['nominal_soc_pct'],
            first_cutoff_at=crossing,potential_pv_kwh=last['cumulative_potential_pv_kwh'],
            modeled_captured_pv_kwh=last['cumulative_modeled_captured_pv_kwh'],
            modeled_unaccepted_pv_kwh=last['cumulative_modeled_unaccepted_pv_kwh'],
            modeled_unserved_dc_kwh=last['cumulative_modeled_unserved_dc_kwh'],predictive_qualification='not_established')
    return result


def _cutoff_unmet_demand(inputs):
    from household_profiled_storage import project_cutoff_unmet_demand

    cutoff=inputs['discharge_floor_soc_pct']
    cumulative=project_cutoff_unmet_demand(steps=inputs['pv_steps'],load_forecast=inputs['load'],
        discharge_floor_soc_pct=cutoff,**inputs['storage_initial'])
    return dict(schema='earthship-cutoff-unmet-demand/v1',discharge_floor_soc_pct=cutoff,
        unit='kWh',physical_scope='inverter_dc_input',
        policy='array_potential_offsets_demand_then_storage_discharges_only_above_floor',
        predictive_qualification='not_established',
        cumulative_modeled_unserved_dc_kwh={
            str(h):cumulative[h-1] for h in (24,48,72)
        })


def evaluate_multiday_energy(*,state,load_source,now,runtime_id,cache,guard,cutoff_soc_pct=None,forecast_snapshot=None):
    from household_ac_load_model import project_load,replay_profile
    from household_ac_load_extension import project_load as project_extended_load
    from household_profiled_storage import simulate_profiled_storage
    from .energy_configuration import PreparedEnergyConfiguration,project_energy_configuration
    if not isinstance(runtime_id,str) or not DIGEST.fullmatch(runtime_id):raise ValueError('pinned candidate runtime required')
    if cutoff_soc_pct is not None and (type(cutoff_soc_pct) not in (int,float) or not isfinite(cutoff_soc_pct) or not 0<=cutoff_soc_pct<=100):
        raise ValueError('explicit bounded cutoff threshold required')
    guard();s=validate_household_state(state,now=now);bundle=s['forecast']
    reference_snapshot=s['snapshot']
    if forecast_snapshot is not None:
        from .state_fields import restore_shared_snapshot
        restore_shared_snapshot(forecast_snapshot);reference_snapshot=forecast_snapshot
        if (bundle is None or reference_snapshot['snapshot_id']!=bundle['input_snapshot_id'] or
                clock(reference_snapshot['known_at'])>clock(bundle['origin']) or clock(reference_snapshot['as_of'])>clock(s['snapshot']['as_of']) or
                any(reference_snapshot[k]!=s['snapshot'][k] for k in ('code_revision','config_revision'))):
            raise ValueError('original forecast snapshot and current state lineage required')
    result=dict(schema=SCHEMA,state_id=s['state_id'],snapshot_id=s['snapshot']['snapshot_id'],
        bundle_id=None if bundle is None else bundle['bundle_id'],scenario_id='baseline',
        origin=None if bundle is None else bundle['origin'],evaluated_at=now,valid_until=None if bundle is None else bundle['valid_until'],
        requested_horizon_hours=72,status='unavailable',reason=None,runtime_id=runtime_id,
        pv_product_id=None,load_source_id=None,configuration_id=None,load=None,storage=None,horizons={},near_term_parity_verified=False,
        cutoff_soc_pct=cutoff_soc_pct,initial_charge_context=None,future_charge_phase='unknown',charge_completion_modeled=False,
        thermal_horizon_extended=False,physical_calibration_qualified=False,action_effects_qualified=False,
        predictive_qualification='not_established',promotion_allowed=False,automatic_actuation=False)
    if forecast_snapshot is not None:
        result.update(schema='earthship-multiday-energy-candidate/v2',forecast_input_snapshot_id=reference_snapshot['snapshot_id'])
    if cutoff_soc_pct is not None:
        result['cutoff_unmet_demand']=None
    def finish(reason=None,**values):
        guard();out={**result,**values,'reason':reason};out['candidate_id']=identity(out);return loads(canonical(out))
    if bundle is None or bundle['scenario_id']!='baseline' or bundle['input_snapshot_id']!=reference_snapshot['snapshot_id']:
        return finish('selected_baseline_unavailable')
    products={name:select_state_product(s,target=name,now=now) for name in ['potential_pv','reported_soc','household_demand','captured_pv']}
    if any(p is None or clock(p['available_at'])>clock(now) for p in products.values()):return finish('selected_energy_product_unavailable')
    pv,soc,demand,captured=[products[k] for k in ['potential_pv','reported_soc','household_demand','captured_pv']]
    semantics=[(pv,'pv_array','array_dc','kWh','interval_total'),(soc,'battery_bank','nominal_storage','percent','point'),
        (demand,'household','inverter_ac_output','kWh','interval_total'),(captured,'pv_array','modeled_capture','kWh','interval_total')]
    if any((p['entity_id'],p['physical_scope'],p['unit'],p['temporal_kind'])!=(entity,scope,unit,kind) for p,entity,scope,unit,kind in semantics):
        raise ValueError('same selected energy quantities required')
    origin=clock(bundle['origin']);end=origin+timedelta(hours=72)
    if not pv['intervals'] or clock(pv['intervals'][0]['start'])!=origin or clock(pv['intervals'][-1]['end'])<end:
        return finish('selected_pv_horizon_incomplete')
    result['pv_product_id']=pv['product_id']
    result['valid_until']=min(clock(result['valid_until']),*(clock(p['valid_until']) for p in products.values())).isoformat()
    if load_source is None:return finish('original_load_source_unavailable')
    if not isinstance(load_source,dict) or set(load_source)!={'profile','forecast','configuration'} or len(canonical(load_source))>512*1024:
        raise ValueError('bounded original load/configuration source required')
    source=loads(canonical(load_source));profile=replay_profile(source['profile']);near=source['forecast']
    if profile['model_sha256']!=demand['model_id']:raise ValueError('selected demand profile differs')
    original=project_load(profile,origin=origin,now=clock(near['assessed_at']))
    if canonical(original)!=canonical(near):raise ValueError('original issued load projection differs')
    if near['status']!='projected':return finish('original_load_projection_unavailable')
    result['valid_until']=min(clock(result['valid_until']),clock(profile['valid_until'])).isoformat()
    if clock(now)>=clock(result['valid_until']):return finish('original_load_model_expired')
    result['load_source_id']=identity(source)
    configuration=PreparedEnergyConfiguration(canonical(source['configuration']))
    config=configuration.to_dict()
    if clock(config['as_of'])>clock(reference_snapshot['as_of']) or clock(config['created_at'])>clock(reference_snapshot['known_at']):
        raise ValueError('original snapshot configuration clocks differ')
    projected=project_energy_configuration(configuration,as_of=origin)
    bank=projected['bank'];topology=projected['load_topology'];context=s['snapshot']['operating_context'].get('bank_configuration',{})
    if (bank['status']!='declared' or topology['status']!='attested' or context.get('status')!='declared'):
        return finish('original_storage_configuration_unavailable')
    if (context['source_ref']!=config['bank_source']['sha256'] or clock(context['available_at'])!=clock(config['bank_source']['available_at']) or context['epoch_id']!=bank['epoch_id'] or
            context['nominal_bank_kwh']!=bank['nominal_usable_kwh'] or
            soc['uncertainty']['assumptions'].get('nominal_bank_kwh')!=bank['nominal_usable_kwh'] or
            soc['uncertainty']['assumptions'].get('bank_epoch_id')!=bank['epoch_id']):
        raise ValueError('selected bank configuration differs')
    if any(clock(row['effective_from'])>origin or row['effective_until'] is not None and clock(row['effective_until'])<=end for row in [bank,topology]):
        return finish('configuration_does_not_cover_requested_horizon')
    result['configuration_id']=config['configuration_sha256']
    if soc['initial_value'] is None:return finish('selected_initial_soc_unavailable')
    phases=[v for k,v in reference_snapshot['fields'].items() if k=='energy/charge_controller/phase/source_update_context']
    result['initial_charge_context']=None if not phases else phases[0]
    steps=storage_steps(pv['intervals'],origin=origin,hours=72)
    selected=dict(profile=profile,original_load_assessment=near['assessed_at'],origin=bundle['origin'],pv_steps=steps,
        storage_initial=dict(initial_soc_pct=soc['initial_value'],nominal_bank_kwh=bank['nominal_usable_kwh']))
    selected['discharge_floor_soc_pct']=cutoff_soc_pct
    def storage_projection(d):
        value=simulate_profiled_storage(steps=d['pv_steps'],load_forecast=d['load'],
            include_native_points=True,**d['storage_initial'])
        native=value.pop('native_points')
        near_end=clock(d['origin'])+timedelta(hours=24)
        near_turns=storage_turns([p for p in native if clock(p['at'])<=near_end])
        return dict(storage=value,near_turns=near_turns,
                    horizons=_summaries(value,d['origin'],d['discharge_floor_soc_pct'],native))

    models=dict(load=dict(model_id='existing_AC_profile_72h/v2',runtime_id=runtime_id,dependencies=['profile','origin','original_load_assessment'],
        evaluate=lambda d:project_extended_load(d['profile'],origin=clock(d['origin']),now=clock(d['original_load_assessment']),horizon_hours=72)),
        storage=dict(model_id='existing_nominal_profiled_storage_72h/v3',runtime_id=runtime_id,dependencies=['pv_steps','storage_initial','load','origin','discharge_floor_soc_pct'],
            evaluate=storage_projection))
    if cutoff_soc_pct is not None:
        models['cutoff_unmet_demand']=dict(model_id='earthship-cutoff-unmet-demand/v1',runtime_id=runtime_id,
            dependencies=['pv_steps','storage_initial','load','discharge_floor_soc_pct'],evaluate=_cutoff_unmet_demand)
    computed=evaluate_forecast_products(selected_inputs=selected,initial_state={},scenarios=[dict(scenario_id='baseline',inputs={})],
        configuration={},models=models,cache=cache,guard=guard)['baseline']
    if any(row['status']!='available' for row in computed.values()):return finish('multiday_graph_unavailable')
    load=computed['load']['value'];storage=computed['storage']['value']['storage']
    # A legacy issue has only hourly points. For newer products also
    # require exact native extrema and crossing times in the shared prefix.
    near=dict(trajectory=storage['trajectory'][:24])
    if len(soc['intervals'])!=24:
        near['native_turns']=computed['storage']['value']['near_turns']
    expected=storage_point_intervals(near,bundle['origin'])
    if len(soc['intervals'])!=len(expected) or any(
            clock(r['start'])!=clock(p['start']) or clock(r['end'])!=clock(p['end'])
            or not isclose(r['value'],p['value'],rel_tol=0,abs_tol=1e-8)
            for r,p in zip(soc['intervals'],expected)):
        return finish('near_term_storage_parity_failed')
    if len(demand['intervals'])!=24 or any(
            clock(r['start'])!=origin+timedelta(hours=i) or clock(r['end'])!=origin+timedelta(hours=i+1)
            or not isclose(r['value'],load['trajectory'][i]['ac_kwh'],rel_tol=0,abs_tol=1e-8)
            for i,r in enumerate(demand['intervals'])):
        return finish('near_term_storage_parity_failed')
    if len(captured['intervals'])!=24:return finish('near_term_storage_parity_failed')
    prior=0.
    for i,(row,point) in enumerate(zip(captured['intervals'],storage['trajectory'][:24])):
        total=point['cumulative_modeled_captured_pv_kwh']
        if (clock(row['start'])!=origin+timedelta(hours=i) or clock(row['end'])!=origin+timedelta(hours=i+1)
                or not isclose(row['value'],total-prior,rel_tol=0,abs_tol=1e-8)):
            return finish('near_term_storage_parity_failed')
        prior=total
    if cutoff_soc_pct is not None:
        result['cutoff_unmet_demand']=computed['cutoff_unmet_demand']['value']
    return finish(status='conditional',load=load,storage=storage,near_term_parity_verified=True,horizons=computed['storage']['value']['horizons'])
