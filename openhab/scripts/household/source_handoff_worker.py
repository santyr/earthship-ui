"""Original source intake and optional qualified forecast preparation."""
from contextlib import contextmanager,nullcontext
from datetime import timedelta
import time
from .state_fields import clock
from .decision_originals import prepare as prepare_comparisons
from .source_handoff import QualifiedForecastIntake, read, unchanged, lease, ExecutionRuntimeMismatch, verified_runtime, verify_runtime_files, source_snapshot
from .weather_originals import retained_input_reads


_INITIAL_THERMAL_RECEIPT_EXPIRED = 'current native origin receipt expired before publication'


def _preparation_failure(error,phase):
    """Bounded operator diagnostics, without exception text, locals or paths."""
    from pathlib import Path
    codes={
        'publication host OOM or worker memory-limit counters changed':'oom_or_worker_limit',
        'verified publication resources required':'resource_admission',
        'source handoff opportunity expired or future':'source_opportunity_expired',
        'shared forecast opportunity expired or future':'forecast_opportunity_expired',
        'original forecast checkpoint opportunity elapsed or future':'checkpoint_opportunity_expired',
        'component household publication opportunity elapsed':'worker_opportunity_expired',
        'original common thermal source opportunity expired':'thermal_source_opportunity_expired',
        _INITIAL_THERMAL_RECEIPT_EXPIRED:'thermal_initial_receipt_expired',
        'original thermal execution sources changed':'thermal_execution_sources_changed',
        'original thermal numerical preparation unavailable':'thermal_node_unavailable',
        'selected independent future PV support unavailable':'extended_pv_support_unavailable',
        'original selected extended geometry and PV owner required':'extended_pv_geometry_or_owner_unavailable',
        'original extended source hour unavailable':'extended_pv_weather_hour_unavailable',
        'complete original extended local day unavailable':'extended_pv_complete_day_unavailable',
    }
    frames=[];trace=error.__traceback__
    while trace is not None:
        code=trace.tb_frame.f_code
        frames.append(dict(module=Path(code.co_filename).name[:128],function=code.co_name[:128],line=trace.tb_lineno))
        frames=frames[-4:];trace=trace.tb_next
    return dict(phase=phase,code=codes.get(str(error),'unclassified'),frames=frames)


class _UnchangedSources:
    """One full original byte qualification, then fresh file custody checks.

    Like the retained-input and thermal-execution bindings, this records inode,
    ownership, mode, links, size, mtime and ctime. Clock, selection, budget and
    configuration callbacks remain separate and run on every original check.
    """
    def __init__(self,paths,validate):
        from pathlib import Path
        paths=tuple(dict.fromkeys(Path(p) for p in paths))
        if not 1<=len(paths)<=4096 or any(not p.is_absolute() or p.resolve()!=p for p in paths):
            raise ValueError('bounded resolved original source files required')
        self._failure=None;self._validate=validate
        self._bindings=tuple((p,self._signature(p)) for p in paths)
        validate()  # The original complete byte validator remains authoritative.
        self.verify()

    @staticmethod
    def _signature(path):
        s=path.lstat()
        return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

    def verify(self):
        if self._failure is not None:raise self._failure
        try:
            if any(self._signature(path)!=signature for path,signature in self._bindings):
                # Preserve original byte-gate diagnostics. Even if original
                # bytes have returned, changed custody still cannot be reused.
                self._validate()
                raise ValueError('qualified original source files changed')
        except Exception as error:
            self._failure=error
            raise


def _source_runtime_binding(runtime,selected):
    from pathlib import Path
    from .source_handoff import runtime_source_path
    paths=[Path(selected['stage'])/'deployment.json']
    paths.extend(runtime_source_path(name,selected['stage']) for name in runtime)
    return _UnchangedSources(paths,lambda:verify_runtime_files(runtime,stage=selected['stage'],deployment_sha256=selected['deployment_sha256']))


def _qualified_intake(frozen,reference,*,store,snapshot,runtime,original_replay,source_check,full_check,now):
    from pathlib import Path
    from .codec import canonical,identity
    from .weather_originals import read_forecast_inputs
    if read_forecast_inputs(store,reference).content!=frozen.content:raise ValueError('qualified retained intake differs')
    value=object.__new__(QualifiedForecastIntake)
    for key,content in dict(_frozen=frozen,_reference=canonical(reference),_store=store,_source_check=source_check,_full_check=full_check).items():
        object.__setattr__(value,key,content)
    body=frozen.to_dict();receipt=body['handoff']['sources']['power_receipt']
    refs=[reference]
    if body['weather_retention'] is not None:refs.append(body['weather_retention'])
    thermal=body.get('thermal_retention')
    if thermal is not None:
        refs.extend([thermal['capsule'],*(row['blob'] for row in thermal['sources'])])
    # These are immutable dependencies of the already byte-validated capsule.
    # Keep fresh source/file checks; avoid decoding the entire input at every
    # numerical point merely to recover the same immutable paths and signatures.
    bindings=tuple((Path(store)/'weather-blobs'/(ref['blob_sha256']+'.json'),tuple(ref['blob_signature'])) for ref in refs)
    object.__setattr__(value,'_input_bindings',bindings)
    evidence=dict(schema='earthship-qualified-forecast-intake/v1',inputs_id=body['inputs_id'],input_retention=reference,
        handoff_id=body['handoff']['handoff_id'],source_receipt_sha256=receipt['receipt_sha256'],
        decoded_snapshot_id=snapshot.snapshot_id,runtime_manifest=runtime,qualified_at=now,
        original_replay=None if original_replay is None else original_replay.evidence(),automatic_actuation=False)
    evidence['qualification_id']=identity(evidence);object.__setattr__(value,'_evidence',canonical(evidence));value.verify()
    return value


def _advice_policy(store,*,now):
    from pathlib import Path
    from .state_policy import read_effective_advice_policy_context
    try:
        return read_effective_advice_policy_context(Path(store).parent/'shared-state-policy.json',
            thermal_preferences_path=Path(store).parent/'advice-provisional-preferences.json',now=now)
    except (OSError,ValueError):return {'approved':False,'reason':'policy_unavailable'},None,lambda:None


def _advised_state(*,snapshot,forecast,history,previous_state,now,policy,baseline_advice,forecast_snapshot=None,history_checkpoint=False,outcome_update=None,comparisons=()):
    """Reuse selected trajectories and the preceding report, without inference."""
    from .advisories import coordinate_advice
    from .state_publication import assemble_household_state
    advice=None if forecast is None else coordinate_advice(snapshot=snapshot,forecast_bundle=forecast,
        candidate_scenarios=list(comparisons),capability_registry={},policy=policy,
        previous_report=None if previous_state is None else previous_state.get('advisories'),now=now,
        baseline_thermal_enabled=baseline_advice,forecast_snapshot=forecast_snapshot)
    return assemble_household_state(snapshot=snapshot,forecast=forecast,advisories=advice,
        history=history,applicability={},previous_state=previous_state,now=now,history_checkpoint=history_checkpoint,outcome_update=outcome_update)


def _advice_confirmation_status(store,state):
    if state['advisories'] is None:return {}
    from .state_advice_originals import read_confirmed_advice
    try:
        marker,_=read_confirmed_advice(store,state['state_id'])
        return dict(advice_retention_status='CONFIRMED',advice_confirmation_id=marker['confirmation_id'])
    except (OSError,ValueError,TimeoutError):return dict(advice_retention_status='FAILED_AFTER_PUBLICATION')


def _root_confirmation_status(store,state,*,guard):
    from .state_confirmation import read_confirmed_state
    try:
        marker,original=read_confirmed_state(store,state['state_id'],guard=guard)
        if original!=state:raise ValueError('confirmed current state differs')
        return dict(publication_retention_status='CONFIRMED',publication_confirmation_id=marker['confirmation_id'])
    except (OSError,ValueError,TimeoutError):return dict(publication_retention_status='FAILED_AFTER_PUBLICATION')


def _confirm_delivered_forecast(result,store,*,guard,clock_now,maximum_store_bytes):
    """Retry custody once, without rerunning preparation, publication or delivery."""
    from .state_confirmation_writer import confirm_committed_state
    from .state_publication import read_current
    shared=result['shared_state']
    delivery=shared['openhab_projection']
    if (shared.get('publication_retention_status')!='FAILED_AFTER_PUBLICATION'
            or result.get('independent_forecast_preparation',{}).get('forecast_published') is not True
            or delivery.get('status')!='confirmed'
            or not result.get('state_id')
            or delivery.get('state_id')!=result['state_id'] or shared.get('state_id')!=result['state_id']):
        return
    try:
        guard()
        current=read_current(store)
        if current is None or current['state_id']!=result['state_id']:
            shared['confirmation_retry']='superseded'
            return
        forecast=current['forecast']
        if not forecast or forecast['bundle_id']!=result.get('forecast_bundle_id'):
            shared['confirmation_retry']='different_forecast'
            return
        def check():
            guard()
            now=clock_now()
            if not clock(current['published_at'])<=now<clock(forecast['valid_until']):
                raise ValueError('forecast outside delivery window')
        check()
        marker=confirm_committed_state(store,current,clock_now=clock_now,guard=check,
            maximum_store_bytes=maximum_store_bytes)
    except (OSError,ValueError,TimeoutError) as error:
        shared['confirmation_retry']=('timeout' if isinstance(error,TimeoutError) else
            'io_error' if isinstance(error,OSError) else 'validation_refused')
        return
    shared.update(publication_retention_status='CONFIRMED',
                  publication_confirmation_id=marker['confirmation_id'],confirmation_retry='confirmed')


