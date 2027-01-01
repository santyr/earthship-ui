"""Synthetic end-to-end source custody; no provider, hardware or model calls."""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
import pytest
from household.codec import canonical,identity
from household.source_handoff import seal,retain,read,unchanged,source_snapshot
from test_household_power_snapshot import inputs,build,RUNTIME,NOW
from household.energy_configuration import prepare_energy_configuration

REV='c'*40
MASS='thermal/mass_proxy/temperature/sensor_location'


def packet(tmp_path):
    original=inputs()
    original['base_inputs']['policy']['max_age_seconds']['mass_temperature']=120
    power=build(original)
    config=prepare_energy_configuration(bank_config_raw=None,ac_policy_raw=None,bank_available_at=NOW,topology_available_at=NOW,as_of=NOW,created_at=NOW)
    sources=dict(schema='earthship-household-cycle-sources/v8',issue=(NOW+timedelta(seconds=15)).isoformat(),
        captured_at=(NOW+timedelta(seconds=1)).isoformat(),power_receipt=power,
        energy_configuration=config.to_dict(),measured_weather=None,daily_energy_source=None,
        owner_source=None,policy_source=None,energy_persistence_source=None,load_topology_source=None,
        pv_system_source=None,solar_horizon_source=None,ac_load_source=None,owner_bindings={},automatic_actuation=False)
    return seal(sources,producer=dict(stage=str(tmp_path/'stage'),deployment_sha256='e'*64),
        code_revision=REV,published_at=(NOW+timedelta(seconds=2)).isoformat())


def test_partial_snapshot_keeps_power_and_explicit_unknown_mass(tmp_path):
    v=packet(tmp_path);original=canonical(v)
    s=source_snapshot(v,runtime_manifest=RUNTIME,code_revision='d'*40,now=(NOW+timedelta(seconds=3)).isoformat()).to_dict()
    assert s['fields']['energy/battery_bank/dc_power/terminal']['value']==-500
    assert s['fields']['energy/inverter/ac_power/output_terminal']['value']==1000
    assert s['fields'][MASS]['value'] is None and s['fields'][MASS]['reason']
    assert s['fields'][MASS]['observed_at'] is None and s['fields'][MASS]['source_ref'] is None
    assert canonical(v)==original


def test_current_read_expires_original_field_without_renewal(tmp_path):
    v=packet(tmp_path)
    s=source_snapshot(v,runtime_manifest=RUNTIME,code_revision='d'*40,now=(NOW+timedelta(seconds=26)).isoformat()).to_dict()
    f=s['fields']['energy/inverter/ac_power/output_terminal']
    assert f['value'] is None and f['reason']=='expired_source'
    assert f['valid_until']==(NOW+timedelta(seconds=25)).isoformat()
    assert f['observed_at']==(NOW-timedelta(seconds=5)).isoformat()


@pytest.mark.parametrize('at',[NOW,NOW+timedelta(seconds=86)])
def test_future_and_expired_handoffs_refused(tmp_path,at):
    with pytest.raises(ValueError):source_snapshot(packet(tmp_path),runtime_manifest=RUNTIME,code_revision='d'*40,now=at.isoformat())


def test_runtime_and_original_damage_refused(tmp_path):
    v=packet(tmp_path)
    with pytest.raises(ValueError):source_snapshot(v,runtime_manifest={'fixture.py':'f'*64},code_revision='d'*40,now=(NOW+timedelta(seconds=3)).isoformat())
    v['sources']['power_receipt']['snapshot']['domains']['energy']['battery_soc']['value']=1
    v['handoff_id']=identity({k:x for k,x in v.items() if k!='handoff_id'})
    with pytest.raises(ValueError):source_snapshot(v,runtime_manifest=RUNTIME,code_revision='d'*40,now=(NOW+timedelta(seconds=3)).isoformat())


def test_retention_is_idempotent_and_guard_failure_keeps_original_pointer(tmp_path):
    v=packet(tmp_path);store=tmp_path/'handoffs';retain(v,store=store,guard=lambda:None)
    before={str(p):p.read_bytes() for p in store.rglob('*.json')}
    assert retain(v,store=store,guard=lambda:None)==v['handoff_id']
    def failed():raise OSError('simulated admission failure')
    with pytest.raises(OSError):retain(v,store=store,guard=failed)
    assert {str(p):p.read_bytes() for p in store.rglob('*.json')}==before
    assert read(store)['document']==v


def test_no_quota_means_no_current_pointer_or_removed_originals(tmp_path):
    v=packet(tmp_path);store=tmp_path/'handoffs'
    with pytest.raises(ValueError,match='quota'):retain(v,store=store,guard=lambda:None,maximum_store_bytes=1)
    assert read(store) is None


