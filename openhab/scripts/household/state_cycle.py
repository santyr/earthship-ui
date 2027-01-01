"""Same-issue shadow assembly from the existing cycle's verified outputs.

No independent acquisition or numerical recomputation. The existing cycle remains
operational until parity and retirement gates approve an ownership switch.
"""
from datetime import timedelta
from .codec import identity,canonical,loads
from .state_fields import clock
from .state_sources import snapshot_from_legacy
from .forecast_contracts import seal_product,seal_bundle
from .state_publication import assemble_household_state,publish_household_state,read_current

THERMAL_FORCING_PROJECTION='selected_thermal_forcing/v1'


def _selected_thermal_forcings(capture):
    """Project literal consumed forcings; never run a thermal/weather model."""
    from .frozen_weather import _read_projection,_remember_projection
    from native_thermal_artifact import fit_profile
    import native_thermal_forecast as native
    context=capture.get('weather_conditioning')
    if context is not None and 'weather_parent' not in capture and context.get('schema')!='earthship-thermal-weather-context/v2':
        # Old fitted corrections do not retain their materialized predictions.
        # Re-evaluating that model here would be a second numerical operation.
        return None
    key=canonical(capture);encoded=_read_projection('thermal_forcing',key)
    if encoded is not None:return loads(encoded)
    issue=clock(capture['issued_at']);available=clock(capture['inputs_available_at'])
    inputs=capture['inputs'];initial=capture['output']['initial']
    profile=fit_profile(capture['candidate']['fit'])
    actions=native._origin_actions(inputs['action_snapshot'],issue,allow_removed=profile['joint'], weather_only=profile.get('weather_only',False))
    rows=native._forecast_forcing(inputs['forecast'],issue,available,actions)
    if 'weather_parent' in capture:
        from .common_thermal_weather import conditioned_forcings
        rows=conditioned_forcings(rows,capture['weather_parent']['prefix'],issue=issue,initial_outdoor_f=initial['outdoor_f'])
    elif context is not None:
        from .production_weather_conditioning import apply_conditioning
        rows=apply_conditioning(rows,context,issue=issue,available=available,initial_outdoor_f=initial['outdoor_f'])
    value=dict(context_id=identity(dict(capture_sha256=capture['capture_sha256'],projection=THERMAL_FORCING_PROJECTION)),
        forcings=[dict(at=r.at.isoformat(),outdoor_f=r.outdoor_f,radiation_wm2=r.radiation_wm2) for r in rows])
    _remember_projection('thermal_forcing',key,canonical(value))
    return value

def _receipt(value):
    if identity({k:v for k,v in value.items() if k!='receipt_sha256'})!=value.get('receipt_sha256'):raise ValueError('original receipt integrity differs')