class ForecastIntakePreparation:
    """One existing writer opportunity over pre-issue selections and originals."""
    def __init__(self,*,publication_owner,clock_now,require_captured=False,baseline_advice=False,extended_store=None,extended_reserve=None,multiday_candidates=False,numerical_scope=None,publication_guard=None,read_retained_receipt=None,multiday_reserve=None,solar_configuration=None):
        from .forecast_graph import ForecastOpportunity
        if not isinstance(publication_owner,ForecastOpportunity):raise ValueError('common forecast opportunity required')
        if type(require_captured) is not bool:raise ValueError('explicit retained capture requirement required')
        if type(baseline_advice) is not bool:raise ValueError('explicit baseline advice selection required')
        if type(multiday_candidates) is not bool:raise ValueError('explicit multiday candidate selection required')
        if numerical_scope is not None and not callable(numerical_scope):raise ValueError('explicit numerical exclusion scope required')
        if publication_guard is not None and not callable(publication_guard):raise ValueError('explicit publication exclusion guard required')
        self._numerical_scope=numerical_scope
        self._publication_guard=publication_guard
        self._numerical_failure=None
        self.multiday_candidates=multiday_candidates;self._multiday_attempted=False
        if multiday_reserve is not None and not callable(multiday_reserve):
            raise ValueError('explicit post-publication retention capacity owner required')
        self._multiday_reserve=multiday_reserve
        self._read_retained_receipt=read_retained_receipt
        if (extended_store is None)!=(extended_reserve is None) or extended_reserve is not None and not callable(extended_reserve):
            raise ValueError('existing extended PV store and capacity owner required')
        # Optional receiver configuration is frozen before intake. Current
        # installed readers and the v4 producer remain the default.
        self._solar_configuration = None
        if solar_configuration is not None:
            from .glazing import specification
            from .codec import canonical,loads
            frozen_config = canonical(solar_configuration)
            if len(frozen_config) > 32768:
                raise ValueError('bounded glazing configuration required')
            specification(**loads(frozen_config))
            self._solar_configuration = frozen_config
        self._extended_store=extended_store;self._extended_reserve=extended_reserve;self._extension_binding=None
        self.require_captured=require_captured
        self.baseline_advice=baseline_advice
        self.publication_owner=publication_owner;self.clock=clock_now;self._capture=None;self._selections={}
        self._runtime=None
        self._prepared=None;self._bundle=None;self._weather_evidence=None;self._qualified=None
        self._checkpoint=None;self._physical_state_id=None;self._store=None;self._maximum=None
        self.recovered_preparation=False;self._thermal_owner=None
        self.thermal_failure=None
        self.extended_pv_failure=None
        self._candidate_state=None;self._advice_context=None;self._advice_forecast_snapshot=None
        self._comparisons=[]

    def capture(self,item,**arguments):
        if self._capture is not None:
            if self._capture[0].to_dict()['handoff']!=item['document']:raise ValueError('one original forecast intake required')
            if (self._capture[0].to_dict()['schema']=='earthship-frozen-forecast-intake/v3')!=arguments.get('extended_pv',False):
                raise ValueError('original captured extended geometry selection differs')
            return self._capture
        from weather_learning.production_pv_runtime import runtime_manifest
        from .forecast_opportunity import read_for_input
        previous=read_for_input(arguments['store'],item['document'])
        if previous is not None:
            self._restore_capture(item,previous,**arguments)
            return self._capture
        if self.require_captured:raise ValueError('original completed common capture required; reacquisition refused')
        runtime=runtime_manifest()
        captured=capture_selected_inputs(item,selection_context=self._selections,**arguments)
        if runtime_manifest()!=runtime:raise ValueError('independent runtime changed during original capture')
        self._runtime=runtime;self._capture=captured
        return self._capture

    def adopt(self,captured,*,weather_owner,component_owner,verify_bindings=lambda:None,thermal_owner=None):
        """Bind the exact captured owners; this does not qualify the source."""
        if self._capture is not None:raise ValueError('one original forecast intake required')
        frozen,_,weather=captured;frozen.validate_weather(weather)
        from weather_learning.production_pv_runtime import runtime_manifest
        self._runtime=runtime_manifest()
        self._capture=captured;self._thermal_owner=thermal_owner
        self._selections=dict(weather_owner=weather_owner,component_owner=component_owner,verify_bindings=verify_bindings)

    def _restore_capture(self,item,checkpoint,**arguments):
        from hashlib import sha256
        from pathlib import Path
        from .codec import loads
        from .weather_originals import read_weather_inputs,read_weather_original
        from .forecast_originals import read_original
        from .cycle_weather import CycleWeather
        from weather_learning.production_pv_runtime import ComponentOwner,runtime_manifest
        from household_observation import _private_file
        pin,record,frozen=checkpoint;data=frozen.to_dict();selected=arguments['selected'];bindings={}
        if (data['schema']=='earthship-frozen-forecast-intake/v3')!=arguments.get('extended_pv',False):
            raise ValueError('original recovered extended geometry selection differs')
        if clock(record['recorded_at'])>clock(self.clock().isoformat()):raise ValueError('future recovered forecast checkpoint refused')
        def original(path,maximum):
            path=Path(path);raw=_private_file(path,maximum);bindings[path]=(raw,maximum);return loads(raw[0])
        def verify_bindings():
            if any(_private_file(p,maximum)!=raw for p,(raw,maximum) in bindings.items()):raise ValueError('recovered selected intake configuration changed')
        def guard():arguments['guard']();unchanged(item);verify_bindings()
        if selected!=item['document']['producer'] or arguments['producer_revision']!=data['input_snapshot']['code_revision']:
            raise ValueError('same original recovered writer selection required')
        if record['runtime_manifest']!=runtime_manifest():raise ValueError('original recovered forecast runtime required')
        stage=Path(selected['stage']);deployment=original(stage/'deployment.json',262144)
        if sha256(bindings[stage/'deployment.json'][0][0]).hexdigest()!=selected['deployment_sha256']:raise ValueError('recovered native deployment differs')
        cycle=original(stage/'cycle.json',8192)
        if sha256(bindings[stage/'cycle.json'][0][0]).hexdigest()!=deployment['cycle_sha256']:raise ValueError('recovered native cycle differs')
        original(cycle['forecast_config'],8192)
        if sha256(bindings[Path(cycle['forecast_config'])][0][0]).hexdigest()!=deployment['original_bindings'].get(cycle['forecast_config']):
            raise ValueError('recovered native configuration differs')
        selection=data['component_selection'];component=None
        if selection is not None:
            if (str(arguments['profile_path'])!=selection['profile_path'] or
                    arguments['profile_sha256']!=sha256(selection['profile_raw'].encode()).hexdigest()):raise ValueError('original recovered component profile required')
            component=ComponentOwner(arguments['profile_path'],expected_sha256=arguments['profile_sha256'],clock=self.clock,guard=guard)
            if component.raw.decode()!=selection['profile_raw'] or component.model_raw.decode()!=selection['model_raw']:raise ValueError('original recovered component bytes differ')
        weather=None;weather_owner=None
        if data['weather_retention'] is not None:
            if arguments['weather_config'] is None:raise ValueError('original recovered weather owner required')
            weather=read_weather_inputs(arguments['store'],data['weather_retention'])
            weather_owner=CycleWeather(arguments['weather_config'],clock=self.clock,guard=guard)
            if weather_owner._input_authority()!=weather.to_dict()['authority']:raise ValueError('original recovered weather authority differs')
        guard();self.adopt((frozen,record['input_retention'],weather),weather_owner=weather_owner,component_owner=component,verify_bindings=verify_bindings)
        self._checkpoint=(pin,record)
        if record['phase']=='prepared':
            from .state_contracts import validate_household_state,MAX_STATE_BYTES
            candidate=loads(_private_file(Path(arguments['store'])/'objects'/(record['candidate_state_id']+'.json'),MAX_STATE_BYTES)[0])
            validate_household_state(candidate,now=candidate['published_at'])
            if (candidate['previous_state_id']!=record['physical_state_id'] or candidate['forecast']['bundle_id']!=record['candidate_bundle_id'] or
                    candidate['forecast']['selection_id']!=record['numerical_original']):raise ValueError('original recovered numerical candidate differs')
            self._prepared=read_original(arguments['store'],candidate['forecast']);self._bundle=candidate['forecast']
            if self._prepared.get('extended_pv') is not None:
                self._bind_extension(self._prepared['extended_pv'])
            self._candidate_state=candidate
            if candidate['advisories'] is not None:
                from .state_advice_originals import read_advice_original
                advice,_=read_advice_original(arguments['store'],candidate['state_id'])
                if advice['inputs']['baseline_thermal_enabled']!=self.baseline_advice:
                    raise ValueError('original recovered advice selection differs')
                self._advice_context=advice['inputs']['policy_context']
                self._advice_forecast_snapshot=advice['inputs'].get('forecast_snapshot')
                self._comparisons=advice['inputs']['candidate_scenarios']
            self._weather_evidence=None if self._prepared['weather'] is None else read_weather_original(arguments['store'],self._prepared['weather'])
            if component is not None:
                component._origin=clock(self._prepared['energy']['issued_at'])
                original=self._prepared['energy']['component']
                component._used=original is not None and original['component_window']['projection']['calibrated_segments']>0
                if self._prepared.get('extended_pv') is not None:
                    from .independent_extended_pv import read_record
                    backbone=read_record(self._prepared['extended_pv']['inputs']['backbone'])['backbone']
                    component._used=component._used or backbone['window']['projection']['calibrated_segments']>0
                component.verify()
            if self._weather_evidence is not None:
                weather_owner.product=weather_owner.owner.restore_preparation(self._weather_evidence['production'])
                weather_owner.verify()
            self.recovered_preparation=True

    def retain_capture(self,*,store,maximum_store_bytes,guard):
        from .forecast_opportunity import transition
        if self._capture is None or self._runtime is None:raise ValueError('original captured opportunity required')
        self._store=store;self._maximum=maximum_store_bytes
        if self._checkpoint is None:
            self._checkpoint=transition(store=store,phase='captured',frozen=self._capture[0],reference=self._capture[1],
                runtime_manifest=self._runtime,clock_now=self.clock,guard=guard,maximum_store_bytes=maximum_store_bytes)

    @property
    def prepared(self):
        from .codec import canonical,loads
        return None if self._prepared is None else loads(canonical(self._prepared))

    @property
    def bundle(self):
        from .codec import canonical,loads
        return None if self._bundle is None else loads(canonical(self._bundle))

    @property
    def weather_evidence(self):
        from .codec import canonical,loads
        return None if self._weather_evidence is None else loads(canonical(self._weather_evidence))

    def _bind_extension(self,extension):
        from .independent_extended_pv import read_record
        reference=extension['inputs']['backbone']
        self._extension_binding=_UnchangedSources([reference['path']],lambda:read_record(reference))

    def retain_multiday(self,state,*,store,delivery_guard=None):
        if not self.multiday_candidates:raise ValueError('explicit multiday candidate selection required')
        if self._multiday_attempted:raise ValueError('one original multiday candidate attempt required')
        self._multiday_attempted=True
        if self._extended_store is None:raise ValueError('existing candidate capacity owner required')
        from pathlib import Path
        from .independent_multiday import retain_from_independent

        guard=self.publication_owner.verify
        reserve=self._extended_reserve
        if delivery_guard is not None and self._multiday_reserve is not None:
            # The original forecast is committed. Keep the worker's deadline
            # and verify the original validity clock without requalifying intake.
            def guard():
                delivery_guard()
                if not clock(self.clock().isoformat())<clock(state['forecast']['valid_until']):
                    raise ValueError('original multiday candidate forecast expired')
            def reserve(size):
                guard()
                self._multiday_reserve(size,guard=guard)
        return retain_from_independent(state=state,preparation=self.prepared,frozen=self._capture[0],shared_store=store,
            owner_store=Path(self._extended_store).parent,clock=self.clock,reserve=reserve,guard=guard,
            read_retained_receipt=self._read_retained_receipt)

    def prepare(self,qualified):
        from .codec import canonical,loads,identity
        from .energy_configuration import PreparedEnergyConfiguration
        from .energy_source_snapshot import bind_independent_energy_snapshot
        from household_component_energy import project_independent_inputs
        from .state_cycle import bundle_from_independent_energy
        from .weather_originals import read_forecast_inputs
        if not isinstance(qualified,QualifiedForecastIntake) or self._capture is None:
            raise ValueError('consumer-qualified original forecast intake required')
        frozen,reference,weather=self._capture
        if qualified.frozen.content!=frozen.content or qualified.reference!=reference:
            raise ValueError('same captured and qualified forecast intake required')
        self.extended_pv_failure=None
        qualified.verify()
        if read_forecast_inputs(qualified._store,reference).content!=frozen.content:raise ValueError('original retained inputs changed')
        data=frozen.to_dict();origin=clock(data['native_forecast']['origin'])
        # Existing exclusion and caller budget remain in force during this wait.
        # No second service, wakeup, acquisition or new deadline is introduced.
        while clock(self.clock().isoformat())<origin:
            qualified.verify()
            remaining=(origin-clock(self.clock().isoformat())).total_seconds()
            if remaining>0:time.sleep(min(.05,remaining))
        common=self.publication_owner
        if self._qualified is not None and self._qualified is not qualified:raise ValueError('one original source qualification required')
        if self._qualified is None:
            from weather_learning.production_pv_runtime import ROOT,runtime_manifest
            def validate_runtime():
                if runtime_manifest()!=self._runtime:raise ValueError('original independent preparation runtime changed')
            runtime_sources=_UnchangedSources((ROOT/name for name in self._runtime),validate_runtime)
            original_guard=common.guard
            def guard():
                if self._numerical_failure is not None:raise self._numerical_failure
                original_guard();qualified.verify_source();self._selections['verify_bindings']()
                runtime_sources.verify()
            common.guard=guard
            self._qualified=qualified
        common.bind(origin)
        component=self._selections['component_owner'];weather_owner=self._selections['weather_owner']
        selection=data['component_selection']
        if ((component is None)!=(selection is None) or
                component is not None and (component.raw.decode()!=selection['profile_raw'] or component.model_raw.decode()!=selection['model_raw'])):
            raise ValueError('exact pre-issue selected component owner required')
        if (weather_owner is None)!=(weather is None):raise ValueError('exact pre-issue selected weather owner required')
        if component is not None:component.verify()
        if weather_owner is not None:weather_owner.verify()
        thermal_inputs=None
        if data.get('thermal_retention') is not None:
            from .weather_originals import read_thermal_inputs
            from .thermal_inputs import ThermalForecastOwner,serving_model_for_inputs
            thermal_inputs=read_thermal_inputs(qualified._store,data['thermal_retention'],guard=common.verify)
            frozen.validate_thermal(thermal_inputs,weather)
            if self._thermal_owner is None:
                model=serving_model_for_inputs(thermal_inputs,assessed_at=self.clock(),guard=common.verify)
                self._thermal_owner=ThermalForecastOwner(model,clock_now=self.clock)
            if type(self._thermal_owner) is not ThermalForecastOwner:raise ValueError('genuine original thermal owner required')
            self._thermal_owner.verify(thermal_inputs,guard=common.verify)
        elif self._thermal_owner is not None:raise ValueError('thermal owner absent from original intake')
        if self._prepared is not None:
            if self._prepared.get('thermal') is not None:
                self._thermal_owner.verify_result(self._prepared['thermal'],thermal_inputs,guard=common.verify,weather=weather)
            common.verify();return self.prepared
        if self._checkpoint is not None:
            from .forecast_opportunity import transition
            if self._checkpoint[1]['phase']!='captured':raise ValueError('prior numerical execution outcome unknown; recomputation refused')
            self._checkpoint=transition(store=self._store,phase='preparing',frozen=frozen,reference=reference,
                runtime_manifest=self._runtime,clock_now=self.clock,guard=common.verify,maximum_store_bytes=self._maximum,
                physical_state_id=self._physical_state_id)
        if self._numerical_scope is not None and self._publication_guard is None:
            raise ValueError('publication exclusion guard required for numerical release')
        def numerical():
            # Thermal's measured initial state has the earliest original expiry.
            # Deliver its immutable domain result before preparing slower siblings;
            # later root assembly must preserve this first availability and clocks.
            thermal=None
            thermal_status=dict(attempted=thermal_inputs is not None,available=False,
                reason='selected_thermal_inputs_unavailable' if thermal_inputs is None else 'selected_thermal_numerical_preparation_unavailable')
            if thermal_inputs is not None:
                try:
                    original_thermal=self._thermal_owner.prepare(thermal_inputs,qualified=qualified,common=common,weather=weather,weather_owner=weather_owner)
                    from .weather_originals import retain_thermal_result
                    thermal=retain_thermal_result(original_thermal,thermal_inputs,store=qualified._store,clock_now=self.clock,
                        guard=common.verify,maximum_store_bytes=self._maximum if self._maximum is not None else 16*1024**2,weather=weather,
                        weather_retention=data['weather_retention'] if weather_owner is not None else None)
                except (OSError,ValueError,ArithmeticError) as error:
                    self.thermal_failure=_preparation_failure(error,'thermal_preparation')
                    common.verify();self._thermal_owner.verify(thermal_inputs,guard=common.verify)
                if thermal is not None:thermal_status.update(available=True,reason=None)
            source=data['handoff']['sources'];now=self.clock()
            private=bind_independent_energy_snapshot(source_receipt=source['power_receipt'],
                energy_configuration=PreparedEnergyConfiguration(canonical(source['energy_configuration'])),
                issue=origin.isoformat(),created_at=now.isoformat(),code_revision=data['input_snapshot']['code_revision'])
            native=data['native_forecast'] if weather is None else weather.to_dict()['native_forecast']
            energy=project_independent_inputs(component,snapshot=private,forecast=native,positions=frozen.positions(weather),
                topology_source=source['load_topology_source'],load_source=source['ac_load_source'],now=now,publication_owner=common)
            common.verify();weather_prepared=None;weather_evidence=None
            if weather_owner is not None:
                try:
                    weather_prepared=weather_owner.prepare_inputs(weather)
                    weather_evidence=weather_owner.original_inputs(weather,weather_prepared,input_snapshot=data['input_snapshot'],
                        source_receipt=source['power_receipt'],input_retention=data['weather_retention'])
                except (ValueError,ArithmeticError):
                    common.verify();weather_owner.verify()
                    weather_prepared=None;weather_evidence=None
            extension=None;extension_status=None
            if data['schema']=='earthship-frozen-forecast-intake/v3':
                extension_status=dict(available=False,reason='selected_independent_extended_pv_unavailable')
                try:
                    if self._extended_store is None or component is None or weather_evidence is None:
                        raise ValueError('selected independent future PV support unavailable')
                    from .independent_extended_pv import prepare as prepare_extension
                    extension=prepare_extension(frozen=frozen,input_retention=reference,weather=weather,weather_evidence=weather_evidence,
                        weather_view=weather_prepared['weather'],energy=energy,owner=component,store=self._extended_store,
                        shared_store=qualified._store,reserve=self._extended_reserve,clock_now=self.clock,guard=common.verify)
                    self._bind_extension(extension)
                except (OSError,ValueError,ArithmeticError,KeyError,TypeError) as error:
                    self.extended_pv_failure=_preparation_failure(error,'extended_pv_preparation')
                    common.verify()
                    if component is not None:component.verify()
                    if weather_owner is not None:weather_owner.verify()
                    extension=None
                if extension is not None:extension_status=dict(available=True,reason=None)
            common.verify()
            include_solar=(self._solar_configuration is not None and data['schema']=='earthship-frozen-forecast-intake/v3')
            sunlight=None
            if include_solar and component is not None and energy['component'] is not None:
                from .solar_selection import prepare as prepare_sunlight
                try:
                    sunlight=prepare_sunlight(component.solar,energy,loads(self._solar_configuration),guard=common.verify)
                except (ValueError,ArithmeticError,KeyError,TypeError):
                    common.verify()
                    component.verify()
            common.verify();completed=self.clock().isoformat()
            if sunlight is not None and clock(energy['pv_valid_until'])<=clock(completed):
                sunlight=None
            view=None if weather_prepared is None else weather_prepared['weather']
            from .state_cycle import THERMAL_FORCING_PROJECTION
            projection_contract=THERMAL_FORCING_PROJECTION if data['schema']=='earthship-frozen-forecast-intake/v3' else None
            bundle=bundle_from_independent_energy(snapshot=data['input_snapshot'],energy_snapshot=private,energy=energy,
                available_at=completed,weather_view=view,thermal=thermal,
                thermal_status=thermal_status if data['schema'] in ('earthship-frozen-forecast-intake/v2','earthship-frozen-forecast-intake/v3') else None,
                extended_pv=extension,extended_pv_status=extension_status,projection_contract=projection_contract,
                sunlight=sunlight,expect_sunlight=include_solar)
            value=dict(schema='earthship-independent-forecast-preparation/v1',inputs_id=data['inputs_id'],input_retention=reference,
                runtime_manifest=self._runtime,
                source_qualification=qualified.evidence(),prepared_at=completed,energy_snapshot=private.to_dict(),energy=energy,
                weather=view,weather_evidence_id=None if weather_evidence is None else weather_evidence['evidence_id'],
                weather_status=dict(attempted=weather_owner is not None,available=view is not None,
                    reason=None if view is not None else 'selected_weather_owner_unavailable' if weather_owner is None else 'selected_weather_numerical_preparation_unavailable'),
                automatic_actuation=False)
            if data['schema'] in ('earthship-frozen-forecast-intake/v2','earthship-frozen-forecast-intake/v3'):
                value.update(schema='earthship-independent-forecast-preparation/v2',thermal=thermal,thermal_status=thermal_status)
            if data['schema']=='earthship-frozen-forecast-intake/v3':
                value.update(schema='earthship-independent-forecast-preparation/v4',extended_pv=extension,extended_pv_status=extension_status,projection_contract=projection_contract)
            if include_solar:
                from .preparation_contract import SUNLIGHT
                value.update(schema=SUNLIGHT,sunlight=sunlight)
            value['preparation_id']=identity(value);common.verify()
            self._prepared=loads(canonical(value));self._bundle=bundle;self._weather_evidence=weather_evidence
            return self.prepared

        from contextlib import nullcontext
        try:
            with (nullcontext() if self._numerical_scope is None else self._numerical_scope()):
                return numerical()
        except BaseException as error:
            if self._numerical_scope is not None:self._numerical_failure=error
            raise

    def publish(self,*,physical_state,store,maximum_store_bytes):
        """Commit capable products and their originals after physical facts.

        No model runs here. A verified observation-only advance can supply the
        physical predecessor before a prepared candidate becomes durable.
        """
        from .forecast_originals import _identified_draft,read_original
        from .state_publication import publish_household_state,read_current
        if self._qualified is None or self._prepared is None:raise ValueError('qualified numerical preparation required')
        policy_guard=lambda:None
        def check():
            if self._publication_guard is not None:self._publication_guard()
            self._qualified.verify();self.publication_owner.verify()
            policy_guard()
            if self._extension_binding is not None:self._extension_binding.verify()
            for name in ('component_owner','weather_owner'):
                owner=self._selections[name]
                if owner is not None:owner.verify()
        # Use the preparation's own projection to draft the candidate. Rebuilding
        # the complete original here would repeat the exact work done under
        # publication.lock at encode and again at pre-pointer readback. Existing
        # current/candidate roots still require their original to match in full.
        check();bundle=_identified_draft(self._prepared,self._bundle)
        if not bundle['products'] and bundle.get('weather') is None:raise ValueError('capable independent forecast product required')
        def confirm_weather(state):
            # The existing weather queue requires its original target declaration,
            # not merely proof that the whole state was read back. Use the actual
            # confirmation clock; never backdate targets during recovery.
            if bundle.get('weather') is not None:
                from .weather_originals import confirm_weather_publication
                confirm_weather_publication(state,store=store,now=self.clock().isoformat(),
                    guard=check,maximum_store_bytes=maximum_store_bytes)
        current=read_current(store)
        if current is not None and current['forecast']==bundle:
            read_original(store,bundle);check()
            from .state_confirmation_writer import confirm_committed_state
            confirm_committed_state(store,current,clock_now=self.clock,guard=check,maximum_store_bytes=maximum_store_bytes)
            confirm_weather(current)
            return current
        if (self._candidate_state is None and current is not None
                and current['state_id']!=physical_state['state_id']):
            from .observation_originals import verify_observation_successors
            physical_state=verify_observation_successors(store,physical_state['state_id'],current['state_id'],guard=check)
            if physical_state!=current:raise ValueError('current observation predecessor differs')
        policy,context,policy_guard=_advice_policy(store,now=self.clock().isoformat())
        advice_snapshot=None
        if self._candidate_state is not None:
            state=self._candidate_state
            if state['previous_state_id']!=physical_state['state_id'] or state['forecast']!=bundle:
                raise ValueError('original recovered advisory candidate differs')
            if self._advice_context is not None:
                # Check current sources without renewing the retained policy's
                # original read/evaluation clocks or changing its advice.
                if context is None or any(context[k]!=self._advice_context[k] for k in ('shared_original','thermal_original','thermal_access')):
                    raise ValueError('original recovered advice policy changed')
            context=self._advice_context
            advice_snapshot=self._advice_forecast_snapshot
        else:
            now=self.clock().isoformat()
            if context is not None and physical_state['snapshot']['snapshot_id']!=bundle['input_snapshot_id']:
                advice_snapshot=self._capture[0].to_dict()['input_snapshot']
            self._comparisons=prepare_comparisons(snapshot=physical_state['snapshot'],forecast=bundle,
                policy=policy,context=context,now=now,original=advice_snapshot,previous=physical_state,guard=check)
            state=_advised_state(snapshot=physical_state['snapshot'],forecast=bundle,history=physical_state['history'],
                comparisons=self._comparisons,
                previous_state=physical_state,now=now,policy=policy,baseline_advice=self.baseline_advice,forecast_snapshot=advice_snapshot)
        def checkpoint(candidate):
            if self._checkpoint is not None:
                from .forecast_opportunity import transition
                self._checkpoint=transition(store=store,phase='prepared',frozen=self._capture[0],reference=self._capture[1],
                    runtime_manifest=self._runtime,clock_now=self.clock,guard=check,maximum_store_bytes=maximum_store_bytes,
                    physical_state_id=physical_state['state_id'],candidate_state=candidate,under_lock=True)
            self._candidate_state=candidate;self._advice_context=context;self._advice_forecast_snapshot=advice_snapshot
        try:
            committed=publish_household_state(state,store=store,expected_current_id=physical_state['state_id'],guard=check,
                maximum_store_bytes=maximum_store_bytes,weather_evidence=self._weather_evidence,forecast_evidence=self._prepared,
                advice_context=context,advice_scenarios=self._comparisons,advice_baseline_enabled=self.baseline_advice,
                before_pointer=checkpoint,advice_forecast_snapshot=advice_snapshot,
                confirm_publication=True,clock_now=self.clock)
            confirm_weather(committed)
            return committed
        except Exception:
            # A failure after the atomic swap must preserve the actual commit.
            # If the read itself refuses, propagate an explicitly unknown result
            # to the consumer rather than claiming absence of a forecast.
            current=read_current(store)
            if current==state:return current
            raise


