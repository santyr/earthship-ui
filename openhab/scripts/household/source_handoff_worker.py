"""Source-only mode of the existing component writer; no model execution."""
from datetime import timedelta
import time
from .state_fields import clock
from .source_handoff import read, unchanged, lease, ExecutionRuntimeMismatch, verified_runtime, verify_runtime_files, source_snapshot


def capture_selected_inputs(item,*,selected,profile_path,profile_sha256,weather_config,producer_revision,
                            store,maximum_store_bytes,clock_now,guard):
    """Resolve the existing native archive and specialist owners before issue.

    This is called only by the existing writer under the intake lease. Optional
    specialist absence is frozen explicitly; no provider call or model runs.
    """
    from pathlib import Path
    from hashlib import sha256
    from .codec import loads
    from household_observation import _private_file
    from .cycle_weather import CycleWeather
    from weather_learning.production_pv_runtime import ComponentOwner
    from weather_learning.native_backend import native_source
    from weather_learning.archive import Archive
    from weather_learning.native_forecast import load_native_forecast
    from site_daylight import read_selected_calendar_window
    from zoneinfo import ZoneInfo
    if item['document']['producer']!=selected:raise ValueError('same selected intake producer required')
    origin=clock(item['document']['sources']['issue'])
    bindings={}
    def original(path,maximum):
        path=Path(path);raw=_private_file(path,maximum);bindings[path]=(raw,maximum);return loads(raw[0])
    def check():
        guard();unchanged(item)
        if clock(clock_now().isoformat())>origin:raise ValueError('selected intake capture completed after issue')
        if any(_private_file(p,maximum)!=raw for p,(raw,maximum) in bindings.items()):raise ValueError('selected intake configuration changed')
    check();stage=Path(selected['stage'])
    deployment=original(stage/'deployment.json',262144)
    if sha256(bindings[stage/'deployment.json'][0][0]).hexdigest()!=selected['deployment_sha256']:
        raise ValueError('selected intake deployment bytes differ')
    cycle=original(stage/'cycle.json',8192)
    if sha256(bindings[stage/'cycle.json'][0][0]).hexdigest()!=deployment['cycle_sha256']:
        raise ValueError('selected intake cycle bytes differ')
    settings=original(cycle['forecast_config'],8192)
    if sha256(bindings[Path(cycle['forecast_config'])][0][0]).hexdigest()!=deployment['original_bindings'].get(cycle['forecast_config']):
        raise ValueError('selected native archive configuration differs')
    root,site=native_source(settings['weather_source'])
    weather_owner=None
    if weather_config is not None:
        try:weather_owner=CycleWeather(weather_config,clock=clock_now,guard=check)
        except (OSError,ValueError,TimeoutError):check()
        if weather_owner is not None and (Path(weather_owner.config['archive'])!=root or weather_owner.owner.site!=site):
            raise ValueError('same native and weather archive/site authority required')
    component_owner=None
    try:component_owner=ComponentOwner(profile_path,expected_sha256=profile_sha256,clock=clock_now,guard=check)
    except (OSError,ValueError,TimeoutError):check()
    check();native=load_native_forecast(Archive.open_readonly(root),origin=origin,available_by=clock_now(),horizon_hours=24,site=site)
    if native is None:raise ValueError('original native archive forcing unavailable')
    calendar=None
    if component_owner is not None:
        zone=ZoneInfo(site.timezone);day=origin.astimezone(zone).date();end=(origin+timedelta(hours=24)).astimezone(zone).date()
        dates=[(day+timedelta(days=i)).isoformat() for i in range((end-day).days+1)]
        try:
            calendar=read_selected_calendar_window(dates,clock_now(),selection_reader=lambda:(selected['stage'],selected['deployment_sha256']),
                expected_site=dict(latitude=site.latitude,longitude=site.longitude,altitude_m=None))
        except (OSError,ValueError,TimeoutError):check()
    check()
    return capture_forecast_inputs(item,native_forecast=native,weather_owner=weather_owner,component_owner=component_owner,calendar=calendar,
        producer_revision=producer_revision,store=store,maximum_store_bytes=maximum_store_bytes,clock_now=clock_now,guard=check)


