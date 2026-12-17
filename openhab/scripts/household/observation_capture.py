"""Fresh physical intake and exact recovery inside the existing writer exclusion."""
from datetime import timedelta
from pathlib import Path
from hashlib import sha256
import time
from .state_fields import clock
from .codec import canonical,identity


OBSERVATION_START_SECONDS = 105
OBSERVATION_STOP_SECONDS = 15


def scheduled_observation_fits(now):
    """Leave the existing forecast warm-up and publication windows to their owner."""
    from household_native_common_capture import WARM_LEAD_SECONDS
    from thermal_model.native_operational_io import _next_issue

    next_issue = _next_issue(now)
    warm_at = next_issue - timedelta(seconds=WARM_LEAD_SECONDS)
    previous_issue = next_issue - timedelta(minutes=5)
    publication_deadline = previous_issue + timedelta(seconds=85)
    service_bound = timedelta(seconds=OBSERVATION_START_SECONDS + OBSERVATION_STOP_SECONDS)
    return publication_deadline < now and now + service_bound < warm_at


class _SourceContext:
    """Reconstruct current fixed sources; never serialize private configuration."""
    def __init__(self,*,selected,producer_revision,clock_now,guard):
        from household_observation import _private_file
        from household_cycle_sources import load_cycle_settings,CycleSourceCollector
        from native_thermal_live import load_settings
        from .codec import loads
        self.guard=guard;self.selected=dict(selected)
        stage=Path(selected['stage']);self.deployment_path=stage/'deployment.json';self.cycle_path=stage/'cycle.json'
        guard();self.deployment=_private_file(self.deployment_path,262144)
        if sha256(self.deployment[0]).hexdigest()!=selected['deployment_sha256']:
            raise ValueError('selected observation deployment differs')
        self.cycle=_private_file(self.cycle_path,8192)
        if sha256(self.cycle[0]).hexdigest()!=loads(self.deployment[0]).get('cycle_sha256'):
            raise ValueError('selected observation cycle differs from deployment')
        cycle=load_cycle_settings(self.cycle_path)
        self.settings_path=Path(cycle['forecast_config']);self.settings=_private_file(self.settings_path,8192)
        settings=load_settings(self.settings_path)
        self.collector=CycleSourceCollector(token_file=settings['token_file'],openhab_base=settings['openhab_base'],
            code_revision=producer_revision,clock=clock_now)
        def original(path,value):return dict(path=str(path),sha256=None if value[0] is None else sha256(value[0] if isinstance(value[0],bytes) else value[0].encode()).hexdigest(),metadata=value[1])
        binding=dict(selected=selected,
            deployment=original(self.deployment_path,self.deployment),cycle=original(self.cycle_path,self.cycle),
            settings=original(self.settings_path,self.settings),
            private={name:original(self.collector.paths[name],value) for name,value in self.collector.private.items()},
            policies=[original(path,value) for path,maximum,value in self.collector.policy_bindings],
            registries={name:dict(path=str(self.collector.registry_paths[name]),sha256=sha256(raw).hexdigest())
                for name,raw in self.collector.registry.items()},runtime=self.collector.runtime)
        self.binding=identity(binding);self.verify()

    def verify_configuration(self):
        from household_observation import _private_file
        self.guard()
        if (_private_file(self.deployment_path,262144)!=self.deployment
                or _private_file(self.cycle_path,8192)!=self.cycle
                or _private_file(self.settings_path,8192)!=self.settings):
            raise ValueError('selected observation source configuration changed')

    def verify(self):
        self.verify_configuration();self.collector.verify_unchanged(self.verify_configuration)


def _opportunity(request,*,clock_now,already_current=False):
    now=clock(clock_now().isoformat())
    if now<clock(request['recorded_at']) or not already_current and now>=clock(request['expires_at']):
        raise ValueError('original observation publication opportunity elapsed or future')