class _MissingCommonTemperature(ValueError):
    """The trusted original grid explicitly has no current receipt for a role."""


def _collect_optional_temperature(backend, *, issue, known_at):
    """Use the original segmented collector and keep weather when thermal is absent."""
    from thermal_model.temperature_history import STREAMS
    from weather_learning.native_segmented_backend import SegmentedSourceLiveBackend

    if type(backend) is not SegmentedSourceLiveBackend:
        raise ValueError('original segmented collector required for common capture')
    original_weather = backend.forecast_reader
    original_grid = backend._temperature_grid
    weather = None
    missing_role = None

    def weather_reader(**request):
        nonlocal weather
        weather = original_weather(**request)
        return weather

    def temperature_grid(stream, targets, assessed_at):
        nonlocal missing_role
        grid = original_grid(stream, targets, assessed_at)
        if (isinstance(grid, list) and grid and len(grid) == len(targets)
                and assessed_at == known_at == targets[-1] and grid[-1] == (assessed_at, None)):
            missing_role = next(role for role, identity in STREAMS.items() if identity[0] == stream)
            raise _MissingCommonTemperature()
        return grid

    # This is the fresh, issue-local backend. Preserve the exact original
    # collectors and their guards, and restore the original binding on exit.
    had_grid_override = '_temperature_grid' in vars(backend)
    backend.forecast_reader = weather_reader
    backend._temperature_grid = temperature_grid
    try:
        return backend.collect(issue=issue, known_at=known_at)
    except _MissingCommonTemperature:
        backend.verify_unchanged()
        paths = dict(backend._native_source_paths)
        if weather is None or missing_role not in STREAMS or set(paths) != set(STREAMS) or len(set(paths.values())) != 1:
            raise ValueError('original weather and one complete shared grid required')
        return dict(forecast=weather, native_source_paths=paths, missing_temperature_role=missing_role)
    finally:
        backend.forecast_reader = original_weather
        if had_grid_override:
            backend._temperature_grid = original_grid
        else:
            del backend._temperature_grid