def bundle_from_energy(*,snapshot,energy,plan,component=None,profiled=None,available_at=None,component_required=False,weather_view=None,weather_status=None,extended_pv=None,extended_pv_status=None):
    _receipt(plan);_receipt(energy)
    if energy['inputs']['plan_receipt_sha256']!=plan['receipt_sha256'] or energy['inputs']['plan_document_sha256']!=identity(plan):raise ValueError('energy parent differs')
    pv=energy['output']['array_pv'];storage=energy['output']['nominal_storage'];origin=pv['origin'];model_id='current_load_raw_pv';steps=pv.get('steps',[])
    parent=[energy['receipt_sha256'],plan['receipt_sha256']];computed=energy['inputs']['assessed_at'];load_rows=None
    if profiled is not None:
        _receipt(profiled)
        if profiled['inputs']['original_energy_receipt_sha256']!=energy['receipt_sha256'] or profiled['inputs']['original_energy_document_sha256']!=identity(energy) or profiled['inputs']['plan_receipt_sha256']!=plan['receipt_sha256']:raise ValueError('profiled parent differs')
        out=profiled['output']
        if clock(out['issued_at'])!=clock(origin):raise ValueError('mixed profiled issue')
        storage=out['profiled_storage'] or {'status':'unavailable','reason':out['reason']}
        load_rows=out['load_forecast'];computed=profiled['inputs']['assessed_at'];parent.append(profiled['receipt_sha256']);model_id='retained_profiled_load_raw_pv'
    if component is not None:
        _receipt(component)
        if component['inputs']['original_energy_receipt_sha256']!=energy['receipt_sha256'] or component['inputs']['plan_receipt_sha256']!=plan['receipt_sha256']:raise ValueError('selected component parent differs')
        out=component['output']
        if clock(out['issued_at'])!=clock(origin):raise ValueError('mixed component issue')
        steps=out['steps'];storage=out['profiled_storage'];computed=component['inputs']['assessed_at'];parent.append(component['receipt_sha256']);model_id=out['calibration_model_sha256']
        load_rows=component['inputs']['context']['prepared']['load_forecast']
    if component_required and component is None:
        steps=[];storage={'status':'unavailable','reason':'selected_component_pending'};model_id='selected_component_pending'
    selection_id=identity({'policy':'selected_cycle_receipts/v1','parents':parent,'model_id':model_id})
    until=(clock(origin)+timedelta(minutes=15)).isoformat();end=(clock(origin)+timedelta(hours=24)).isoformat();sid=snapshot['snapshot_id']
    load_until=until
    if profiled is not None and component is None:
        profile=profiled['inputs'].get('load_source')
        limit=None if profile is None else profile['artifact']['profile'].get('valid_until')
        if limit is not None:load_until=min(clock(until),clock(limit)).isoformat()
    products=[];statuses={}
    def product(target,entity,scope,unit,kind,intervals,quality,reason,model,initial_value=None,product_parents=None,computed_at=None):
        products.append(seal_product(dict(target=target,entity_id=entity,physical_scope=scope,unit=unit,temporal_kind=kind,
          origin=origin,computed_at=computed_at or computed,available_at=available_at or computed,valid_until=load_until if target in ('reported_soc','captured_pv','household_demand') else until,horizon_end=intervals[-1]['end'] if intervals else end,input_snapshot_id=sid,
          scenario_id='baseline',parent_ids=parent if product_parents is None else product_parents,model_id=model,feature_set_id=identity({'legacy_input_snapshot':plan['inputs']['snapshot']['snapshot_id']}),
          configuration_id=snapshot['config_revision'],initial_value=initial_value,quality=quality,reason=reason,intervals=intervals,uncertainty={'qualification':'provisional','assumptions':({'nominal_bank_kwh':storage.get('nominal_bank_kwh'),'charge_completion_modeled':False,'bank_epoch_id':snapshot['operating_context'].get('bank_configuration',{}).get('epoch_id')} if target in ('reported_soc','captured_pv') else {})})))
    if steps:
        pv_intervals=[{'start':r['start'],'end':r['end'],'value':r['potential_pv_kwh']} for r in steps]
        pv_parents=parent;pv_computed=computed
        if extended_pv is not None:
            if component is None:raise ValueError('selected component required for extended PV')
            if weather_view is not None and extended_pv['inputs']['weather_selection']['weather_id']!=weather_view['weather_id']:raise ValueError('extended PV belongs to another weather selection')
            if extended_pv.get('schema')=='earthship-selected-extended-pv-receipt/v2':
                from .extended_pv_backbone import validate as validate_extended
            else:
                from .extended_pv import validate as validate_extended
            validate_extended(extended_pv,component=component,now=available_at or computed)
            pv_intervals+=extended_pv['output']['intervals']
            pv_parents=[*parent,extended_pv['receipt_sha256']]
            pv_computed=max(clock(computed),clock(extended_pv['output'].get('computed_at',extended_pv['inputs']['assessed_at']))).isoformat()
            selection_id=identity({'near_term_selection_id':selection_id,'extended_pv_receipt':extended_pv['receipt_sha256']})
        product('potential_pv','pv_array','array_dc','kWh','interval_total',pv_intervals,'conditional',None,model_id,product_parents=pv_parents,computed_at=pv_computed)
        from .forecast_views import remaining_local_day_intervals
        pv_product_id=products[-1]['product_id']
        remaining=remaining_local_day_intervals(products[-1]['intervals'],origin=origin,timezone='America/Denver',distribution='uniform_within_native_step')
        if remaining is not None:product('remaining_day_potential_pv','pv_array','array_dc','kWh','interval_total',remaining,'conditional',None,model_id,product_parents=[pv_product_id],computed_at=pv_computed)
        statuses['pv']={'available':True,'reason':None}
    else:statuses['pv']={'available':False,'reason':'array_potential_unavailable'}
    if storage.get('status')=='conditional_nominal_simulation':
        initial=origin;rows=[]
        for row in storage['trajectory']:
            rows.append({'start':initial,'end':row['at'],'value':row['nominal_soc_pct']});initial=row['at']
        product('reported_soc','battery_bank','nominal_storage','percent','point',rows,'conditional',None,model_id,initial_value=storage['initial_soc_pct'])
        captured=[];start=origin;last=0.
        for r in storage['trajectory']:
            value=r['cumulative_modeled_captured_pv_kwh'];captured.append({'start':start,'end':r['at'],'value':value-last});start=r['at'];last=value
        product('captured_pv','pv_array','modeled_capture','kWh','interval_total',captured,'conditional',None,model_id)
        statuses['storage']={'available':True,'reason':None}
    else:statuses['storage']={'available':False,'reason':storage.get('reason') or 'storage_unavailable'}
    if load_rows is None and storage.get('status')=='conditional_nominal_simulation' and 'household_ac_load_w_assumption' in storage:
        load_rows={'status':'projected','trajectory':[{'at':r['at'],'mean_ac_w':storage['household_ac_load_w_assumption']} for r in storage['trajectory']]}
    if load_rows and load_rows['status']=='projected':
        start=origin;rows=[]
        for row in load_rows['trajectory']:
            rows.append({'start':start,'end':row['at'],'value':row['mean_ac_w']*(clock(row['at'])-clock(start)).total_seconds()/3600000});start=row['at']
        product('household_demand','household','inverter_ac_output','kWh','interval_total',rows,'conditional',None,load_rows.get('model_sha256','current_ac_hold/v1'))
    weather=plan['output']['projections'].get('weather')
    if weather is not None:
        for target,field,unit in [('outdoor_temperature','outdoor_f','degF'),('solar_radiation','radiation_wm2','W/m2')]:
            rows=[];start=origin
            for row in weather['forcings']:
                rows.append({'start':start,'end':row['at'],'value':row[field]});start=row['at']
            product(target,'outdoor','selected_thermal_forcing',unit,'point',rows,'conditional',None,weather['weather_context_sha256'],computed_at=plan['inputs']['now'])
        statuses['weather']={'available':True,'reason':None}
    else:statuses['weather']={'available':False,'reason':'weather_unavailable'}
    if extended_pv_status is not None:
        if (not isinstance(extended_pv_status,dict) or set(extended_pv_status)!={'available','reason'}
                or type(extended_pv_status['available']) is not bool
                or extended_pv_status['available']!=(extended_pv is not None)
                or extended_pv_status['available']!=(extended_pv_status['reason'] is None)):
            raise ValueError('explicit extended PV status required')
        statuses['extended_pv']=extended_pv_status
    if extended_pv is not None:computed=max(clock(computed),clock(extended_pv['output'].get('computed_at',extended_pv['inputs']['assessed_at']))).isoformat()
    if weather_status is not None:
        if (not isinstance(weather_status,dict) or set(weather_status)!={'available','reason'} or
                type(weather_status['available']) is not bool or weather_status['available']!=(weather_view is not None) or
                weather_status['available']!=(weather_status['reason'] is None)):
            raise ValueError('explicit selected weather detail status required')
        statuses['weather_detail']=weather_status
    thermal=plan['output']['projections'].get('thermal')
    if thermal is not None:
        body=thermal['output']
        for target,entity,field,initial in [('air_temperature','hallway','air_f',body['initial']['air_f']),('mass_temperature','mass_proxy','mass_f',body['initial']['mass_f'])]:
            rows=[];start=origin
            for row in body['trajectory']:
                rows.append({'start':start,'end':row['at'],'value':row[field]});start=row['at']
            product(target,entity,'model_state','degF','point',rows,'conditional',None,body['artifact_sha256'],initial_value=initial,computed_at=plan['inputs']['now'])
        statuses['thermal']={'available':True,'reason':None}
    else:statuses['thermal']={'available':False,'reason':'thermal_unavailable'}
    if weather_view is not None:
        # Bind to the original weather inside this plan's selected snapshot,
        # not merely a caller-provided view carrying the same origin string.
        from .weather_context import _decode_original,_context_limit
        from .weather_view import validate_weather_view
        validate_weather_view(weather_view)
        original_snapshot=plan['inputs']['snapshot']
        context=plan['inputs']['source_contexts'][original_snapshot['snapshot_id']]['weather_inputs']
        if (identity({k:v for k,v in context.items() if k!='weather_sha256'})!=context['weather_sha256'] or
                context['weather_sha256']!=original_snapshot['weather_context_sha256']):raise ValueError('selected weather context differs')
        original=_decode_original(context['original_capture'],maximum=_context_limit(context))['inputs']['forecast']
        if (weather_view['native_forecast_id']!=original['forecast_sha256'] or weather_view['native_source_id']!=original['snapshot_sha256'] or
                clock(weather_view['known_at'])!=clock(original['available_by'])):raise ValueError('weather view differs from numerical original')
        computed=max(clock(computed),clock(weather_view['computed_at'])).isoformat()
        selection_id=identity({'numerical_selection_id':selection_id,'selected_weather_id':weather_view['weather_id']})
    return seal_bundle(dict(input_snapshot_id=sid,selection_id=selection_id,scenario_id='baseline',origin=origin,
      computed_at=computed,available_at=available_at or computed,valid_until=until,products=products,component_status=statuses,
      **({} if weather_view is None else {'weather':weather_view})))