def test_pointer_race_and_damaged_original_are_not_fallback(tmp_path):
    v=packet(tmp_path);store=tmp_path/'handoffs';retain(v,store=store,guard=lambda:None);item=read(store)
    pointer=store/'current.json';raw=pointer.read_bytes();pointer.write_bytes(b'{}')
    with pytest.raises(ValueError):unchanged(item)
    with pytest.raises(ValueError):read(store)
    pointer.write_bytes(raw);original=store/'originals'/(v['handoff_id']+'.json');original.write_bytes(b'{}')
    with pytest.raises(ValueError):read(store)


def consume_args(tmp_path,monkeypatch,v):
    import household.source_handoff_worker as consumer
    store=tmp_path/'handoffs';retain(v,store=store,guard=lambda:None)
    monkeypatch.setattr(consumer,'verified_runtime',lambda *a,**kw:RUNTIME)
    monkeypatch.setattr(consumer,'verify_runtime_files',lambda *a,**kw:None)
    from test_household_source_runtime_custody import synthetic_decoder_boundary
    synthetic_decoder_boundary(monkeypatch,consumer)
    return consumer,dict(store=store,selected=v['producer'],shared_state_store=tmp_path/'shared',
        producer_revision='d'*40,maximum_store_bytes=16*1024**2,history_store=tmp_path/'history',
        project_openhab=False,clock_now=lambda:NOW+timedelta(seconds=3),guard=lambda:None)


def test_source_only_publication_no_forecast_and_no_duplicate_state(tmp_path,monkeypatch):
    import household.forecast_graph as graph
    import household.advisories as advice
    def forbidden(*a,**kw):pytest.fail('model/advice evaluation during source-only update')
    monkeypatch.setattr(graph,'evaluate_forecast_products',forbidden);monkeypatch.setattr(advice,'coordinate_advice',forbidden)
    v=packet(tmp_path);consumer,args=consume_args(tmp_path,monkeypatch,v)
    result=consumer.consume(**args)
    assert result['status']=='source_state_published' and result['history_available']
    assert not result['models_executed'] and not result['forecast_reissued']
    from household.state_publication import read_current
    state=read_current(args['shared_state_store']);raw=canonical(state)
    from household.state_confirmation import read_confirmed_state
    marker,confirmed=read_confirmed_state(args['shared_state_store'],state['state_id'],guard=lambda:None)
    assert confirmed==state and marker['confirmed_at']==args['clock_now']().isoformat()
    assert marker['bundle_id'] is None
    assert result['shared_state']['publication_retention_status']=='CONFIRMED'
    assert result['shared_state']['publication_confirmation_id']==marker['confirmation_id']
    assert state['forecast'] is None and state['advisories'] is None
    assert state['snapshot']['fields'][MASS]['value'] is None
    assert consumer.consume(**args) is None
    assert canonical(read_current(args['shared_state_store']))==raw


def test_source_only_confirmation_failure_reports_published_state(tmp_path,monkeypatch):
    import household.state_confirmation_writer as confirmation
    def refuse(*a,**kw):raise OSError('simulated marker retention failure')
    monkeypatch.setattr(confirmation,'confirm_committed_state',refuse)
    v=packet(tmp_path);consumer,args=consume_args(tmp_path,monkeypatch,v)
    result=consumer.consume(**args)
    from household.state_publication import read_current
    state=read_current(args['shared_state_store'])
    assert result['status']=='source_state_published' and result['production_states_written']
    assert result['shared_state']['publication_retention_status']=='FAILED_AFTER_PUBLICATION'
    assert state['state_id']==result['state_id'] and state['forecast'] is None


def bundle(snapshot,valid_until=None):
    from household.forecast_contracts import seal_bundle,seal_product
    origin=(NOW-timedelta(minutes=5)).isoformat();until=valid_until or (NOW+timedelta(minutes=10)).isoformat()
    product=seal_product(dict(target='potential_pv',entity_id='array',physical_scope='array_output',unit='kWh',
        temporal_kind='interval_total',origin=origin,computed_at=origin,available_at=origin,valid_until=until,
        horizon_end=(NOW+timedelta(hours=1)).isoformat(),input_snapshot_id=snapshot['snapshot_id'],scenario_id='baseline',
        parent_ids=[],model_id='retained-model',feature_set_id='a'*64,configuration_id='b'*64,quality='conditional',reason=None,
        intervals=[dict(start=origin,end=(NOW+timedelta(hours=1)).isoformat(),value=2)],initial_value=None,
        uncertainty={'qualification':'conditional','assumptions':{}}))
    return seal_bundle(dict(input_snapshot_id=snapshot['snapshot_id'],selection_id='a'*64,scenario_id='baseline',
        origin=origin,computed_at=origin,available_at=origin,valid_until=until,products=[product],component_status={}))