@contextmanager
def _observe_thermal_capture_io(backend):
    """Observe this issue-local collector without changing its pinned transports."""
    budget = backend.budget
    original_open = backend.transport.opener
    original_connect = backend._connect
    has_connect_override = '_connect' in vars(backend)
    counts = dict(openhab_request_attempts=0, database_connection_attempts=0)

    def opener(request, *, timeout):
        counts['openhab_request_attempts'] += 1
        return original_open(request, timeout=timeout)

    def connect(dsn):
        before = budget.requests
        try:
            return original_connect(dsn)
        finally:
            # The original connector charges one budget slot immediately
            # before calling psycopg2. A refused admission charges none.
            counts['database_connection_attempts'] += budget.requests - before

    backend.transport.opener = opener
    backend._connect = connect
    try:
        yield counts
    finally:
        backend.transport.opener = original_open
        if has_connect_override:
            backend._connect = original_connect
        else:
            del backend._connect


def collect_common_thermal(*,native_backend,issue,known_at,remaining,guard,reuse_temperature_reads=False,allow_missing_current=False):
    """Earlier raw history phase, completed within its original ten-second lease."""
    from .thermal_inputs import SharedThermalCollection
    from thermal_model.temperature_history import STREAMS,POLICY
    from weather_temperature_evidence import TemperaturePolicy
    from household_cycle_deadline import observation_deadline
    from household_cycle import publication_temperature_reads
    check,allowance=_collection_lease(remaining,guard)
    stream,model,sensor=STREAMS['air']
    from functools import partial
    if type(allow_missing_current) is not bool:
        raise ValueError('explicit thermal input requirement needed')
    collect=partial(_collect_optional_temperature,native_backend) if allow_missing_current else None
    shared=SharedThermalCollection(native_backend,issue=issue,collect_native=collect)
    # Use the unchanged native publisher's pinned pure-decoding reuse scope.
    # All original file reads, guards and terminal source checks still execute.
    with observation_deadline(allowance),publication_temperature_reads(check,reuse_job=reuse_temperature_reads):
        check()
        shared(stream=stream,policy=TemperaturePolicy(model,sensor,**POLICY),sensor_epoch=native_backend.epochs['air'],
            targets=[known_at],assessed_at=known_at,remaining_timeout=check)
        retained=shared.detach(guard=check);check()
    return retained


def _collection_lease(remaining,guard):
    from .thermal_inputs import CollectionLease
    lease=CollectionLease(remaining,guard)
    return lease,lease.allowance


def collect_common_sources(*,collector,native_backend=None,issue,remaining,guard,retained_thermal=None):
    """Acquire one shared raw context in the common writer's original lease.

    This does not publish a handoff, select a model or run a forecast. The caller
    retains the returned originals through the existing source owner and binds
    the raw thermal inputs to that resulting physical snapshot during intake.
    """
    from .thermal_inputs import SharedThermalCollection,RetainedThermalCollection
    from household_cycle_deadline import observation_deadline
    check,allowance=_collection_lease(remaining,guard)
    if retained_thermal is not None:
        if type(retained_thermal) is not RetainedThermalCollection or native_backend is not None:
            raise ValueError('one completed original thermal acquisition required')
        shared=retained_thermal
    else:shared=SharedThermalCollection(native_backend,issue=issue)
    with observation_deadline(allowance):
        check()
        if retained_thermal is not None and clock(retained_thermal.inputs(guard=check)['forecast']['origin'])!=issue:
            raise ValueError('same original issue required for later physical capture')
        originals=collector(issue=issue,remaining=check,guard=guard,native_reader=shared,
            **({} if retained_thermal is None else dict(native_cutoff=retained_thermal.cutoff)))
        inputs=shared.inputs() if retained_thermal is None else retained_thermal.inputs(guard=check)
        check()
    return originals,inputs


