"""Same-issue shadow assembly from the existing cycle's verified outputs.

No independent acquisition or numerical recomputation. The existing cycle remains
operational until parity and retirement gates approve an ownership switch.
"""
from datetime import timedelta
from .codec import identity,canonical
from .state_fields import clock
from .state_sources import snapshot_from_legacy
from .forecast_contracts import seal_product,seal_bundle
from .state_publication import assemble_household_state,publish_household_state,read_current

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

def assemble_cycle_state(*,record,energy,component=None,profiled=None,current_record=None,previous_state=None,producer_revision=None,available_at=None,component_required=False,history_references=None,history_directory=None,history_guard=lambda:None,advisory_policy=None,candidate_scenarios=None,capability_registry=None,baseline_thermal_enabled=True,weather_view=None,weather_status=None,extended_pv=None,extended_pv_status=None,now):
    snap=snapshot_from_legacy(record['inputs']['snapshot'],known_at=record['inputs']['snapshot']['as_of'],code_revision=producer_revision).to_dict()
    current_snap=snap if current_record is None else snapshot_from_legacy(current_record['inputs']['snapshot'],known_at=current_record['inputs']['snapshot']['as_of'],code_revision=producer_revision).to_dict()
    bundle=None if energy is None else bundle_from_energy(snapshot=snap,energy=energy,plan=record,component=component,profiled=profiled,available_at=available_at,component_required=component_required,weather_view=weather_view,weather_status=weather_status,extended_pv=extended_pv,extended_pv_status=extended_pv_status)
    history_failed=False
    if history_directory is not None:
        if history_references is not None:raise ValueError('one history reference owner required')
        try:
            from .state_history import HistoryStore
            from .action_history import record_snapshot_facts
            store=HistoryStore(history_directory)
            history_references=record_snapshot_facts(current_snap,store=store,available_at=now,guard=history_guard)['references']
        except (OSError,ValueError):history_references={};history_failed=True
    from .advisories import coordinate_advice
    advice=None if bundle is None else coordinate_advice(snapshot=current_snap,forecast_bundle=bundle,candidate_scenarios=[] if candidate_scenarios is None else candidate_scenarios,capability_registry={} if capability_registry is None else capability_registry,policy={'approved':False} if advisory_policy is None else advisory_policy,previous_report=None if previous_state is None else previous_state.get('advisories'),now=now,baseline_thermal_enabled=baseline_thermal_enabled)
    state=assemble_household_state(snapshot=current_snap,forecast=bundle,advisories=advice,history={} if history_references is None else history_references,
      applicability={},previous_state=previous_state,now=now)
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