def test_new_physical_snapshot_keeps_exact_old_forecast_not_recentered(tmp_path,monkeypatch):
    from household.state_fields import build_household_snapshot
    from household.state_publication import assemble_household_state,publish_household_state,read_current
    v=packet(tmp_path);consumer,args=consume_args(tmp_path,monkeypatch,v)
    earlier=(NOW-timedelta(minutes=5)).isoformat()
    snapshot=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'synthetic-v1'},operating_context={},as_of=earlier,
        known_at=earlier,temporal_policy={'groups':{}},code_revision=REV,config_revision='a'*64).to_dict()
    forecast=bundle(snapshot)
    previous=assemble_household_state(snapshot=snapshot,forecast=forecast,advisories=None,history={},applicability={},previous_state=None,now=earlier)
    publish_household_state(previous,store=args['shared_state_store'],expected_current_id=None,guard=lambda:None)
    old_bytes=canonical(previous);result=consumer.consume(**args);current=read_current(args['shared_state_store'])
    assert current['forecast']==forecast and current['snapshot']['snapshot_id']!=snapshot['snapshot_id']
    assert current['applicability']['forecast_input_snapshot_id']==snapshot['snapshot_id']
    assert result['forecast_bundle_id']==forecast['bundle_id']
    assert (Path(args['shared_state_store'])/'objects'/(previous['state_id']+'.json')).read_bytes()==old_bytes


def real_runtime_packet(tmp_path):
    """Real decoder source closure; synthetic receipt/configuration/producer."""
    from hashlib import sha256
    from household_pipeline import pipeline_runtime_manifest
    from household.power_snapshot import compile_power_inputs
    from test_household_capabilities import originals
    runtime=pipeline_runtime_manifest(expanded=True,configured=True,measured=True)
    v=packet(tmp_path);source=deepcopy(v['sources']);managed,ownership=originals()
    source['power_receipt']=compile_power_inputs(source['power_receipt']['inputs']['bundle'],managed=managed,
        ownership=ownership,code_revision=REV,runtime_manifest=runtime)
    stage=Path(v['producer']['stage']);stage.mkdir(mode=0o700)
    root=Path(__file__).resolve().parents[2]
    for name in runtime:
        if name.startswith('openhab/'):
            target=stage/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            target.write_bytes((root/name).read_bytes());target.chmod(0o600)
    deployment=stage/'deployment.json';deployment.write_bytes(canonical(dict(stage=str(stage),code_revision=REV)))
    deployment.chmod(0o600)
    producer=dict(stage=str(stage),deployment_sha256=sha256(deployment.read_bytes()).hexdigest())
    return seal(source,producer=producer,code_revision=REV,published_at=v['published_at']),runtime


@pytest.mark.parametrize('packed',[False,True])
@pytest.mark.parametrize('healthy',[False,True])
def test_source_driver_to_same_writer_with_real_runtime_verification(tmp_path,monkeypatch,packed,healthy):
    from test_household_cycle_driver import setup
    import household_cycle_sources as sources
    import native_thermal_live as native
    import component_household_worker as worker
    from household.state_publication import read_current
    cycle,config,_,calls=setup(tmp_path,monkeypatch)
    v,runtime=real_runtime_packet(tmp_path);handoffs=tmp_path/'handoffs';polls=[]
    if packed:
        from household.codec import loads
        value=loads(config.read_bytes());value.update(schema='earthship-household-cycle-config/v3',
            source_handoff_store=str(handoffs),source_handoff_storage=dict(encoding='gzip',maximum_store_bytes=1024**3))
        config.write_bytes(canonical(value))
    class Collector:
        def __init__(self,**kw):self.runtime=runtime
        def __call__(self,**kw):polls.append(1);return deepcopy(v['sources'])
    monkeypatch.setattr(sources,'CycleSourceCollector',Collector)
    real_observer=cycle.ObservingBackend
    monkeypatch.setattr(cycle,'ObservingBackend',lambda parent,**kw:real_observer(parent,
        **{**kw,'near_issue':False,'clock':lambda:NOW+timedelta(seconds=2)}))
    class Parent:
        def collect(self,**kw):
            if not healthy:raise ValueError('unqualified current mass temperature receipt')
            return {'fixture':'qualified parent inputs'}
    def publish(settings,*,guard,backend):
        backend.parent=Parent()
        backend.collect(issue=NOW+timedelta(seconds=15),known_at=NOW+timedelta(seconds=2))
        # Real handoff persistence must finish before the successful native
        # publisher proceeds, rather than only in its deferred/failure routes.
        retained=read(handoffs)
        assert retained['document']['sources']['issue']==(NOW+timedelta(seconds=15)).isoformat()
        return dict(status='published',delivery_verified=True,capture_sha256='b'*64)
    monkeypatch.setattr(native,'publish_cycle',publish)
    result=cycle.run_cycle(config,code_revision=REV,stage=Path(v['producer']['stage']),
        deployment_sha256=v['producer']['deployment_sha256'],**({} if packed else dict(source_handoff_store=handoffs)))
    assert result['status']==('published' if healthy else 'withheld_and_withdrawn')
    assert result['source_handoff']['status']=='retained'
    assert polls==[1] and ('withdrawn' in calls)==(not healthy)
    if not healthy:assert 'observation' not in calls
    assert not (tmp_path/'observation.json').exists()
    assert read(handoffs)['path'].suffix==('.gz' if packed else '.json')
    def forbidden(*a,**kw):pytest.fail('forecast/model path entered during physical-only update')
    monkeypatch.setattr(worker,'effective_selection',lambda:v['producer'])
    # The fixture does not qualify native model deployment. Only that external
    # boundary is stubbed; the actual handoff runtime/decode verification runs.
    monkeypatch.setattr(worker,'verify_stage',lambda *a,**kw:None)
    monkeypatch.setattr(worker,'read_current_originals',forbidden)
    monkeypatch.setattr(worker,'ComponentOwner',forbidden)
    monkeypatch.setattr(worker,'prepare_component_inputs',forbidden)
    written=worker.run(state=tmp_path/'calibrated',view=tmp_path/'view.json',profile_path=tmp_path/'unused-profile',
        profile_sha256='f'*64,observation_path=tmp_path/'observation.json',publish=True,
        shared_state_store=tmp_path/'shared',shared_state_revision='d'*40,shared_history_store=tmp_path/'history',
        source_handoff_store=handoffs,clock=lambda:NOW+timedelta(seconds=3))
    state=read_current(tmp_path/'shared')
    assert written['status']=='source_state_published' and not written['models_executed']
    assert state['forecast'] is None and state['snapshot']['fields'][MASS]['value'] is None
    assert state['snapshot']['fields']['energy/battery_bank/dc_power/terminal']['value']==-500
    assert not (tmp_path/'view.json').exists() and not (tmp_path/'observation.json').exists()