def collect_selected_physical(*,selected,points,issue,guard):
    """Invoke only the original selected driver's bounded physical entry point."""
    from pathlib import Path
    from hashlib import sha256
    import os,subprocess,tempfile
    from .codec import canonical,loads
    from household_observation import _private_file
    from household_native_family import selected_interpreter
    from .thermal_inputs import RetainedThermalCollection
    if type(points) is not RetainedThermalCollection:raise ValueError('completed original raw acquisition required')
    started=time.monotonic();deadline=started+10
    def check():
        guard();left=deadline-time.monotonic()
        if not 0<left<=10:raise ValueError('original late physical collection deadline expired')
        return left
    check();points.verify(guard=check);stage=Path(selected['stage'])
    deployment=_private_file(stage/'deployment.json',262144)
    if sha256(deployment[0]).hexdigest()!=selected['deployment_sha256']:raise ValueError('original physical deployment differs')
    record=loads(deployment[0]);cycle_file=stage/'cycle.json';cycle_raw=_private_file(cycle_file,8192);cycle=loads(cycle_raw[0])
    if sha256(cycle_raw[0]).hexdigest()!=record['cycle_sha256']:raise ValueError('original physical cycle differs')
    # Physical collection needs the original executable/stage ownership, not a
    # reconstruction of live geometry and historical scoring. The original
    # retained-serving verifier still checks stage/model/configuration/source
    # custody and the exact interpreter. Numerical admission keeps its live role.
    interpreter=selected_interpreter(stage,deployment_sha256=selected['deployment_sha256'],guard=check,retained=True)
    if interpreter is None:raise ValueError('original physical interpreter required')
    # This file is transport only. The actual raw packets enter the immutable
    # power receipt; the full query files remain in their original owner store.
    directory=points.source._files[0].parent
    fd,name=tempfile.mkstemp(prefix='.common-physical-points-',dir=directory);path=Path(name);owned=os.fstat(fd)
    try:
        with os.fdopen(fd,'wb') as stream:stream.write(points.packets);stream.flush();os.fsync(stream.fileno())
        original=_private_file(path,1048576);check()
        import earthship_energy.power_evidence as companion
        env={**os.environ,'PYTHONPATH':str(stage/'sources/openhab/scripts')+':'+str(Path(companion.__file__).resolve().parents[1]),
            'PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
        run=subprocess.run([interpreter['path'],'-B',str(stage/'sources/openhab/scripts/household_cycle.py'),
            '--config',str(cycle_file),'--forecast-config',cycle['forecast_config'],'--code-revision',record['code_revision'],
            '--stage',str(stage),'--deployment-sha256',selected['deployment_sha256'],
            '--source-points',str(path),'--source-issue',issue.isoformat()],cwd=stage,env=env,capture_output=True,timeout=check())
        if run.returncode or len(run.stdout)>1048576 or len(run.stderr)>4096:raise ValueError('original physical driver refused')
        result=loads(run.stdout)
        fields=set('sources producer code_revision collector_module shared_current_point_queries retained_history_points_reused source_scope seconds'.split())
        if (not isinstance(result,dict) or set(result)!=fields or result['producer']!=selected or result['code_revision']!=record['code_revision'] or
                result['collector_module']!=str(stage/'sources/openhab/scripts/household_cycle_sources.py') or
                type(result['shared_current_point_queries']) is not int or result['shared_current_point_queries']!=0 or
                result['retained_history_points_reused'] is not True or
                result['source_scope']!='current physical points only; no thermal prediction' or
                type(result['seconds']) not in (int,float) or not 0<=result['seconds']<=10):
            raise ValueError('original physical driver reply differs')
        points.verify(guard=check);check()
        if (_private_file(path,1048576)!=original or _private_file(stage/'deployment.json',262144)!=deployment or
                _private_file(cycle_file,8192)!=cycle_raw):raise ValueError('original physical driver custody changed')
        if selected_interpreter(stage,deployment_sha256=selected['deployment_sha256'],guard=check,retained=True)!=interpreter:
            raise ValueError('original physical interpreter changed')
        check();return result['sources']
    finally:
        try:
            current=path.lstat()
            if (current.st_dev,current.st_ino)==(owned.st_dev,owned.st_ino):path.unlink()
        except FileNotFoundError:pass


@retained_input_reads()
def capture_common_opportunity(*,selected,profile_path,profile_sha256,weather_config,conditioning_selection,
                               producer_revision,store,handoff_store,maximum_store_bytes,publication_owner,clock_now,guard,query_directory=None,extended_pv=False,standby=nullcontext):
    """Pre-issue phase of the existing coordinator; retain inputs, never infer.

    Numerical publication is a later invocation of the same existing worker.
    Source/model selection, original locks and phase allowances are unchanged.
    The previous checkpoint and late intake share bounded decoded originals;
    every access still reopens and verifies all referenced source bytes.
    """
    if type(extended_pv) is not bool:raise ValueError('explicit extended geometry selection required')
    from pathlib import Path
    from .codec import loads
    from .source_handoff import retain_collection
    from household_observation import _private_file
    from household_cycle_sources import load_cycle_settings
    from native_model_serving_receipt import load_serving_selection,read_serving_model
    from native_thermal_live import load_settings,read_geometry,geometry_path,make_forecast_backend,_read_monitoring_report
    from thermal_model.native_operational_io import _next_issue,delivery_directory
    from thermal_model.capture_guard import SharedScoreLock
    from thermal_weather_source import collect_context
    from weather_learning.production_pv_runtime import runtime_manifest,ROOT
    runtime=runtime_manifest()
    def verify_runtime():
        if runtime_manifest()!=runtime:raise ValueError('original common capture runtime changed')
    runtime_binding=_UnchangedSources([ROOT/name for name in runtime],verify_runtime)
    stage=Path(selected['stage']);cycle_path=stage/'cycle.json';cycle_raw=_private_file(cycle_path,8192)
    cycle=load_cycle_settings(cycle_path);settings_path=Path(cycle['forecast_config']);settings_raw=_private_file(settings_path,8192)
    settings=load_settings(settings_path);issue=_next_issue(clock_now())
    from .forecast_opportunity import read_head,read_for_input
    from .weather_originals import read_forecast_inputs
    guard();previous=read_head(store)
    if previous is not None:
        frozen=read_forecast_inputs(store,previous[1]['input_retention']);body=frozen.to_dict();document=body['handoff']
        prior_issue=clock(document['sources']['issue'])
        if prior_issue>=issue:
            if document['producer']!=selected:raise ValueError('existing common capture belongs to another selected source')
            if prior_issue==issue and (body['schema']=='earthship-frozen-forecast-intake/v3')!=extended_pv:
                raise ValueError('existing common capture has another extended geometry selection')
            restored=read_for_input(store,document)
            if restored is None or restored[0]!=previous[0]:raise ValueError('original common capture checkpoint changed')
            guard();runtime_binding.verify()
            return dict(status='common_forecast_inputs_already_captured' if prior_issue==issue else 'common_capture_superseded',
                issue=prior_issue.isoformat(),handoff_id=document['handoff_id'],inputs_id=body['inputs_id'],
                input_retention=previous[1]['input_retention'],models_executed=False,production_states_written=False,automatic_actuation=False)
    # The original early lock must be released before the independent publisher
    # window. Scheduling/selection remains an explicit later rollout decision.
    if not issue-timedelta(seconds=52)<=clock_now()<=issue-timedelta(seconds=46):
        raise ValueError('original common preissue acquisition window required')
    failure=None
    def check():
        nonlocal failure
        if failure is not None:raise failure
        try:
            outer=guard();now=clock_now()
            runtime_binding.verify()
            if now>=issue:raise ValueError('original common capture completed after issue')
            if (_private_file(cycle_path,8192)!=cycle_raw or _private_file(settings_path,8192)!=settings_raw):
                raise ValueError('original common capture configuration changed')
            return min((issue-now).total_seconds(),outer) if type(outer) in (int,float) else (issue-now).total_seconds()
        except BaseException as error:
            failure=error;raise
    check()
    from household_cycle import publication_temperature_reads
    from .weather_originals import retained_input_reads
    with publication_temperature_reads(check):
        owners=select_capture_inputs(selected=selected,origin=issue,profile_path=profile_path,profile_sha256=profile_sha256,
            weather_config=weather_config,clock_now=clock_now,guard=check,extended_pv=extended_pv)
        with SharedScoreLock(settings['shared_lock']) as lock:
            def early():
                lock.verify();left=check()
                if clock_now()>=issue-timedelta(seconds=15):raise ValueError('original early source lock window expired')
                return left
            selection=load_serving_selection(stage,expected_deployment_sha256=selected['deployment_sha256'],assessed_at=clock_now(),guard=early)
            model=read_serving_model(selection,assessed_at=clock_now(),guard=early)
            expected_geometry=geometry_path(settings,issue)
            try:expected_geometry.lstat()
            except FileNotFoundError as error:
                # Only absence of this exact prepared issue is a normal domain
                # gap. Missing dependencies, changed bytes and unreadable files
                # still refuse; shared clock/resource failures remain sticky.
                if error.filename!=str(expected_geometry):raise
                early();geometry=None
            else:
                # An original disappearing during its qualified read is drift,
                # not initial absence. Preserve the reader's complete refusal.
                geometry=read_geometry(settings,issue=issue,guard=early)
            query=delivery_directory(settings,issue) if query_directory is None else Path(query_directory)
            backend=make_forecast_backend(settings,evidence_directory=query,guard=early)
            # Spend the existing idle interval before acquisition, rather than
            # aging initial temperature receipts while waiting for late power.
            # One original query still has ten seconds, and its actual cutoff
            # and receipt clocks flow unchanged into both physical and thermal
            # inputs. Release this lock before the original late power phase.
            history_target=issue-timedelta(seconds=25)
            with standby(history_target):
                while clock_now()<history_target:
                    early()
                    left=(history_target-clock_now()).total_seconds()
                    if left>0:time.sleep(min(.1,left))
            phase=time.monotonic();cutoff=clock_now()
            with _observe_thermal_capture_io(backend) as thermal_capture_io:
                retained=collect_common_thermal(native_backend=backend,issue=issue,known_at=cutoff,
                    remaining=lambda:10-(time.monotonic()-phase),guard=early,reuse_temperature_reads=True,allow_missing_current=True)
            early()
            early_seconds=time.monotonic()-phase
        inputs=retained.inputs(guard=check);conditioning=None
        thermal_available=geometry is not None and 'missing_temperature_role' not in inputs
        # A selected common weather owner supplies thermal's numerical forcing
        # through make_parent/build_capture later in this same opportunity.
        # Do not also acquire an older compatibility publication that is never
        # used by that path but would remain a replay/retirement dependency.
        # Without a common owner, preserve the existing optional conditioning.
        if owners.weather_owner is None and thermal_available and (conditioning_selection is not None or inputs['forecast'].get('source')=='weathernext3'):
            path=Path.home()/'.config/earthship-weather/thermal-weather-selection.json' if conditioning_selection is None else conditioning_selection
            try:
                conditioning=collect_context(selection=path,forecast=inputs['forecast'],geometry=geometry,issue=issue,
                    sensor_epoch=model.candidate['fit']['sensor_epochs']['outdoor'],guard=check,clock=clock_now)
            except (OSError,ValueError,KeyError):
                # Preserve the original optional-correction policy. A shared
                # source/resource refusal is sticky and cannot be absorbed here.
                check()
        available=clock_now()
        report=(_read_monitoring_report(Path(settings['evidence_directory']),settings['artifact_sha256'],available)
                if thermal_available else None)
        target=issue-timedelta(seconds=15)
        while clock_now()<target:
            check()
            remaining=(target-clock_now()).total_seconds()
            if remaining>0:time.sleep(min(.1,remaining))
        phase=time.monotonic();sources=collect_selected_physical(selected=selected,points=retained,issue=issue,guard=check)
        late_seconds=time.monotonic()-phase
        from .state_fields import clock as instant
        inverter=sources['power_receipt']['snapshot']['domains']['energy']['inverter_output_w']
        if inverter['value'] is None or instant(inverter['evidence']['valid_until'])<=issue:
            raise ValueError('original late inverter evidence unavailable at issue')
        check();retain_collection(dict(status='collected',originals=sources),producer=selected,
            code_revision=sources['power_receipt']['snapshot']['code_revision'],runtime_manifest=sources['power_receipt']['runtime_manifest'],
            store=handoff_store,guard=check,clock_now=clock_now,storage=cycle.get('source_handoff_storage'))
        item=read(handoff_store)
        thermal=None if not thermal_available else dict(model=model,inputs=inputs,geometry=geometry,inputs_available_by=available,source_profile='segmented-v1',
            monitoring_report=report,weather_conditioning=conditioning)
        selections={}
        with lease(item),retained_input_reads():
            captured=capture_selected_inputs(item,selected=selected,profile_path=profile_path,profile_sha256=profile_sha256,
                weather_config=weather_config,producer_revision=producer_revision,store=store,maximum_store_bytes=maximum_store_bytes,
                clock_now=clock_now,guard=check,selection_context=selections,thermal_sources=thermal,preselected=owners,retained_thermal=retained,extended_pv=extended_pv)
            session=ForecastIntakePreparation(publication_owner=publication_owner,clock_now=clock_now)
            session.adopt(captured,**selections);session.retain_capture(store=store,maximum_store_bytes=maximum_store_bytes,guard=check)
        check()
        # Report only bounded facts observed during this acquisition. Keep
        # diagnostics outside the frozen intake and the published forecast.
        intake=captured[0].to_dict()
        role=inputs.get('missing_temperature_role')
        thermal_capture=dict(geometry_present=geometry is not None,
            missing_temperature_role=role if role in ('air','mass','outdoor') else None,
            inputs_retained=intake.get('thermal_retention') is not None)
        return dict(status='common_forecast_inputs_captured',issue=issue.isoformat(),handoff_id=item['document']['handoff_id'],
            inputs_id=intake['inputs_id'],input_retention=captured[1],early_capture_seconds=early_seconds,
            thermal_capture=thermal_capture,
            late_capture_seconds=late_seconds,thermal_capture_io=thermal_capture_io,
            models_executed=False,production_states_written=False,automatic_actuation=False)


THERMAL_SOURCE_FIELDS={'model','inputs','geometry','inputs_available_by','source_profile','monitoring_report','weather_conditioning'}


def _thermal_sources(value):
    if value is not None and (not isinstance(value,dict) or set(value)!=THERMAL_SOURCE_FIELDS):
        raise ValueError('closed original thermal source selection required')
    return value


class _CaptureSelections:
    __slots__=('key','root','site','weather_owner','component_owner','calendar','extended_calendar','verify_bindings','astro_source')
    def __init__(self,*a,**kw):raise TypeError('capture selections come from the original selected owners')
    def __setattr__(self,*a):raise AttributeError('immutable capture selections')


def _capture_selection_key(selected,origin,profile_path,profile_sha256,weather_config,extended_pv=False):
    from .codec import canonical
    return canonical(dict(selected=selected,origin=origin.isoformat(),profile_path=str(profile_path),
        profile_sha256=profile_sha256,weather_config=None if weather_config is None else str(weather_config),extended_pv=extended_pv))


def select_capture_inputs(*,selected,origin,profile_path,profile_sha256,weather_config,clock_now,guard,extended_pv=False):
    """Resolve owners and optional Astro before numerical acquisition; no inference."""
    from pathlib import Path
    from hashlib import sha256
    from .codec import loads
    from household_observation import _private_file
    from .cycle_weather import CycleWeather
    from weather_learning.production_pv_runtime import ComponentOwner
    from weather_learning.native_backend import native_source
    from site_daylight import read_selected_calendar_window
    from zoneinfo import ZoneInfo
    if type(extended_pv) is not bool:raise ValueError('explicit extended geometry selection required')
    bindings={}
    def original(path,maximum):
        path=Path(path);raw=_private_file(path,maximum);bindings[path]=(raw,maximum);return loads(raw[0])
    def verify_bindings():
        if any(_private_file(p,maximum)!=raw for p,(raw,maximum) in bindings.items()):raise ValueError('selected intake configuration changed')
    def continuous_guard():
        guard();verify_bindings()
    def check():
        continuous_guard()
        if clock(clock_now().isoformat())>origin:raise ValueError('selected intake capture completed after issue')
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
        try:weather_owner=CycleWeather(weather_config,clock=clock_now,guard=continuous_guard)
        except (OSError,ValueError,TimeoutError):check()
        if weather_owner is not None and (Path(weather_owner.config['archive'])!=root or weather_owner.owner.site!=site):
            raise ValueError('same native and weather archive/site authority required')
    component_owner=None
    try:component_owner=ComponentOwner(profile_path,expected_sha256=profile_sha256,clock=clock_now,guard=continuous_guard)
    except (OSError,ValueError,TimeoutError):check()
    calendar=None;extended_calendar=None
    if component_owner is not None:
        zone=ZoneInfo(site.timezone);day=origin.astimezone(zone).date();end=(origin+timedelta(hours=24)).astimezone(zone).date()
        dates=[(day+timedelta(days=i)).isoformat() for i in range((end-day).days+1)]
        try:
            calendar=read_selected_calendar_window(dates,clock_now(),selection_reader=lambda:(selected['stage'],selected['deployment_sha256']),
                expected_site=dict(latitude=site.latitude,longitude=site.longitude,altitude_m=None))
        except (OSError,ValueError,TimeoutError):check()
        if extended_pv:
            dates=[(day+timedelta(days=i)).isoformat() for i in range(10)]
            try:
                extended_calendar=read_selected_calendar_window(dates,clock_now(),selection_reader=lambda:(selected['stage'],selected['deployment_sha256']),
                    expected_site=dict(latitude=site.latitude,longitude=site.longitude,altitude_m=None))
            except (OSError,ValueError,TimeoutError):check()
    astro_source=None
    if weather_owner is not None:
        from .weather_astro import capture_astro_source
        token_path=Path(settings['token_file'])
        def token_reader():
            raw=_private_file(token_path,4096);bindings[token_path]=(raw,4096)
            return raw[0].decode().strip()
        astro_source=capture_astro_source(base=settings['openhab_base'],token_reader=token_reader,clock=clock_now,guard=check)
    check()
    result=object.__new__(_CaptureSelections)
    for name,value in dict(key=_capture_selection_key(selected,origin,profile_path,profile_sha256,weather_config,extended_pv),
            root=root,site=site,weather_owner=weather_owner,component_owner=component_owner,calendar=calendar,
            extended_calendar=extended_calendar,verify_bindings=verify_bindings,astro_source=astro_source).items():object.__setattr__(result,name,value)
    return result


def capture_selected_inputs(item,*,selected,profile_path,profile_sha256,weather_config,producer_revision,
                            store,maximum_store_bytes,clock_now,guard,selection_context=None,thermal_sources=None,preselected=None,retained_thermal=None,extended_pv=False):
    """Freeze one selected owner set and the original forcing before issue."""
    from .codec import canonical,loads
    from weather_learning.archive import Archive
    from weather_learning.native_forecast import load_native_forecast
    if item['document']['producer']!=selected:raise ValueError('same selected intake producer required')
    origin=clock(item['document']['sources']['issue'])
    def original_guard():guard();unchanged(item)
    owners=preselected
    if owners is None:
        owners=select_capture_inputs(selected=selected,origin=origin,profile_path=profile_path,profile_sha256=profile_sha256,
            weather_config=weather_config,clock_now=clock_now,guard=original_guard,extended_pv=extended_pv)
    if (type(owners) is not _CaptureSelections or
            owners.key!=_capture_selection_key(selected,origin,profile_path,profile_sha256,weather_config,extended_pv)):
        raise ValueError('same original preselected capture owners required')
    def check():
        original_guard();owners.verify_bindings()
        if clock(clock_now().isoformat())>origin:raise ValueError('selected intake capture completed after issue')
    check();_thermal_sources(thermal_sources)
    if retained_thermal is not None:
        from .thermal_inputs import RetainedThermalCollection
        if type(retained_thermal) is not RetainedThermalCollection:raise ValueError('original retained common acquisition required')
        native=retained_thermal.inputs(guard=check)['forecast']
        if thermal_sources is not None and canonical(native)!=canonical(thermal_sources['inputs']['forecast']):
            raise ValueError('same original retained thermal forcing required')
    elif thermal_sources is None:
        native=load_native_forecast(Archive.open_readonly(owners.root),origin=origin,available_by=clock_now(),horizon_hours=24,site=owners.site)
    else:
        native=loads(canonical(thermal_sources['inputs']['forecast']))
    if native is None:raise ValueError('original native archive forcing unavailable')
    if native['site']!=dict(latitude=owners.site.latitude,longitude=owners.site.longitude,timezone=owners.site.timezone):
        raise ValueError('same original native forcing site required')
    check()
    result=capture_forecast_inputs(item,native_forecast=native,weather_owner=owners.weather_owner,component_owner=owners.component_owner,
        calendar=owners.calendar,producer_revision=producer_revision,store=store,maximum_store_bytes=maximum_store_bytes,
        clock_now=clock_now,guard=check,thermal_sources=thermal_sources,thermal_capture=retained_thermal is not None,
        **(dict(astro_source=owners.astro_source) if owners.astro_source is not None else {}),
        **(dict(extended_calendar=owners.extended_calendar,extended_pv=True) if extended_pv else {}))
    if selection_context is not None:
        if not isinstance(selection_context,dict) or selection_context:raise ValueError('one original intake selection context required')
        selection_context.update(weather_owner=owners.weather_owner,component_owner=owners.component_owner,verify_bindings=owners.verify_bindings)
    return result


def capture_forecast_inputs(item,*,native_forecast,weather_owner,component_owner,calendar,
                           producer_revision,store,maximum_store_bytes,clock_now,guard,thermal_sources=None,thermal_capture=False,extended_calendar=None,extended_pv=False,astro_source=None):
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
    if type(extended_pv) is not bool or not extended_pv and extended_calendar is not None:
        raise ValueError('explicit extended geometry capture selection required')
    document=validate(item['document']);origin=clock(document['sources']['issue'])
    def check():
        outer=guard();unchanged(item);now=clock(clock_now().isoformat())
        if not clock(document['published_at'])<=now<=origin:
            raise ValueError('original pre-issue intake capture opportunity elapsed or future')
        seconds=(origin-now).total_seconds()
        # The existing segmented adapter can check this fixed issue deadline
        # locally between full original source/owner callbacks. Exact-boundary
        # synthetic/replay callers keep their original unbatched behavior.
        if seconds==0:return None
        return min(seconds,outer) if type(outer) in (int,float) else seconds
    if type(thermal_capture) is not bool:raise ValueError('explicit common thermal capture scope required')
    check();validate_native_forecast(native_forecast);_thermal_sources(thermal_sources)
    if thermal_sources is not None and canonical(thermal_sources['inputs']['forecast'])!=canonical(native_forecast):
        raise ValueError('one literal original native forcing required for common intake')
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
            inputs_available_by=clock_now().isoformat(),input_snapshot_id=snapshot['snapshot_id'],source_receipt_sha256=receipt['receipt_sha256'],
            **(dict(astro_source=astro_source) if astro_source is not None else {}))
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
    thermal=None
    if thermal_sources is not None:
        from .thermal_inputs import freeze_thermal_inputs
        # Bind the genuine original model and raw inputs only after the common
        # physical snapshot identity exists. No thermal output is an input.
        check()
        try:
            thermal=freeze_thermal_inputs(**thermal_sources,issue=origin,
                input_snapshot_id=snapshot['snapshot_id'],source_receipt_sha256=receipt['receipt_sha256'],
                clock_now=clock_now,guard=check)
        except ValueError as error:
            if str(error) not in (_INITIAL_THERMAL_RECEIPT_EXPIRED,'current native origin receipt unavailable'):
                raise
            check()
    if thermal is not None:
        from .weather_originals import retain_thermal_inputs
        thermal_ref=retain_thermal_inputs(thermal,store=store,clock_now=clock_now,guard=check,
            maximum_store_bytes=maximum_store_bytes)
        frozen=frozen.bind_thermal(thermal,thermal_ref,captured_at=clock_now().isoformat(),weather=weather)
    elif thermal_capture or thermal_sources is not None:
        # The existing v2 contract explicitly permits absent thermal inputs.
        # Keep this fact through numerical restore and domain status assembly.
        frozen=frozen.bind_thermal(None,None,captured_at=clock_now().isoformat(),weather=weather)
    if extended_pv:
        geometry=None
        try:
            if extended_calendar is not None:
                source=loads(canonical(extended_calendar['source']));originals={}
                for ref in source['packets']:
                    check();originals[ref['path']]=_private_file(Path(ref['path']),CALENDAR_BYTES)[0].decode()
                geometry=dict(source=source,originals=originals)
            extended=frozen.bind_extended_geometry(geometry,captured_at=clock_now().isoformat(),weather=weather)
        except (OSError,ValueError):
            check()  # Extended-file refusal cannot hide a shared source/clock refusal.
            extended=frozen.bind_extended_geometry(None,captured_at=clock_now().isoformat(),weather=weather)
        frozen=extended
    check();reference=retain_forecast_inputs(frozen,store=store,clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes)
    if read_forecast_inputs(store,reference).content!=frozen.content:raise ValueError('retained forecast intake differs')
    check()
    return frozen,reference,weather