def bundle_from_independent_energy(*,snapshot,energy_snapshot,energy,available_at,weather_view=None,thermal=None,thermal_status=None,extended_pv=None,extended_pv_status=None,projection_contract=None,sunlight=None,expect_sunlight=False):
    """Bind existing independent kernels to the original common public snapshot.

    This composes retained results only. Producer/decoder qualification, frozen
    source custody and current-owner checks remain the coordinator's job.
    """
    if projection_contract not in (None,THERMAL_FORCING_PROJECTION):raise ValueError('supported independent projection contract required')
    from .energy_source_snapshot import IndependentEnergySnapshot
    from .state_fields import restore_shared_snapshot
    if not isinstance(energy_snapshot,IndependentEnergySnapshot):raise ValueError('original independent energy snapshot required')
    restore_shared_snapshot(snapshot);_receipt(energy)
    private=energy_snapshot.to_dict();source=energy_snapshot.source_receipt
    expected=snapshot_from_legacy(source['snapshot'],known_at=snapshot['known_at'],code_revision=snapshot['code_revision'],
        include_unavailable=True,source_only=True).to_dict()
    if canonical(expected)!=canonical(snapshot):raise ValueError('common snapshot differs from original independent source')
    origin=energy['issued_at'];at=clock(origin);available=clock(available_at)
    if (energy.get('schema')!='earthship-independent-component-energy/v1' or energy.get('automatic_actuation') is not False or
            energy['input_snapshot_id']!=energy_snapshot.snapshot_id or energy['source_receipt_sha256']!=source['receipt_sha256'] or
            clock(private['as_of'])!=at or not clock(snapshot['as_of'])<=clock(snapshot['known_at'])<=at or
            not at<=clock(energy['assembled_at'])<=available<=at+timedelta(seconds=85)):
        raise ValueError('same original independent energy and bounded availability required')
    until=(at+timedelta(minutes=15)).isoformat();end=(at+timedelta(hours=24)).isoformat()
    component=energy['component'];load=energy['load_forecast'];statuses=loads(canonical(energy['component_status']))
    if set(statuses)!={'pv','load','storage'}:raise ValueError('explicit independent energy domains required')
    storage=None if component is None else component['profiled_storage']
    derived=dict(pv=component is not None,load=load is not None and load['status']=='projected',
        storage=storage is not None and storage['status']=='conditional_nominal_simulation')
    if derived['storage'] and not (derived['pv'] and derived['load']):raise ValueError('profiled storage requires its selected PV and demand parents')
    for name,row in statuses.items():
        if (not isinstance(row,dict) or set(row)!={'available','reason'} or type(row['available']) is not bool or
                row['available']!=derived[name] or row['available']!=(row['reason'] is None)):
            raise ValueError('independent component availability differs')
    if component is not None:
        if (identity({k:v for k,v in component.items() if k!='output_sha256'})!=component['output_sha256'] or
                clock(component['issued_at'])!=at):raise ValueError('original selected component result differs')
    if load is not None:
        if (identity({k:v for k,v in load.items() if k!='forecast_sha256'})!=load['forecast_sha256'] or
                clock(load['origin'])!=at or load['horizon_hours']!=24):raise ValueError('original independent demand differs')
    times=dict(energy['numerical_completed_at'])
    if set(times)!={name for name in derived if derived[name]} or any(not at<=clock(t)<=clock(energy['assembled_at']) for t in times.values()):
        raise ValueError('original independent numerical completion clocks required')
    expiry={name:clock(until) for name in derived}
    if derived['pv']:
        pv_expiry=clock(energy['pv_valid_until'])
        if not at<pv_expiry<=clock(until):raise ValueError('original bounded PV expiry required')
        expiry['pv']=expiry['storage']=pv_expiry
    if derived['load']:
        load_expiry=clock(load['model_valid_until'])
        expiry['load']=min(expiry['load'],load_expiry)
        expiry['storage']=min(expiry['storage'],load_expiry)
    for name in derived:
        if derived[name] and available>=expiry[name]:
            derived[name]=False;statuses[name]=dict(available=False,reason='independent_product_expired_before_publication')
    products=[];parents=[energy['receipt_sha256'],source['receipt_sha256']]
    if extended_pv_status is not None:
        if (not isinstance(extended_pv_status,dict) or set(extended_pv_status)!={'available','reason'} or
                type(extended_pv_status['available']) is not bool or extended_pv_status['available']!=(extended_pv is not None) or
                extended_pv_status['available']!=(extended_pv_status['reason'] is None)):
            raise ValueError('explicit independent extended PV availability required')
        statuses['extended_pv']=loads(canonical(extended_pv_status))
    if extended_pv is not None:
        if not derived['pv'] or clock(extended_pv['output']['computed_at'])>available:
            raise ValueError('available original near and extended PV required')
        times['pv']=max(clock(times['pv']),clock(extended_pv['output']['computed_at'])).isoformat()
    feature=identity(dict(independent_energy_snapshot_id=energy_snapshot.snapshot_id))
    configuration=identity(dict(public_configuration=snapshot['config_revision'],energy_configuration=private['energy_configuration_sha256']))
    def product(target,entity,scope,unit,kind,rows,domain,model,*,initial=None,assumptions=None,product_parents=None,product_feature=None,product_configuration=None,product_available_at=None):
        products.append(seal_product(dict(target=target,entity_id=entity,physical_scope=scope,unit=unit,temporal_kind=kind,
            origin=origin,computed_at=times[domain],available_at=available_at if product_available_at is None else product_available_at,valid_until=expiry[domain].isoformat(),horizon_end=rows[-1]['end'] if rows else end,
            input_snapshot_id=snapshot['snapshot_id'],scenario_id='baseline',parent_ids=parents if product_parents is None else product_parents,
            model_id=model,feature_set_id=feature if product_feature is None else product_feature,configuration_id=configuration if product_configuration is None else product_configuration,quality='conditional',reason=None,intervals=rows,
            uncertainty=dict(qualification='provisional',assumptions=assumptions or {}),initial_value=initial)))
    if derived['pv']:
        rows=[dict(start=r['start'],end=r['end'],value=r['potential_pv_kwh']) for r in component['steps']]
        pv_parents=parents
        if extended_pv is not None:
            rows+=extended_pv['output']['intervals'];pv_parents=[*parents,extended_pv['receipt_sha256']]
        product('potential_pv','pv_array','array_dc','kWh','interval_total',rows,'pv',component['calibration_model_sha256'],product_parents=pv_parents)
        from .forecast_views import remaining_local_day_intervals
        remaining=remaining_local_day_intervals(rows,origin=origin,timezone='America/Denver',distribution='uniform_within_native_step')
        if remaining is not None:product('remaining_day_potential_pv','pv_array','array_dc','kWh','interval_total',remaining,'pv',component['calibration_model_sha256'],product_parents=[products[-1]['product_id']])
    if derived['load']:
        rows=[];start=origin
        for row in load['trajectory']:
            rows.append(dict(start=start,end=row['at'],value=row['ac_kwh']));start=row['at']
        product('household_demand','household','inverter_ac_output','kWh','interval_total',rows,'load',load['model_sha256'])
    if derived['storage']:
        from household_profiled_storage import storage_point_intervals
        rows=storage_point_intervals(storage,origin)
        captured=[];start=origin;prior=0.
        for row in storage['trajectory']:
            total=row['cumulative_modeled_captured_pv_kwh'];captured.append(dict(start=start,end=row['at'],value=total-prior));start=row['at'];prior=total
        bank=private['energy_configuration_context']['bank']
        assumptions=dict(nominal_bank_kwh=storage['nominal_bank_kwh'],charge_completion_modeled=False,bank_epoch_id=bank.get('epoch_id'))
        product('reported_soc','battery_bank','nominal_storage','percent','point',rows,'storage',component['calibration_model_sha256'],initial=storage['initial_soc_pct'],assumptions=assumptions)
        product('captured_pv','pv_array','modeled_capture','kWh','interval_total',captured,'storage',component['calibration_model_sha256'],assumptions=assumptions)
    statuses['thermal']=dict(available=False,reason='thermal_preparation_unavailable')
    if projection_contract is not None:statuses['weather']=dict(available=False,reason='selected_thermal_forcing_unavailable')
    computed=energy['assembled_at']
    if thermal_status is not None:
        if (not isinstance(thermal_status,dict) or set(thermal_status)!={'attempted','available','reason'} or
                type(thermal_status['attempted']) is not bool or type(thermal_status['available']) is not bool or
                thermal_status['available']!=(thermal is not None) or thermal_status['available']!=(thermal_status['reason'] is None)):
            raise ValueError('explicit independent thermal status required')
        statuses['thermal']={k:thermal_status[k] for k in ('available','reason')}
    if thermal is not None:
        from .thermal_inputs import THERMAL_PREPARATION_FIELDS,THERMAL_PREPARATION_SCHEMA,THERMAL_PREPARATION_SCHEMA_V2,THERMAL_PREPARATION_SCHEMA_V3,THERMAL_PREPARATION_SCHEMA_V4,thermal_before_handoff
        from native_thermal_forecast import digest as thermal_digest
        handed=thermal.get('schema') in (THERMAL_PREPARATION_SCHEMA_V2,THERMAL_PREPARATION_SCHEMA_V4)
        if handed:
            from .weather_originals import validate_thermal_result_handoff
            validate_thermal_result_handoff(thermal['handoff'],thermal_before_handoff(thermal))
            if clock(thermal['handoff']['retained_at'])>available:raise ValueError('thermal handoff unavailable at root preparation')
        if (set(thermal)!=(THERMAL_PREPARATION_FIELDS|({'handoff'} if handed else set())) or thermal['schema'] not in (THERMAL_PREPARATION_SCHEMA,THERMAL_PREPARATION_SCHEMA_V2,THERMAL_PREPARATION_SCHEMA_V3,THERMAL_PREPARATION_SCHEMA_V4) or
                thermal['thermal_id']!=identity({k:v for k,v in thermal.items() if k!='thermal_id'}) or
                thermal['automatic_actuation'] is not False or thermal['input_snapshot_id']!=snapshot['snapshot_id'] or
                thermal['source_receipt_sha256']!=source['receipt_sha256']):
            raise ValueError('original common thermal result required')
        capture=thermal['capture'];body=capture['output']
        if (capture['capture_sha256']!=thermal_digest(capture,'capture_sha256') or capture['issued_at']!=origin or
                body['generated_at']!=origin or not at<=clock(capture['published_at'])<=clock(thermal['computed_at'])<=available or
                body['horizon_hours']!=24 or len(body['trajectory'])!=24 or body['automatic_actuation'] is not False):
            raise ValueError('original common thermal clocks or horizon differ')
        times['thermal']=thermal['computed_at'];expiry['thermal']=clock(until)
        thermal_features=dict(thermal_inputs_id=thermal['inputs_id'])
        thermal_parents=[thermal['thermal_id'],thermal['inputs_id'],source['receipt_sha256']]
        if thermal['schema'] in (THERMAL_PREPARATION_SCHEMA_V3,THERMAL_PREPARATION_SCHEMA_V4):
            weather_parent=capture['weather_parent']['parent_id']
            thermal_features.update(weather_parent_id=weather_parent,transform='common_weather_point_interpolation/v1')
            thermal_parents.append(weather_parent)
        if projection_contract is not None:
            forcing=_selected_thermal_forcings(capture)
            if forcing is not None:
                for target,field,unit in [('outdoor_temperature','outdoor_f','degF'),('solar_radiation','radiation_wm2','W/m2')]:
                    rows=[];start=origin
                    for row in forcing['forcings']:
                        rows.append(dict(start=start,end=row['at'],value=row[field]));start=row['at']
                    product(target,'outdoor','selected_thermal_forcing',unit,'point',rows,'thermal',forcing['context_id'],
                        product_available_at=thermal['handoff']['retained_at'] if handed else None,
                        product_parents=thermal_parents,product_feature=identity(thermal_features),
                        product_configuration=identity(dict(public_configuration=snapshot['config_revision'],runtime_sha256=body['runtime_sha256'],model_rule=body['model_rule'])))
                statuses['weather']=dict(available=True,reason=None)
        for target,entity,field in [('air_temperature','hallway','air_f'),('mass_temperature','mass_proxy','mass_f')]:
            rows=[];start=origin
            for row in body['trajectory']:
                rows.append(dict(start=start,end=row['at'],value=row[field]));start=row['at']
            product(target,entity,'model_state','degF','point',rows,'thermal',body['artifact_sha256'],initial=body['initial'][field],
                product_available_at=thermal['handoff']['retained_at'] if handed else None,
                product_parents=thermal_parents,
                product_feature=identity(thermal_features),
                product_configuration=identity(dict(public_configuration=snapshot['config_revision'],runtime_sha256=body['runtime_sha256'],model_rule=body['model_rule'])))
        statuses['thermal']=dict(available=True,reason=None);computed=max(clock(computed),clock(thermal['computed_at'])).isoformat()
    statuses['weather_detail']=dict(available=weather_view is not None,reason='selected_weather_preparation_unavailable' if weather_view is None else None)
    if weather_view is not None:
        from .weather_view import validate_weather_view
        validate_weather_view(weather_view)
        if (weather_view['input_snapshot_id']!=snapshot['snapshot_id'] or weather_view['scenario_id']!='baseline' or
                clock(weather_view['origin'])!=at or weather_view['native_forecast_id']!=energy['original_native_forecast_id'] or
                clock(weather_view['available_at'])>available or clock(weather_view['valid_until'])<=available):
            raise ValueError('independent weather and energy original parents differ')
        computed=max(clock(computed),clock(weather_view['computed_at'])).isoformat()
    if type(expect_sunlight) is not bool or (sunlight is not None and not expect_sunlight):
        raise ValueError('explicit sunlight projection contract required')
    if expect_sunlight:
        statuses['site_sunlight']=dict(available=False,reason='site_sunlight_unavailable')
        statuses['solar_heat']=dict(available=False,reason='solar_heat_unavailable')
    if sunlight is not None:
        from .solar_selection import RULE,hourly_products
        if not derived['pv'] or projection_contract is None:
            raise ValueError('solar selection requires its original receiving plane')
        series=list(hourly_products(sunlight,energy))
        times['solar']=available_at
        expiry['solar']=min(expiry['pv'], clock(until) if weather_view is None else clock(weather_view['valid_until']))
        resource=sunlight['resource']
        for target,entity,scope,unit,rows in series:
            product(target,entity,scope,unit,'interval_total',rows,'solar',RULE,
                    product_feature=resource['solar_resource_id'],
                    product_configuration=sunlight['response']['glazing_id'] if entity=='front_glazing' else
                        identity(energy['component']['component_window']['raw_projection']['array']) if entity=='pv_array' else
                        identity(resource['policy']),
                    product_parents=[sunlight['selection_id'],resource['forecast_sha256'],resource['geometry_sha256'],
                                     resource['policy']['terrain']])
        statuses['site_sunlight']=dict(available=True,reason=None)
        if any(name=='unshaded_heat' and len(rows)==24 for name,_,_,_,rows in series):
            statuses['solar_heat']=dict(available=True,reason=None)
        else:
            statuses['solar_heat']['reason']='optical_coverage_incomplete'
        computed=available_at
    selection=dict(policy='selected_independent_cycle/v1',energy=energy['model_selection_id'],energy_receipt=energy['receipt_sha256'],
        weather=None if weather_view is None else weather_view['weather_id'])
    if sunlight is not None:selection['site_sunlight']=sunlight['selection_id']
    if thermal is not None:selection['thermal']=thermal['thermal_id']
    if extended_pv is not None:
        selection['extended_pv']=extended_pv['receipt_sha256'];computed=max(clock(computed),clock(extended_pv['output']['computed_at'])).isoformat()
    return seal_bundle(dict(input_snapshot_id=snapshot['snapshot_id'],selection_id=identity(selection),scenario_id='baseline',origin=origin,
        computed_at=computed,available_at=available_at,valid_until=until,products=products,component_status=statuses,
        **({} if weather_view is None else dict(weather=weather_view))))