def test_real_runtime_verifier_rejects_changed_native_decoder(tmp_path):
    from household.source_handoff import verified_runtime
    v,runtime=real_runtime_packet(tmp_path)
    assert verified_runtime(v,stage=v['producer']['stage'])==runtime
    path=Path(v['producer']['stage'])/'sources/openhab/scripts/household/power_snapshot.py'
    path.write_bytes(path.read_bytes()+b'\n# changed decoder\n')
    with pytest.raises(ValueError,match='runtime changed'):verified_runtime(v,stage=v['producer']['stage'])


def test_expired_forecast_is_not_renewed_by_fresh_physical_state(tmp_path,monkeypatch):
    from household.state_fields import build_household_snapshot
    from household.state_publication import assemble_household_state,publish_household_state,read_current
    v=packet(tmp_path);consumer,args=consume_args(tmp_path,monkeypatch,v)
    earlier=(NOW-timedelta(minutes=5)).isoformat()
    snapshot=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'e1'},operating_context={},
        as_of=earlier,known_at=earlier,temporal_policy={'groups':{}},code_revision=REV,config_revision='a'*64).to_dict()
    forecast=bundle(snapshot,valid_until=(NOW+timedelta(seconds=1)).isoformat())
    previous=assemble_household_state(snapshot=snapshot,forecast=forecast,advisories=None,history={},
        applicability={},previous_state=None,now=earlier)
    publish_household_state(previous,store=args['shared_state_store'],expected_current_id=None,guard=lambda:None)
    consumer.consume(**args)
    assert read_current(args['shared_state_store'])['forecast'] is None
    assert (Path(args['shared_state_store'])/'objects'/(previous['state_id']+'.json')).read_bytes()==canonical(previous)


def test_predecessor_race_keeps_newer_winning_state(tmp_path,monkeypatch):
    from household.state_fields import build_household_snapshot
    import household.state_publication as publication
    v=packet(tmp_path);consumer,args=consume_args(tmp_path,monkeypatch,v)
    now=args['clock_now']().isoformat()
    snapshot=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'e1'},operating_context={},
        as_of=now,known_at=now,temporal_policy={'groups':{}},code_revision=REV,config_revision='a'*64).to_dict()
    winner=publication.assemble_household_state(snapshot=snapshot,forecast=None,advisories=None,
        history={},applicability={},previous_state=None,now=now)
    original=publication.publish_household_state
    def competing(state,**kwargs):
        original(winner,store=args['shared_state_store'],expected_current_id=None,guard=lambda:None)
        return original(state,**kwargs)
    monkeypatch.setattr(publication,'publish_household_state',competing)
    with pytest.raises(ValueError,match='predecessor'):consumer.consume(**args)
    assert publication.read_current(args['shared_state_store'])==winner


def later_packet(v):
    source=deepcopy(v['sources']);bundle=source['power_receipt']['inputs']['bundle']
    at=NOW+timedelta(seconds=5)
    bundle['base_inputs'].update(as_of=at.isoformat(),created_at=at.isoformat())
    source['power_receipt']=build(bundle)
    source.update(captured_at=(at+timedelta(seconds=1)).isoformat(),issue=(at+timedelta(seconds=15)).isoformat())
    return seal(source,producer=v['producer'],code_revision=REV,published_at=(at+timedelta(seconds=2)).isoformat())