def capture_forecast_inputs(item,*,native_forecast,weather_owner,component_owner,calendar,
                           producer_revision,store,maximum_store_bytes,clock_now,guard):
    """Freeze supplied selections under the intake lease before decoder replay.

    No source acquisition, model execution or forecast/state pointer is allowed
    here. The caller has not yet qualified the original source decoder; models
    may only consume these retained inputs after that independent gate passes.
    """
    from pathlib import Path
    from .codec import canonical,loads,identity
    from .source_handoff import validate,FrozenForecastIntake,FORECAST_INTAKE_SCHEMA
    from .state_sources import snapshot_from_legacy
    from .weather_originals import source_temperature_contexts,retain_weather_inputs,retain_forecast_inputs,read_forecast_inputs
    from weather_learning.native_forecast import validate_native_forecast
    from weather_learning.production_pv_runtime import ComponentOwner
    from weather_learning.production_pv_runtime import runtime_manifest as component_runtime
    from .cycle_weather import CycleWeather
    from household_observation import _private_file
    from site_daylight import MAX_BYTES as CALENDAR_BYTES
    document=validate(item['document']);origin=clock(document['sources']['issue'])
    def check():
        guard();unchanged(item)
        if not clock(document['published_at'])<=clock(clock_now().isoformat())<=origin:
            raise ValueError('original pre-issue intake capture opportunity elapsed or future')
    check();validate_native_forecast(native_forecast)
    if clock(native_forecast['origin'])!=origin or clock(native_forecast['available_by'])>clock(clock_now().isoformat()):
        raise ValueError('same original available native weather issue required')
    if weather_owner is not None and not isinstance(weather_owner,CycleWeather):raise ValueError('selected weather owner or explicit absence required')
    if component_owner is not None and not isinstance(component_owner,ComponentOwner):raise ValueError('selected component owner or explicit absence required')
    receipt=document['sources']['power_receipt'];known=clock_now().isoformat()
    snapshot=snapshot_from_legacy(receipt['snapshot'],known_at=known,code_revision=producer_revision,include_unavailable=True,source_only=True).to_dict()
    weather=None;weather_ref=None
    if weather_owner is not None:
        try:contexts=source_temperature_contexts(receipt)
        except ValueError:contexts={}
        check()
        weather=weather_owner.capture_inputs(native_forecast=native_forecast,origin_contexts=contexts,
            inputs_available_by=clock_now().isoformat(),input_snapshot_id=snapshot['snapshot_id'],source_receipt_sha256=receipt['receipt_sha256'])
        weather_ref=retain_weather_inputs(weather,store=store,clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes)
    selection=None
    if component_owner is not None:
        component_owner.verify();check()
        selection=dict(profile_path=str(component_owner.path),profile_raw=component_owner.raw.decode(),model_raw=component_owner.model_raw.decode(),runtime_manifest=component_runtime(),
            sources={kind:dict(path=str(path),raw=raw.decode()) for kind,(path,raw,_) in component_owner.configurations.items()})
        component_owner.verify()
    geometry=None
    if calendar is not None:
        source=loads(canonical(calendar['source']));originals={}
        for ref in source['packets']:
            check();originals[ref['path']]=_private_file(Path(ref['path']),CALENDAR_BYTES)[0].decode()
        geometry=dict(source=source,originals=originals)
    check()
    value=dict(schema=FORECAST_INTAKE_SCHEMA,native_forecast=native_forecast if weather_ref is None else
        dict(origin=native_forecast['origin'],forecast_sha256=native_forecast['forecast_sha256']),captured_at=clock_now().isoformat(),
        handoff=document,input_snapshot=snapshot,weather_retention=weather_ref,component_selection=selection,geometry=geometry,automatic_actuation=False)
    value['inputs_id']=identity(value);frozen=FrozenForecastIntake(canonical(value));frozen.validate_weather(weather)
    check();reference=retain_forecast_inputs(frozen,store=store,clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes)
    if read_forecast_inputs(store,reference).content!=frozen.content:raise ValueError('retained forecast intake differs')
    check()
    return frozen,reference,weather


def consume(*,store,selected,shared_state_store,producer_revision,maximum_store_bytes,
            history_store,project_openhab,clock_now,guard,replay_deadline=None,capture_inputs=None):
    if capture_inputs is not None and not callable(capture_inputs):raise ValueError('explicit pre-issue capture callback required')
    item=read(store)
    if item is None:return None
    with lease(item):
        result=_consume_locked(item=item,selected=selected,shared_state_store=shared_state_store,
            producer_revision=producer_revision,maximum_store_bytes=maximum_store_bytes,
            history_store=history_store,clock_now=clock_now,guard=guard,replay_deadline=replay_deadline,capture_inputs=capture_inputs)
    if result is not None and project_openhab:
        from .state_projection_transport import publish_committed_projection
        try:
            delivery=publish_committed_projection(shared_state_store,guard=guard,
                clock_now=lambda:clock_now().isoformat())
        except (OSError,ValueError,TimeoutError):
            delivery={'status':'FAILED_AFTER_STATE_PUBLICATION','automatic_actuation':False}
        result['shared_state']['openhab_projection']=delivery
    return result