def assemble_cycle_state(*,record,energy,component=None,profiled=None,current_record=None,previous_state=None,producer_revision=None,available_at=None,component_required=False,history_references=None,history_directory=None,history_guard=lambda:None,advisory_policy=None,candidate_scenarios=None,capability_registry=None,baseline_thermal_enabled=True,weather_view=None,weather_status=None,extended_pv=None,extended_pv_status=None,now):
    snap=snapshot_from_legacy(record['inputs']['snapshot'],known_at=record['inputs']['snapshot']['as_of'],code_revision=producer_revision).to_dict()
    current_snap=snap if current_record is None else snapshot_from_legacy(current_record['inputs']['snapshot'],known_at=current_record['inputs']['snapshot']['as_of'],code_revision=producer_revision).to_dict()
    if previous_state is not None:
        previous_snapshot=previous_state['snapshot']
        chronology=lambda value:(clock(value['as_of']),clock(value['known_at']))
        if chronology(previous_snapshot)>chronology(current_snap):current_snap=previous_snapshot
    bundle=None if energy is None else bundle_from_energy(snapshot=snap,energy=energy,plan=record,component=component,profiled=profiled,available_at=available_at,component_required=component_required,weather_view=weather_view,weather_status=weather_status,extended_pv=extended_pv,extended_pv_status=extended_pv_status)
    history_failed=False;history_checkpoint=False
    if history_directory is not None:
        if history_references is not None:raise ValueError('one history reference owner required')
        try:
            from .state_history_catalog import history_writer
            from .action_history import record_snapshot_facts
            store=history_writer(history_directory)
            recorded=record_snapshot_facts(current_snap,store=store,available_at=now,guard=history_guard)
            history_references=recorded['references'];history_checkpoint=recorded.get('history_checkpoint',False)
        except (OSError,ValueError):history_references={};history_failed=True
    from .advisories import coordinate_advice
    advice=None if bundle is None else coordinate_advice(snapshot=current_snap,forecast_bundle=bundle,candidate_scenarios=[] if candidate_scenarios is None else candidate_scenarios,capability_registry={} if capability_registry is None else capability_registry,policy={'approved':False} if advisory_policy is None else advisory_policy,previous_report=None if previous_state is None else previous_state.get('advisories'),now=now,baseline_thermal_enabled=baseline_thermal_enabled)
    state=assemble_household_state(snapshot=current_snap,forecast=bundle,advisories=advice,history={} if history_references is None else history_references,
      applicability={},previous_state=previous_state,now=now,producer_revision=producer_revision,history_checkpoint=history_checkpoint)
    if history_failed:
        from .state_contracts import seal,validate_household_state
        state['component_status']['history']={'available':False,'reason':'history_ingestion_unavailable'}
        state=seal({k:v for k,v in state.items() if k!='state_id'},'state_id')
        return validate_household_state(state,now=now)
    return state

def publish_cycle_shadow(*,record,energy,store,guard,now,component=None,profiled=None):
    from pathlib import Path
    live=Path.home()/'.local/state/household-intel'
    if Path(store)==live or live in Path(store).parents:raise ValueError('native cycle hook is shadow-only; selected component worker owns operational state')
    previous=read_current(store)
    state=assemble_cycle_state(record=record,energy=energy,component=component,profiled=profiled,previous_state=previous,now=now)
    return publish_household_state(state,store=store,expected_current_id=None if previous is None else previous['state_id'],guard=guard)