def consume(*,store,selected,shared_state_store,producer_revision,maximum_store_bytes,
            history_store,project_openhab,clock_now,guard,replay_deadline=None,capture_inputs=None,preparation=None,publish_forecast=False,delivery_guard=None,outcome_sources=None):
    if delivery_guard is not None and not callable(delivery_guard):raise ValueError('explicit operational delivery guard required')
    if capture_inputs is not None and not callable(capture_inputs):raise ValueError('explicit pre-issue capture callback required')
    if preparation is not None and (not isinstance(preparation,ForecastIntakePreparation) or capture_inputs is None):raise ValueError('captured intake preparation session required')
    if type(publish_forecast) is not bool or publish_forecast and preparation is None:raise ValueError('qualified preparation required for independent publication')
    item=read(store)
    if item is None:return None
    from .weather_originals import retained_input_reads
    pending_multiday=None
    def defer_multiday(state):
        nonlocal pending_multiday
        pending_multiday=state
    # Preserve pure validation of the same intake across the two leases.
    # OpenHAB delivery still runs outside the lease, and optional retention
    # reacquires that exact intake before re-reading and hashing originals.
    with retained_input_reads():
        with lease(item):
            result=_consume_locked(item=item,selected=selected,shared_state_store=shared_state_store,
                producer_revision=producer_revision,maximum_store_bytes=maximum_store_bytes,
                history_store=history_store,clock_now=clock_now,guard=guard,replay_deadline=replay_deadline,capture_inputs=capture_inputs,preparation=preparation,publish_forecast=publish_forecast,
                defer_multiday=defer_multiday,outcome_sources=outcome_sources)
        if result is not None and project_openhab:
            from .state_projection_transport import attempt_committed_projection
            delivery=attempt_committed_projection(shared_state_store,guard=guard if delivery_guard is None else delivery_guard,
                clock_now=lambda:clock_now().isoformat())
            result['shared_state']['openhab_projection']=delivery
            if delivery_guard is not None and publish_forecast:
                _confirm_delivered_forecast(result,shared_state_store,guard=delivery_guard,
                    clock_now=clock_now,maximum_store_bytes=maximum_store_bytes)
        if pending_multiday is not None:
            # Deliver the operational forecast before optional candidate retention
            # competes for the remainder of the same run.
            try:
                with lease(item):
                    marker=preparation.retain_multiday(pending_multiday,store=shared_state_store,delivery_guard=delivery_guard)
                candidate=dict(status='retained',origin=pending_multiday['forecast']['origin'],
                    **{k:marker[k] for k in ('candidate_id','receipt_id','retention_id','available_at',
                                            'available_while_fresh','operationally_selected')})
            except (OSError,ValueError,TimeoutError,KeyError,TypeError) as error:
                candidate=dict(status='unavailable',reason='original_multiday_candidate_retention_refused',
                    failure=_preparation_failure(error,'multiday_retention'),operationally_selected=False)
            result['shared_state']['multiday_candidate']=candidate
    if outcome_sources is not None and result is not None:
        from .state_outcome_selection import retain_offer
        from .state_publication import read_current

        phase=result.get('independent_forecast_preparation',{})
        delivery=result['shared_state'].get('openhab_projection',{})
        if (phase.get('forecast_published') is True
                and result['shared_state'].get('publication_retention_status')=='CONFIRMED'
                and (not project_openhab or delivery.get('status')=='confirmed'
                     and delivery.get('state_id')==result['state_id'])):
            energy_owner,thermal_config=outcome_sources
            remaining_guard=delivery_guard if delivery_guard is not None else guard
            try:
                current=read_current(shared_state_store)
                if current is None or current['state_id']!=result['state_id']:
                    raise ValueError('published state advanced before outcome selection')
                offered=retain_offer(energy_owner/'last-shared-outcome-offer.json',store=shared_state_store,
                    previous=current,energy_owner=energy_owner,thermal_config=thermal_config,
                    clock_now=clock_now,guard=remaining_guard)
                result['outcome_offer']={'status':'prepared' if offered else 'unchanged'}
            except (OSError,ValueError,TimeoutError):
                result['outcome_offer']={'status':'deferred'}
    if result is not None and preparation is not None:
        from .state_monitoring import attach_worker_execution
        result=attach_worker_execution(result,preparation.publication_owner)
    return result