def test_late_pointer_failure_retains_new_original_and_prior_current(tmp_path,monkeypatch):
    import household_cycle_deploy as deployment
    v=packet(tmp_path);later=later_packet(v);store=tmp_path/'handoffs'
    retain(v,store=store,guard=lambda:None);pointer=(store/'current.json').read_bytes()
    written=[False];original_write=deployment._write
    def write_then_refuse(path,raw):
        original_write(path,raw);written[0]=True
    def guard():
        if written[0]:raise OSError('simulated late source-pointer admission refusal')
    monkeypatch.setattr(deployment,'_write',write_then_refuse)
    with pytest.raises(OSError):retain(later,store=store,guard=guard)
    assert (store/'current.json').read_bytes()==pointer
    assert (store/'originals'/(later['handoff_id']+'.json')).read_bytes()==canonical(later)
    assert read(store)['document']==v


def test_late_older_packet_cannot_replace_current_source_pointer(tmp_path):
    v=packet(tmp_path);later=later_packet(v);store=tmp_path/'handoffs'
    retain(later,store=store,guard=lambda:None)
    with pytest.raises(ValueError,match='older'):retain(v,store=store,guard=lambda:None)
    assert read(store)['document']==later


def test_changed_producer_marker_during_consumption_prevents_state_commit(tmp_path,monkeypatch):
    import household.source_handoff_worker as consumer
    from household.state_publication import read_current
    v,_=real_runtime_packet(tmp_path);store=tmp_path/'handoffs';retain(v,store=store,guard=lambda:None)
    original=consumer.source_snapshot
    def mutate_after_decode(*args,**kwargs):
        snapshot=original(*args,**kwargs)
        marker=Path(v['producer']['stage'])/'deployment.json'
        marker.write_bytes(marker.read_bytes()+b'\n')
        return snapshot
    monkeypatch.setattr(consumer,'source_snapshot',mutate_after_decode)
    with pytest.raises(ValueError,match='producer changed'):
        consumer.consume(store=store,selected=v['producer'],shared_state_store=tmp_path/'shared',
            producer_revision='d'*40,maximum_store_bytes=16*1024**2,history_store=None,
            project_openhab=False,clock_now=lambda:NOW+timedelta(seconds=3),guard=lambda:None)
    assert read_current(tmp_path/'shared') is None
    assert read(store)['document']==v


def test_intake_read_lease_prevents_pointer_replacement_until_released(tmp_path):
    from household.source_handoff import lease
    v=packet(tmp_path);later=later_packet(v);store=tmp_path/'handoffs'
    retain(v,store=store,guard=lambda:None);item=read(store)
    with lease(item):
        with pytest.raises(BlockingIOError):retain(later,store=store,guard=lambda:None)
        assert read(store)['document']==v
    retain(later,store=store,guard=lambda:None)
    assert read(store)['document']==later


def test_projection_transport_runs_after_intake_lease_is_released(tmp_path,monkeypatch):
    import household.state_projection_transport as transport
    v=packet(tmp_path);later=later_packet(v);consumer,args=consume_args(tmp_path,monkeypatch,v)
    now=[NOW+timedelta(seconds=3)]
    args.update(project_openhab=True,clock_now=lambda:now[0])
    def projection(*a,**kw):
        now[0]=NOW+timedelta(seconds=7)
        retain(later,store=args['store'],guard=lambda:None)
        return {'status':'confirmed','automatic_actuation':False}
    monkeypatch.setattr(transport,'publish_committed_projection',projection)
    result=consumer.consume(**args)
    assert result['shared_state']['openhab_projection']['status']=='confirmed'
    assert read(args['store'])['document']==later