def capture_and_consume(*, selected, store, producer_revision, history_store,
                        baseline_advice, clock_now, guard, maximum_store_bytes,
                        opportunity_started_at,opportunity_expires_at,capture_only=False,outcome_sources=None):
    from household_cycle_deadline import observation_deadline,MAX_OBSERVATION_SECONDS
    from .state_publication import read_current
    from .energy_configuration import PreparedEnergyConfiguration
    from .observation_update import prepare_observation_update
    from .observation_update_storage import retain_observation_update
    from .observation_request import retain_request
    from .observation_worker import consume
    if type(capture_only) is not bool:raise ValueError('explicit observation capture-only mode required')
    deadline=time.monotonic()+MAX_OBSERVATION_SECONDS
    def remaining():
        guard();left=deadline-time.monotonic()
        if not 0<left<=MAX_OBSERVATION_SECONDS:
            raise ValueError('original observation acquisition deadline elapsed')
        return left
    with observation_deadline(remaining()):
        previous=read_current(store)
        context=_SourceContext(selected=selected,producer_revision=producer_revision,clock_now=clock_now,guard=guard)
        def source_remaining():context.verify_configuration();return remaining()
        sources=context.collector.collect_observations(remaining=source_remaining,guard=context.verify_configuration)
        source_remaining();context.collector.verify_unchanged(source_remaining)
    def check():
        guard();context.verify()
        if not clock(opportunity_started_at)<=clock(clock_now().isoformat())<clock(opportunity_expires_at):
            raise ValueError('original observation publication opportunity elapsed or future')
    check()
    update=prepare_observation_update(power_receipt=sources['power_receipt'],
        energy_configuration=PreparedEnergyConfiguration(canonical(sources['energy_configuration'])),
        runtime_manifest=context.collector.runtime,producer_revision=producer_revision,
        expected_previous_state_id=None if previous is None else previous['state_id'],
        prepared_at=clock_now().isoformat())
    retention=retain_observation_update(update,store=store,clock_now=clock_now,guard=check,
        maximum_store_bytes=maximum_store_bytes)
    predecessor=None
    if previous is not None:
        from .observation_predecessor import prepare,retain
        predecessor=retain(prepare(store,retention,previous=previous,clock_now=clock_now,guard=check),
            store=store,clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes)
    pin,request=retain_request(store=store,retention=retention,selected=selected,producer_revision=producer_revision,
        source_binding_sha256=context.binding,started_at=opportunity_started_at,expires_at=opportunity_expires_at,
        clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes,predecessor_context=predecessor)
    captured=dict(update_id=update.to_dict()['update_id'],retention=retention,
        captured_at=sources['captured_at'],original_snapshot_id=sources['power_receipt']['snapshot']['snapshot_id'],
        request_sha256=pin,request_id=request['request_id'],automatic_actuation=False)
    if capture_only:
        return dict(status='observation_inputs_captured',observation_capture=captured,
            production_states_written=False,models_executed=False,forecast_reissued=False,automatic_actuation=False)
    result=consume(store=store,retention=retention,runtime_manifest=context.collector.runtime,
        producer_revision=producer_revision,history_store=history_store,baseline_advice=baseline_advice,
        clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes,predecessor_context=predecessor,outcome_sources=outcome_sources)
    result['observation_capture']=captured
    return result


def resume_request(*,selected,store,producer_revision,history_store,baseline_advice,
                   clock_now,guard,maximum_store_bytes,request_sha256,outcome_sources=None):
    from household_cycle_deadline import observation_deadline,MAX_OBSERVATION_SECONDS
    from .observation_request import read_request
    from .state_publication import read_current
    from .observation_worker import consume
    request,update=read_request(store,request_sha256,guard=guard)
    if request['selected']!=selected or request['producer_revision']!=producer_revision:
        raise ValueError('original observation request selected owner differs')
    previous=read_current(store)
    already=previous is not None and previous['snapshot']['snapshot_id']==update.snapshot().snapshot_id
    _opportunity(request,clock_now=clock_now,already_current=already)
    with observation_deadline(MAX_OBSERVATION_SECONDS):
        context=_SourceContext(selected=selected,producer_revision=producer_revision,clock_now=clock_now,guard=guard)
        if context.binding!=request['source_binding_sha256']:
            raise ValueError('original observation source binding differs')
    def check():
        context.verify();_opportunity(request,clock_now=clock_now,already_current=already)
    check()
    result=consume(store=store,retention=request['retention'],runtime_manifest=context.collector.runtime,
        producer_revision=producer_revision,history_store=history_store,baseline_advice=baseline_advice,
        clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes,predecessor_context=request.get('predecessor_context'),outcome_sources=outcome_sources)
    result['observation_request']=dict(request_sha256=request_sha256,request_id=request['request_id'],
        update_id=update.to_dict()['update_id'],automatic_actuation=False)
    return result