def _consume_locked(*,item,selected,shared_state_store,producer_revision,maximum_store_bytes,defer_multiday,
                    history_store,clock_now,guard,replay_deadline=None,capture_inputs=None,preparation=None,publish_forecast=False,outcome_sources=None):
    from .state_publication import read_current,assemble_household_state,publish_household_state
    document=item['document'];now=clock_now().isoformat()
    if document['producer']!=selected:return None  # A prior family cannot replace current inputs.
    if clock(now)>=clock(document['sources']['captured_at'])+timedelta(seconds=85):return None
    previous=read_current(shared_state_store)
    physical_at=clock(document['sources']['power_receipt']['snapshot']['as_of'])
    recovering=False;retaining_current=False
    if previous is not None and clock(previous['snapshot']['as_of'])>=physical_at:
        if preparation is None:return None
        from .forecast_opportunity import read_for_input
        checkpoint=read_for_input(shared_state_store,document)
        if checkpoint is None:return None
        same_source=previous['snapshot']['operating_context'].get('original_snapshot_id')==document['sources']['power_receipt']['snapshot']['snapshot_id']
        newer_observation=(clock(previous['snapshot']['as_of'])>physical_at and
            previous['component_status'].get('observation_original')==dict(available=True,reason=None))
        if not same_source and not newer_observation:return None
        if newer_observation:
            from .observation_originals import read_snapshot_original
            _,observed=read_snapshot_original(shared_state_store,previous['snapshot']['snapshot_id'],guard=guard)
            if observed.to_dict()['snapshot']!=previous['snapshot']:
                raise ValueError('current observation snapshot differs from its original')
        _,record,_=checkpoint
        if record['phase']=='prepared' and previous['forecast'] is not None and previous['forecast']['bundle_id']==record['candidate_bundle_id']:
            from .forecast_originals import read_original
            guard();unchanged(item);read_original(shared_state_store,previous['forecast'])
            from .state_confirmation_writer import confirm_committed_state
            try:confirm_committed_state(shared_state_store,previous,clock_now=clock_now,guard=guard,maximum_store_bytes=maximum_store_bytes)
            except (OSError,ValueError,TimeoutError):pass
            return dict(status='independent_forecast_already_published',state_id=previous['state_id'],handoff_id=document['handoff_id'],
                forecast_bundle_id=previous['forecast']['bundle_id'],production_states_written=False,forecast_reissued=False,
                models_executed=False,automatic_actuation=False,shared_state=dict(status='already_published',state_id=previous['state_id'],source_only=False,
                    **_advice_confirmation_status(shared_state_store,previous),**_root_confirmation_status(shared_state_store,previous,guard=guard)))
        if record['phase']=='captured' and newer_observation:
            # The original input is still untouched. Use the already committed
            # newer facts as publication predecessor, never as model inputs.
            if previous['forecast'] is not None and clock(previous['forecast']['origin'])>=clock(document['sources']['issue']):return None
            retaining_current=True
        else:
            if record['physical_state_id'] is not None and record['physical_state_id']!=previous['state_id']:return None
            recovering=True
    capture_status=None;captured=None
    if capture_inputs is not None:
        try:
            frozen,reference,_=capture_inputs(item)
            from .source_handoff import FrozenForecastIntake
            from .weather_originals import read_forecast_inputs
            if (not isinstance(frozen,FrozenForecastIntake) or frozen.to_dict()['handoff']!=document or
                    read_forecast_inputs(shared_state_store,reference).content!=frozen.content):
                raise ValueError('same original retained forecast intake required')
            if preparation is not None:
                preparation.retain_capture(store=shared_state_store,maximum_store_bytes=maximum_store_bytes,guard=guard)
            capture_status=dict(status='inputs_retained',inputs_id=frozen.to_dict()['inputs_id'],retention_id=reference['receipt_id'],
                retention=reference,models_executed=False)
            captured=(frozen,reference)
        except (OSError,ValueError,TimeoutError) as error:
            # A missed capture opportunity must not suppress fresh facts. A
            # shared source/resource refusal remains fatal on the recheck.
            guard();unchanged(item)
            capture_status=dict(status='unavailable',reason='preissue_capture_refused',models_executed=False,
                failure=_preparation_failure(error,'capture'))
    original_replay=None
    try:runtime=verified_runtime(document,stage=selected['stage'])
    except ExecutionRuntimeMismatch:
        from .source_handoff_replay import prepare
        remaining=(clock(document['sources']['captured_at'])+timedelta(seconds=85)-clock(clock_now().isoformat())).total_seconds()-1
        opportunity=time.monotonic()+max(0,remaining)
        original_replay=prepare(document,guard=guard,deadline=opportunity if replay_deadline is None else min(opportunity,replay_deadline))
        runtime=original_replay.receipt_for(document)['runtime_manifest']
    source_files=_source_runtime_binding(runtime,selected)
    def verify_source():
        unchanged(item);source_files.verify()
        if not clock(document['published_at'])<=clock(clock_now().isoformat())<clock(document['sources']['captured_at'])+timedelta(seconds=85):
            raise ValueError('source handoff opportunity expired or future')
    def check():guard();verify_source()
    check()
    now=clock_now().isoformat()  # Decoding time cannot keep an expired field or bundle fresh.
    snapshot=source_snapshot(document,runtime_manifest=runtime,code_revision=producer_revision,now=now,original_replay=original_replay)
    history={};history_failed=False;history_checkpoint=False
    if history_store is not None and not recovering and not retaining_current:
        from .state_history_catalog import history_writer
        from .action_history import record_snapshot_facts
        try:
            recorded=record_snapshot_facts(snapshot.to_dict(),store=history_writer(history_store),available_at=now,guard=check,
                original_snapshot=document['sources']['power_receipt']['snapshot'])
            history=recorded['references'];history_checkpoint=recorded.get('history_checkpoint',False)
        except (OSError,ValueError):history_failed=True
    outcome_status=None
    if recovering or retaining_current:
        state=previous;forecast=state['forecast'];history=state['history']
        # Recovery may follow a pointer commit whose marker write failed. Only
        # the still-selected root can be confirmed, using the actual owner clock.
        from .state_confirmation_writer import confirm_committed_state
        try:confirm_committed_state(shared_state_store,state,clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes)
        except (OSError,ValueError,TimeoutError):pass
    else:
        forecast=None if previous is None else previous['forecast']
        if forecast is not None and clock(forecast['valid_until'])<=clock(now):forecast=None
        advice_context=None;advice_guard=lambda:None;advice_snapshot=None
        policy=None
        if preparation is not None:
            policy,advice_context,advice_guard=_advice_policy(shared_state_store,now=now)
            if advice_context is not None and forecast is not None and snapshot.snapshot_id!=forecast['input_snapshot_id']:
                from .forecast_originals import STATUS,read_advice_snapshot
                if STATUS in forecast['component_status']:
                    advice_snapshot=read_advice_snapshot(shared_state_store,forecast)

        def physical_guard():
            check();advice_guard()

        comparisons=prepare_comparisons(snapshot=snapshot.to_dict(),forecast=forecast,policy=policy,
            context=advice_context,now=now,original=advice_snapshot,previous=previous,guard=physical_guard)
        def publish_physical(outcome_update):
            if policy is None:
                candidate=assemble_household_state(snapshot=snapshot,forecast=forecast,advisories=None,
                    history=history,applicability={},previous_state=previous,now=now,
                    history_checkpoint=history_checkpoint,outcome_update=outcome_update)
            else:
                candidate=_advised_state(snapshot=snapshot.to_dict(),forecast=forecast,history=history,comparisons=comparisons,
                    previous_state=previous,now=now,policy=policy,baseline_advice=preparation.baseline_advice,
                    forecast_snapshot=advice_snapshot,history_checkpoint=history_checkpoint,outcome_update=outcome_update)
            return publish_household_state(candidate,store=shared_state_store,
                expected_current_id=None if previous is None else previous['state_id'],
                guard=physical_guard,maximum_store_bytes=maximum_store_bytes,
                confirm_publication=True,clock_now=clock_now,
                advice_context=advice_context if candidate['advisories'] is not None else None,advice_scenarios=comparisons,
                advice_baseline_enabled=False if preparation is None else preparation.baseline_advice,
                advice_forecast_snapshot=advice_snapshot,outcome_update=outcome_update)

        offered_outcomes=None
        if outcome_sources is not None and history_checkpoint:
            from .state_outcome_selection import read_offer
            energy_owner,thermal_config=outcome_sources
            try:
                offered_outcomes=read_offer(energy_owner/'last-shared-outcome-offer.json',store=shared_state_store,
                    previous=previous,now=now,energy_owner=energy_owner,thermal_config=thermal_config)
                outcome_status='attached' if offered_outcomes is not None else 'unchanged'
            except (OSError,ValueError,TimeoutError):
                physical_guard();outcome_status='deferred'
        from .state_outcome_store import OutcomeAttachmentUnavailable
        try:
            state=publish_physical(offered_outcomes)
        except OutcomeAttachmentUnavailable:
            if offered_outcomes is None:raise
            physical_guard();outcome_status='deferred';state=publish_physical(None)
    result=dict(status='source_state_retained_for_forecast' if retaining_current else 'source_state_already_published' if recovering else 'source_state_published',state_id=state['state_id'],
        handoff_id=document['handoff_id'],forecast_bundle_id=None if forecast is None else forecast['bundle_id'],
        production_states_written=not (recovering or retaining_current),history_available=not history_failed and bool(history),
        forecast_reissued=False,models_executed=False,automatic_actuation=False)
    result['shared_state']=dict(status='published',state_id=state['state_id'],source_only=True,
        **_advice_confirmation_status(shared_state_store,state),
        **_root_confirmation_status(shared_state_store,state,guard=check))
    if outcome_status is not None:result['outcome_checkpoint']={'status':outcome_status,'count':state['history'].get('outcome_count',0)}
    if original_replay is not None:result['original_power_replay']=original_replay.evidence()
    if capture_status is not None:result['independent_forecast_inputs']=capture_status
    if preparation is not None:
        if captured is None:
            result['independent_forecast_preparation']=dict(status='unavailable',reason='preissue_inputs_unavailable',forecast_published=False)
        else:
            attempted=False;publication_attempted=False;failure_phase='qualification'
            try:
                frozen,reference=captured
                preparation._physical_state_id=state['state_id']
                qualified=_qualified_intake(frozen,reference,store=shared_state_store,snapshot=snapshot,runtime=runtime,
                    original_replay=original_replay,source_check=verify_source,full_check=check,now=clock_now().isoformat())
                attempted=True;failure_phase='preparation';prepared=preparation.prepare(qualified)
                energy=prepared['energy']
                executed=(prepared.get('thermal') is not None or prepared['weather_status']['available'] or energy['load_forecast'] is not None or
                    energy['component'] is not None or energy['component_status']['pv']['reason']=='selected_pv_evaluation_unavailable' or
                    energy['component_status']['load']['reason']=='retained_load_projection_unavailable')
                result['models_executed']=False if preparation.recovered_preparation else True if executed else None if prepared['weather_status']['attempted'] or prepared.get('thermal_status',{}).get('attempted',False) else False
                result['independent_forecast_preparation']=dict(status='prepared',preparation_id=prepared['preparation_id'],
                    candidate_bundle_id=preparation.bundle['bundle_id'],qualification_id=qualified.evidence()['qualification_id'],
                    numerical_originals_retained=False,forecast_published=False)
                if publish_forecast and (preparation.bundle['products'] or preparation.bundle.get('weather') is not None):
                    publication_attempted=True;failure_phase='publication'
                    committed=preparation.publish(physical_state=state,store=shared_state_store,maximum_store_bytes=maximum_store_bytes)
                    result['state_id']=committed['state_id'];result['forecast_bundle_id']=committed['forecast']['bundle_id']
                    result['production_states_written']=True
                    result['forecast_reissued']=True
                    failure_phase='confirmation'
                    result['shared_state']=dict(status='published',state_id=committed['state_id'],source_only=False,
                        **_advice_confirmation_status(shared_state_store,committed),**_root_confirmation_status(shared_state_store,committed,guard=check))
                    result['independent_forecast_preparation'].update(status='published',numerical_originals_retained=True,forecast_published=True)
                    if preparation.multiday_candidates:
                        defer_multiday(committed)
            except Exception as error:
                # Physical publication is already confirmed. A later numerical
                # refusal cannot relabel it as absent or emit an unsafe bundle.
                result['models_executed']=None if attempted else False
                if publication_attempted:result['forecast_reissued']=None
                result['independent_forecast_preparation']=dict(status='failed_after_source_publication',reason=type(error).__name__,
                    failure=_preparation_failure(error,failure_phase),forecast_published=None if publication_attempted else False)
        if getattr(preparation,'thermal_failure',None) is not None:
            result['independent_forecast_preparation']['thermal_failure']=preparation.thermal_failure
        if getattr(preparation,'extended_pv_failure',None) is not None:
            result['independent_forecast_preparation']['extended_pv_failure']=preparation.extended_pv_failure
    return result
