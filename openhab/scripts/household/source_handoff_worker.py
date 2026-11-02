"""Source-only mode of the existing component writer; no model execution."""
from datetime import timedelta
import time
from .state_fields import clock
from .source_handoff import read, unchanged, lease, ExecutionRuntimeMismatch, verified_runtime, verify_runtime_files, source_snapshot


def consume(*,store,selected,shared_state_store,producer_revision,maximum_store_bytes,
            history_store,project_openhab,clock_now,guard,replay_deadline=None):
    item=read(store)
    if item is None:return None
    with lease(item):
        result=_consume_locked(item=item,selected=selected,shared_state_store=shared_state_store,
            producer_revision=producer_revision,maximum_store_bytes=maximum_store_bytes,
            history_store=history_store,clock_now=clock_now,guard=guard,replay_deadline=replay_deadline)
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
                    history_store,clock_now,guard,replay_deadline=None):
    from .state_publication import read_current,assemble_household_state,publish_household_state
    document=item['document'];now=clock_now().isoformat()
    if document['producer']!=selected:return None  # A prior family cannot replace current inputs.
    if clock(now)>=clock(document['sources']['captured_at'])+timedelta(seconds=85):return None
    previous=read_current(shared_state_store)
    physical_at=clock(document['sources']['power_receipt']['snapshot']['as_of'])
    if previous is not None and clock(previous['snapshot']['as_of'])>=physical_at:return None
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
    return result