@pytest.mark.parametrize('outcome',['retained','deadline','superseded'])
def test_openhab_projection_precedes_optional_multiday_retention(tmp_path,monkeypatch,outcome):
    from household.forecast_graph import ForecastOpportunity
    import household.state_projection_transport as transport
    from household.weather_originals import _ORIGINAL_VALIDATIONS

    packet_original=packet(tmp_path);later=later_packet(packet_original)
    consumer,args=consume_args(tmp_path,monkeypatch,packet_original)
    owner=ForecastOpportunity(clock=args['clock_now'],guard=args['guard'])
    preparation=consumer.ForecastIntakePreparation(publication_owner=owner,clock_now=args['clock_now'],multiday_candidates=True)
    state={'state_id':'a'*64,'forecast':{'origin':NOW.isoformat()}}
    calls=[]
    validation_scopes=[]

    def commit(*,defer_multiday,**kwargs):
        calls.append('commit')
        validation_scopes.append(_ORIGINAL_VALIDATIONS.get())
        assert validation_scopes[0] is not None
        defer_multiday(state)
        return {'shared_state':{'status':'published','state_id':state['state_id']}}

    def project(*args_unused,**kwargs):
        calls.append('projection')
        if outcome=='superseded':retain(later,store=args['store'],guard=lambda:None)
        return {'status':'confirmed','automatic_actuation':False}

    def optional(original,*,store,delivery_guard):
        assert delivery_guard is None
        calls.append('multiday')
        assert _ORIGINAL_VALIDATIONS.get() is validation_scopes[0]
        assert original==state and store==args['shared_state_store']
        with pytest.raises(BlockingIOError):retain(later,store=args['store'],guard=lambda:None)
        if outcome=='deadline':raise TimeoutError('optional retention deadline')
        return dict(candidate_id='b'*64,receipt_id='c'*64,retention_id='d'*64,
                    available_at=NOW.isoformat(),available_while_fresh=True,operationally_selected=False)

    monkeypatch.setattr(consumer,'_consume_locked',commit)
    monkeypatch.setattr(transport,'publish_committed_projection',project)
    monkeypatch.setattr(preparation,'retain_multiday',optional)
    args.update(project_openhab=True,preparation=preparation,capture_inputs=lambda item:None)
    result=consumer.consume(**args)['shared_state']
    assert _ORIGINAL_VALIDATIONS.get() is None
    assert result['status']=='published' and result['state_id']==state['state_id']
    assert result['openhab_projection']['status']=='confirmed'
    assert result['multiday_candidate']['status']==('retained' if outcome=='retained' else 'unavailable')
    assert calls==(['commit','projection'] if outcome=='superseded' else ['commit','projection','multiday'])


@pytest.mark.parametrize('stop',['success','worker_budget','forecast_expiry'])
def test_committed_multiday_uses_remaining_worker_budget(tmp_path,monkeypatch,stop):
    from household.forecast_graph import ForecastOpportunity
    from household.source_handoff_worker import ForecastIntakePreparation
    import household.independent_multiday as multiday

    now=NOW
    owner=ForecastOpportunity(clock=lambda:now,guard=lambda:None)
    owner.bind(NOW)
    now+=timedelta(seconds=86)
    with pytest.raises(ValueError,match='opportunity expired'):
        owner.verify()
    charges=[]
    preparation=ForecastIntakePreparation(publication_owner=owner,clock_now=lambda:now,
        multiday_candidates=True,extended_store=tmp_path/'forecasts',
        extended_reserve=lambda size:pytest.fail('used prepublication reserve'),
        multiday_reserve=lambda size,*,guard:(guard(),charges.append(size)))
    preparation._capture=('original inputs',None,None)
    state={'forecast':{'valid_until':(NOW+timedelta(minutes=15)).isoformat()}}
    def delivery_guard():
        if stop=='worker_budget':raise TimeoutError('worker budget elapsed')
    def retain(**kwargs):
        nonlocal now
        kwargs['guard']()
        assert kwargs['frozen']=='original inputs'
        if stop=='forecast_expiry':
            now=NOW+timedelta(minutes=15)
        kwargs['reserve'](2)
        return 'retained'
    monkeypatch.setattr(multiday,'retain_from_independent',retain)
    if stop=='success':
        assert preparation.retain_multiday(state,store=tmp_path,delivery_guard=delivery_guard)=='retained'
        assert charges==[2]
    else:
        error,match=(TimeoutError,'worker budget') if stop=='worker_budget' else (ValueError,'forecast expired')
        with pytest.raises(error,match=match):
            preparation.retain_multiday(state,store=tmp_path,delivery_guard=delivery_guard)
        assert not charges
    with pytest.raises(ValueError,match='one original'):
        preparation.retain_multiday(state,store=tmp_path,delivery_guard=delivery_guard)


@pytest.mark.parametrize('operational_refusal',[False,True])
def test_projection_uses_operational_guard_after_original_preparation_expires(tmp_path,monkeypatch,operational_refusal):
    import household.state_projection_transport as transport
    v=packet(tmp_path);consumer,args=consume_args(tmp_path,monkeypatch,v)
    completed=[False];checks=[]
    def numerical_guard():
        if completed[0]:raise ValueError('numerical source expired')
    def operational_guard():
        checks.append('operational')
        if operational_refusal:raise TimeoutError('original worker budget elapsed')
    args.update(project_openhab=True,guard=numerical_guard,delivery_guard=operational_guard)
    def projection(*a,**kw):
        completed[0]=True
        with pytest.raises(ValueError,match='numerical source expired'):numerical_guard()
        kw['guard']()
        return {'status':'confirmed','automatic_actuation':False}
    monkeypatch.setattr(transport,'publish_committed_projection',projection)
    result=consumer.consume(**args)
    assert checks==['operational']
    assert result['shared_state']['status']=='published'
    assert result['shared_state']['openhab_projection']['status']==('FAILED_AFTER_STATE_PUBLICATION' if operational_refusal else 'confirmed')
    if operational_refusal:assert result['shared_state']['openhab_projection']['failure']['code']=='timeout'