def _consume_locked(*,item,selected,shared_state_store,producer_revision,maximum_store_bytes,
                    history_store,clock_now,guard,replay_deadline=None,capture_inputs=None):
    from .state_publication import read_current,assemble_household_state,publish_household_state
    document=item['document'];now=clock_now().isoformat()
    if document['producer']!=selected:return None  # A prior family cannot replace current inputs.
    if clock(now)>=clock(document['sources']['captured_at'])+timedelta(seconds=85):return None
    previous=read_current(shared_state_store)
    physical_at=clock(document['sources']['power_receipt']['snapshot']['as_of'])
    if previous is not None and clock(previous['snapshot']['as_of'])>=physical_at:return None
    capture_status=None
    if capture_inputs is not None:
        try:
            frozen,reference,_=capture_inputs(item)
            from .source_handoff import FrozenForecastIntake
            from .weather_originals import read_forecast_inputs
            if (not isinstance(frozen,FrozenForecastIntake) or frozen.to_dict()['handoff']!=document or
                    read_forecast_inputs(shared_state_store,reference).content!=frozen.content):
                raise ValueError('same original retained forecast intake required')
            capture_status=dict(status='inputs_retained',inputs_id=frozen.to_dict()['inputs_id'],retention_id=reference['receipt_id'],
                retention=reference,models_executed=False)
        except (OSError,ValueError,TimeoutError):
            # A missed capture opportunity must not suppress fresh facts. A
            # shared source/resource refusal remains fatal on the recheck.
            guard();unchanged(item)
            capture_status=dict(status='unavailable',reason='preissue_capture_refused',models_executed=False)
    original_replay=None
    try:runtime=verified_runtime(document,stage=selected['stage'])
    except ExecutionRuntimeMismatch:
        from .source_handoff_replay import prepare
        remaining=(clock(document['sources']['captured_at'])+timedelta(seconds=85)-clock(clock_now().isoformat())).total_seconds()-1
        opportunity=time.monotonic()+max(0,remaining)
        original_replay=prepare(document,guard=guard,deadline=opportunity if replay_deadline is None else min(opportunity,replay_deadline))
        runtime=original_replay.receipt_for(document)['runtime_manifest']
    def check():
        guard();unchanged(item);verify_runtime_files(runtime,stage=selected['stage'],deployment_sha256=selected['deployment_sha256'])
        if not clock(document['published_at'])<=clock(clock_now().isoformat())<clock(document['sources']['captured_at'])+timedelta(seconds=85):
            raise ValueError('source handoff opportunity expired or future')
    check()
    now=clock_now().isoformat()  # Decoding time cannot keep an expired field or bundle fresh.
    snapshot=source_snapshot(document,runtime_manifest=runtime,code_revision=producer_revision,now=now,original_replay=original_replay)
    history={};history_failed=False
    if history_store is not None:
        from .state_history import HistoryStore
        from .action_history import record_snapshot_facts
        try:
            history=record_snapshot_facts(snapshot.to_dict(),store=HistoryStore(history_store),available_at=now,guard=check)['references']
        except (OSError,ValueError):history_failed=True
    forecast=None if previous is None else previous['forecast']
    if forecast is not None and clock(forecast['valid_until'])<=clock(now):forecast=None
    state=assemble_household_state(snapshot=snapshot,forecast=forecast,advisories=None,
        history=history,applicability={},previous_state=previous,now=now)
    # This path only advances physical facts. Existing weather/forecast originals
    # keep their immutable IDs and expiry and are never acquired or re-evaluated.
    publish_household_state(state,store=shared_state_store,
        expected_current_id=None if previous is None else previous['state_id'],
        guard=check,maximum_store_bytes=maximum_store_bytes)
    result=dict(status='source_state_published',state_id=state['state_id'],
        handoff_id=document['handoff_id'],forecast_bundle_id=None if forecast is None else forecast['bundle_id'],
        production_states_written=True,history_available=not history_failed and bool(history),
        forecast_reissued=False,models_executed=False,automatic_actuation=False)
    result['shared_state']={'status':'published','state_id':state['state_id'],'source_only':True}
    if original_replay is not None:result['original_power_replay']=original_replay.evidence()
    if capture_status is not None:result['independent_forecast_inputs']=capture_status
    return result
