"""Observation consumption within the existing caller's writer opportunity.

The caller holds its worker exclusion and selected-source/resource guards. This
helper creates no lease, acquisition, readiness signal, inference or authority.
"""
from .state_fields import clock
from .weather_originals import retained_input_reads


@retained_input_reads()
def consume(*, store, retention, runtime_manifest, producer_revision,
            history_store, baseline_advice, clock_now, guard,
            maximum_store_bytes=16*1024**2,predecessor_context=None,outcome_sources=None):
    """Publish retained facts and refresh advice without changing the forecast.

    runtime_manifest is the caller-qualified original decoder selection, not a
    manifest discovered from the capsule. guard must retain the existing owner,
    selected source/configuration and resource opportunity throughout this call.
    A returned publication outcome is distinct from readback confirmation.
    """
    from .observation_update_storage import read_observation_update
    from .observation_update import replay_observation_update, assemble_observation_state
    from .observation_originals import read_snapshot_original
    from .state_publication import read_current, publish_household_state
    from .source_handoff_worker import _advice_policy
    from .state_storage import MAX_ARCHIVE_BYTES
    if type(baseline_advice) is not bool:
        raise ValueError('explicit observation baseline advice selection required')
    if not callable(guard) or not callable(clock_now):
        raise ValueError('existing owner source/resource guard and clock required')
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded observation retention budget required')
    guard()
    update=read_observation_update(store,retention,guard=guard)
    value=update.to_dict()
    if value['producer_revision']!=producer_revision:
        raise ValueError('selected observation producer differs')
    replay_observation_update(update,runtime_manifest=runtime_manifest,
        expected_previous_state_id=value['expected_previous_state_id'])
    previous=read_current(store)
    guard()
    if previous is not None and previous['snapshot']['snapshot_id']==value['snapshot']['snapshot_id']:
        # A pointer may have committed before confirmation/result delivery. A
        # forecast continuation may also have advanced this same physical frame.
        marker,original=read_snapshot_original(store,previous['snapshot']['snapshot_id'],guard=guard)
        if (original.content!=update.content or marker['retention']!=retention
                or previous['snapshot']!=value['snapshot']
                or previous['component_status'].get('observation_original')!=dict(available=True,reason=None)):
            raise ValueError('committed observation original differs')
        return _result(store,previous,guard=guard,clock_now=clock_now,
            maximum_store_bytes=maximum_store_bytes,status='observation_already_published',written=False,
            history_available=bool(previous['history']),history_recorded=False,history_ingestion='already_published')
    captured_previous=None;publication_context=None
    if value['expected_previous_state_id']!=(None if previous is None else previous['state_id']):
        if predecessor_context is None:raise ValueError('observation consumption preceding state differs')
        from .observation_predecessor import read,applicable
        context=read(store,predecessor_context,guard=guard)
        if context.to_dict()['retention']!=retention:raise ValueError('observation consumption predecessor original differs')
        captured_previous=applicable(context,update,previous);publication_context=predecessor_context
        from pathlib import Path
        from .observation_originals import BUCKET
        marker_path=Path(store)/BUCKET/(value['snapshot']['snapshot_id']+'.json')
        if marker_path.exists() or marker_path.is_symlink():
            marker,_=read_snapshot_original(store,value['snapshot']['snapshot_id'],guard=guard)
            if marker.get('predecessor_context')!=predecessor_context or marker['retention']!=retention:
                raise ValueError('immutable observation publication context differs')
    from .observation_update import validate_observation_advance
    validate_observation_advance(update,previous_state=previous if captured_previous is None else captured_previous,now=clock_now().isoformat())
    history={} if previous is None else previous['history']
    history_available=bool(history);history_recorded=False;history_ingestion='not_requested';history_checkpoint=False
    if history_store is not None:
        from .state_history_catalog import history_writer
        from .action_history import record_snapshot_facts
        try:
            recorded=record_snapshot_facts(value['snapshot'],store=history_writer(history_store),
                available_at=clock_now().isoformat(),guard=guard,
                original_snapshot=value['power_receipt']['snapshot'])
            history=recorded['references'];history_recorded=bool(recorded['fact_ids']);history_checkpoint=recorded.get('history_checkpoint',False)
            history_available=bool(history)
            history_ingestion='recorded'
        except (OSError,ValueError):
            # Individual retained history facts remain truthful if publication
            # later fails. They cannot assert that the root was published.
            guard();history_ingestion='failed'
    now=clock_now().isoformat()
    if clock(now)<clock(value['prepared_at']):
        raise ValueError('observation consumption precedes preparation')
    forecast=None if previous is None else previous['forecast']
    policy,context,policy_guard=_advice_policy(store,now=now)
    original_snapshot=None
    if context is not None and forecast is not None and value['snapshot']['snapshot_id']!=forecast['input_snapshot_id']:
        from .forecast_originals import STATUS,read_original
        from .weather_originals import read_forecast_inputs
        if STATUS in forecast['component_status']:
            original=read_original(store,forecast)
            original_snapshot=read_forecast_inputs(store,original['input_retention']).to_dict()['input_snapshot']
    from .advisories import coordinate_advice
    from .decision_originals import prepare as prepare_comparisons
    comparisons=prepare_comparisons(snapshot=value['snapshot'],forecast=forecast,policy=policy,
        context=context,now=now,original=original_snapshot,previous=previous,guard=guard)
    advice=None if forecast is None else coordinate_advice(snapshot=value['snapshot'],forecast_bundle=forecast,
        candidate_scenarios=comparisons,capability_registry={},policy=policy,
        previous_report=None if previous is None else previous['advisories'],now=now,
        baseline_thermal_enabled=baseline_advice,forecast_snapshot=original_snapshot)
    def check():guard();policy_guard()
    def publish(attached_outcomes):
        state=assemble_observation_state(update,previous_state=previous,advisories=advice,history=history,
            now=now,captured_previous_state=captured_previous,history_checkpoint=history_checkpoint,
            outcome_update=attached_outcomes)
        check()
        return publish_household_state(state,store=store,expected_current_id=None if previous is None else previous['state_id'],
            guard=check,maximum_store_bytes=maximum_store_bytes,observation_retention=retention,
            advice_context=context if advice is not None else None,advice_baseline_enabled=baseline_advice,
            advice_scenarios=comparisons,
            advice_forecast_snapshot=original_snapshot,confirm_publication=True,clock_now=clock_now,
            observation_predecessor=publication_context,outcome_update=attached_outcomes)

    outcome_update=None;outcome_status=None
    if outcome_sources is not None:
        if history_checkpoint:
            from .state_outcome_selection import select
            energy_owner,thermal_config=outcome_sources
            try:
                # Use the root's already selected publication cutoff so advice
                # and the observation do not inherit a later score clock.
                outcome_update=select(store,previous,energy_owner=energy_owner,thermal_config=thermal_config,
                    clock_now=lambda:clock(now),guard=check)
                outcome_status='attached' if outcome_update is not None else 'unchanged'
            except (OSError,ValueError,TimeoutError):
                check();outcome_status='deferred'
        else:
            outcome_status='event_checkpoint_unavailable'
    from .state_outcome_store import OutcomeAttachmentUnavailable
    try:
        state=publish(outcome_update)
    except OutcomeAttachmentUnavailable:
        if outcome_update is None:raise
        check();outcome_status='deferred';state=publish(None)
    result=_result(store,state,guard=guard,clock_now=clock_now,maximum_store_bytes=maximum_store_bytes,
        status='observation_published',written=True,history_available=history_available,
        history_recorded=history_recorded,history_ingestion=history_ingestion)
    if outcome_status is not None:
        result['outcome_checkpoint']=dict(status=outcome_status,count=state['history'].get('outcome_count',0))
    return result


def _result(store,state,*,guard,clock_now,maximum_store_bytes,status,written,history_available,history_recorded,history_ingestion):
    from .state_confirmation_writer import confirm_committed_state
    from .source_handoff_worker import _advice_confirmation_status,_root_confirmation_status
    try:
        confirm_committed_state(store,state,clock_now=clock_now,guard=guard,maximum_store_bytes=maximum_store_bytes)
    except (OSError,ValueError,TimeoutError):
        pass  # The durable root remains published; report confirmation separately.
    return dict(status=status,state_id=state['state_id'],snapshot_id=state['snapshot']['snapshot_id'],
        forecast_bundle_id=None if state['forecast'] is None else state['forecast']['bundle_id'],
        production_states_written=written,models_executed=False,forecast_reissued=False,
        history_available=history_available,history_recorded=history_recorded,history_ingestion=history_ingestion,automatic_actuation=False,
        shared_state=dict(status='published',state_id=state['state_id'],
            **_advice_confirmation_status(store,state),**_root_confirmation_status(store,state,guard=guard)))