def test_quota_counts_preserved_control_and_interrupted_files(tmp_path):
    v=packet(tmp_path);store=tmp_path/'handoffs';store.mkdir(mode=0o700)
    control=store/'.interrupted-pointer';raw=b'x'*16384;control.write_bytes(raw);control.chmod(0o600)
    with pytest.raises(ValueError,match='quota'):
        retain(v,store=store,guard=lambda:None,maximum_store_bytes=len(canonical(v))+8192)
    assert read(store) is None and control.read_bytes()==raw


def test_relative_or_aliased_intake_store_refused(tmp_path,monkeypatch):
    v=packet(tmp_path);monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError,match='absolute'):retain(v,store='relative',guard=lambda:None)
    assert not (tmp_path/'relative').exists()
    actual=tmp_path/'actual';actual.mkdir(mode=0o700);alias=tmp_path/'alias';alias.symlink_to(actual,target_is_directory=True)
    with pytest.raises(ValueError,match='absolute'):read(alias)


def test_acquisition_retention_needs_no_current_typed_renderer(tmp_path,monkeypatch):
    import household.source_handoff as handoff
    v=packet(tmp_path)
    monkeypatch.setattr(handoff,'source_snapshot',lambda *a,**kw:pytest.fail('acquisition used current typed renderer'))
    result=handoff.retain_collection({'status':'collected','originals':v['sources']},
        producer=v['producer'],code_revision=REV,runtime_manifest=RUNTIME,store=tmp_path/'handoffs',
        guard=lambda:None,clock_now=lambda:NOW+timedelta(seconds=2))
    assert result['status']=='retained' and not result['forecast_issued']
    assert read(tmp_path/'handoffs')['document']==v


def test_acquisition_retention_needs_no_consumer_state_publisher(tmp_path,monkeypatch):
    import sys
    import household.source_handoff as handoff
    v=packet(tmp_path)
    monkeypatch.setitem(sys.modules,'household.state_publication',None)
    result=handoff.retain_collection({'status':'collected','originals':v['sources']},
        producer=v['producer'],code_revision=REV,runtime_manifest=RUNTIME,store=tmp_path/'handoffs',
        guard=lambda:None,clock_now=lambda:NOW+timedelta(seconds=2))
    assert result['status']=='retained' and read(tmp_path/'handoffs')['document']==v


@pytest.mark.parametrize('delivery_status,timeout', [('confirmed',False),('confirmed',True),('superseded',False)])
def test_outcome_offer_only_after_forecast_delivery(tmp_path,monkeypatch,delivery_status,timeout):
    from household import state_outcome_selection, state_projection_transport, state_publication

    consumer,args=consume_args(tmp_path,monkeypatch,packet(tmp_path))
    from household.forecast_graph import ForecastOpportunity
    preparation=consumer.ForecastIntakePreparation(
        publication_owner=ForecastOpportunity(clock=args['clock_now'],guard=args['guard']),clock_now=args['clock_now'])
    current={'state_id':'a'*64}
    calls=[]
    def publish(**kwargs):
        calls.append('forecast_commit')
        return dict(state_id=current['state_id'],
            independent_forecast_preparation={'forecast_published':True},
            shared_state={'publication_retention_status':'CONFIRMED','state_id':current['state_id']})
    def deliver(*args,**kwargs):
        calls.append('delivery')
        return dict(status=delivery_status,state_id=current['state_id'])
    def offer(path,*,previous,guard,**kwargs):
        guard()
        calls.append('score_offer')
        assert path==tmp_path/'last-shared-outcome-offer.json'
        assert previous==current
        if timeout:raise TimeoutError('existing worker budget')
        return True
    monkeypatch.setattr(consumer,'_consume_locked',publish)
    monkeypatch.setattr(state_projection_transport,'publish_committed_projection',deliver)
    monkeypatch.setattr(state_publication,'read_current',lambda store:current)
    monkeypatch.setattr(state_outcome_selection,'retain_offer',offer)
    result=consumer.consume(**dict(args,preparation=preparation,capture_inputs=lambda item:None,
        publish_forecast=True,project_openhab=True,outcome_sources=(tmp_path,tmp_path/'thermal.json')))
    assert result['independent_forecast_preparation']['forecast_published'] is True
    if delivery_status=='confirmed':
        assert calls==['forecast_commit','delivery','score_offer']
        assert result['outcome_offer']['status']==('deferred' if timeout else 'prepared')
    else:
        assert calls==['forecast_commit','delivery']
        assert 'outcome_offer' not in result


def test_score_offer_refusal_keeps_original_physical_publication(tmp_path,monkeypatch):
    from household import action_history, state_outcome_selection
    from household.state_outcome_store import OutcomeUpdate
    from household.state_publication import read_current
    from test_household_state_outcome_checkpoint import report

    original=packet(tmp_path)
    consumer,args=consume_args(tmp_path,monkeypatch,original)
    now=args['clock_now']()
    row=dict(report(1),issued_at=(now-timedelta(hours=2)).isoformat(),
             confirmed_at=(now-timedelta(hours=1)).isoformat(),assessed_at=now.isoformat())
    offer=OutcomeUpdate([row],captured_at=now.isoformat(),energy_owner=tmp_path/'missing-score-owner')

    def checkpoint(*args,**kwargs):
        return dict(references=dict(event_count=3,event_watermark='a'*64,outcome_count=0,outcome_watermark=None),
                    fact_ids=['a'],history_checkpoint=True)

    monkeypatch.setattr(action_history,'record_snapshot_facts',checkpoint)
    monkeypatch.setattr(state_outcome_selection,'read_offer',lambda *a,**kw:offer)
    result=consumer.consume(**dict(args,outcome_sources=(tmp_path,tmp_path/'thermal.json')))
    state=read_current(args['shared_state_store'])
    assert result['outcome_checkpoint']=={'status':'deferred','count':0}
    assert result['status']=='source_state_published' and result['state_id']==state['state_id']
    assert state['history']['event_count']==3 and state['history']['outcome_count']==0


@pytest.mark.parametrize('encoding', ['gzip', 'plain'])
def test_lossless_handoff_rollover_and_retry(tmp_path, monkeypatch, encoding):
    import household.source_handoff as h
    import gzip
    store = tmp_path / 'store'
    first = packet(tmp_path)
    second = later_packet(first)
    options = dict(store=store, guard=lambda:None, encoding=encoding)
    retain(first, **options)
    live = read(store)
    monkeypatch.setattr(h, 'HOT_ORIGINALS', 1)
    monkeypatch.setattr(h, 'ROLLOVER_BATCH', 2)
    originals = {}
    for i in range(3):
        prior = seal(first['sources'], producer=dict(first['producer'], stage=f'/past/{i}'),
                     code_revision=REV, published_at=first['published_at'])
        path = live['path'].with_name(prior['handoff_id'] + ('.json.gz' if encoding == 'gzip' else '.json'))
        data = canonical(prior)
        if encoding == 'gzip':
            data = gzip.compress(data, mtime=123)
        path.touch(mode=0o600)
        path.write_bytes(data)
        originals[path] = (prior, data, path.stat().st_ino)
    move = h._archive_move
    def interrupted(path, target):
        move(path, target)
        raise OSError('simulated interruption')
    monkeypatch.setattr(h, '_archive_move', interrupted)
    with pytest.raises(OSError, match='interruption'):
        retain(second, **options)
    unchanged(live)
    assert sum(p.exists() for p in originals) == 2
    monkeypatch.setattr(h, '_archive_move', move)
    retain(second, **options)
    assert read(store)['document'] == second
    assert live['path'].exists()
    for path, (document, data, inode) in originals.items():
        assert not path.exists()
        target = tmp_path / 'store.archive' / path.name[:3] / path.name
        assert target.read_bytes() == data and target.stat().st_ino == inode
        assert h.historical_original(store, document['handoff_id'], encoding) == document
        target.write_bytes(b'corrupt')
        with pytest.raises(ValueError):
            h.historical_original(store, document['handoff_id'], encoding)
    assert h.historical_original(store, first['handoff_id'], encoding) == first


def test_source_archive_never_replaces_existing_file(tmp_path):
    import household.source_handoff as h
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.write_bytes(b'old')
    b.write_bytes(b'other')
    with pytest.raises(FileExistsError):
        h._archive_move(a, b)
    assert a.read_bytes() == b'old' and b.read_bytes() == b'other'


def test_companion_verification_follows_replay_package_and_rechecks_bytes(tmp_path,monkeypatch):
    from hashlib import sha256
    import earthship_energy
    from household.source_handoff import verify_runtime_files
    from household.source_handoff_worker import _source_runtime_binding
    package=tmp_path/'earthship_energy'
    package.mkdir()
    monkeypatch.setattr(earthship_energy,'__file__',str(package/'__init__.py'))
    decoder=package/'ac_evidence.py'
    decoder.write_bytes(b'original')
    deployment=tmp_path/'deployment.json'
    deployment.write_bytes(b'{}')
    deployment.chmod(0o600)
    runtime={'companion/earthship_energy/ac_evidence.py':sha256(decoder.read_bytes()).hexdigest()}
    selected=dict(stage=tmp_path,deployment_sha256=sha256(deployment.read_bytes()).hexdigest())
    binding=_source_runtime_binding(runtime,selected)
    binding.verify()
    decoder.write_bytes(b'modified')
    with pytest.raises(ValueError,match='original source-only runtime changed'):
        binding.verify()
    with pytest.raises(ValueError,match='original source-only runtime changed'):
        verify_runtime_files(runtime,stage=tmp_path)
