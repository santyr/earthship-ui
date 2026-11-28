"""Action journal entry point; the ledger has no equipment transport."""
from .state_history import ACTION_KEYS, KINDS

def append_action_event(event,*,store,guard):return store.append_action_event(event,guard=guard)

def import_operator_feedback(record,*,source_ref,store,guard):
    """Existing journal timestamps are entry clocks, never physical confirmation.

    Caller supplies the retained original document reference. Importing an old
    human acknowledgment cannot establish a backdated equipment action.
    """
    from .codec import identity
    from .state_fields import clock
    allowed={'acknowledge':'acknowledged','dismiss':'cancelled','snooze':'acknowledged','report_action_taken':'operator_reported','undo':'cancelled'}
    if record.get('origin')!='operator' or record.get('kind') not in allowed:raise ValueError('existing operator journal record required')
    clock(record['at'])
    if source_ref!=identity(record):raise ValueError('retained individual operator record identity required')
    event=dict(schema='earthship-household-action-event/v1',event_kind=allowed[record['kind']],episode_id=record['episode_id'],
      entity_id='human_advice',event_at=record['at'],received_at=record['at'],available_at=record['at'],source_ref=source_ref,
      source_sequence=record['event_id'],recommendation_id=record['recommendation_id'],request_id=None,owner_id='operator',scenario_id=None,
      requested_value=None,confirmed_value=None,evidence_class='operator_report',reason_code=record['kind'],
      supersedes_event_id=None,mapping_epoch='operator_journal/v1')
    event['event_id']=identity(event)
    return append_action_event(event,store=store,guard=guard)

def reference_shade_observation(event,*,store,guard):
    """Index existing ShadeHistory evidence; that owner retains the native original."""
    from .advice.shade_state import validate_event
    from .codec import identity
    e=validate_event(event)
    qualified=e['quality']=='qualified' and e['feedback_basis']=='independent_position'
    fact=dict(schema='earthship-household-history-fact/v1',key='shades/'+e['shade_id']+'/position_open_pct/motor_feedback',
      kind='measurement',value=e['position_open_pct'] if qualified else None,reason=None if qualified else 'physical_position_unqualified',
      unit='percent',event_at=e['observed_at'],available_at=e['available_at'],valid_until=e['valid_until'],epoch=e['epoch'],source_ref=e['event_sha256'])
    fact['fact_id']=identity(fact)
    return store.append_fact(fact,guard=guard)

def record_snapshot_facts(snapshot,*,store,available_at,guard,original_snapshot=None):
    """Index already acquired facts, with the actual interpretation/ingestion clock.

    No device reads or model execution. A reread of one receipt reuses its first
    retained fact, whereas a distinct unchanged native observation is retained.
    Unsupported physical clocks are not replaced with the publication clock.
    """
    from .state_fields import restore_shared_snapshot,clock
    from .codec import identity
    native_keys=set()
    if original_snapshot is not None:
        from .receiver_temperature_context import bind_receiver_temperature_context
        guard()
        snapshot=bind_receiver_temperature_context(snapshot,original_snapshot=original_snapshot).to_dict()
        native_keys=set(snapshot['operating_context'].get('receiver_temperature_context',{}).get('fields',{}))
    s=restore_shared_snapshot(snapshot).to_dict();entered=clock(available_at)
    if entered<clock(s['known_at']):raise ValueError('history interpretation cannot precede snapshot knowledge')
    facts=[];omitted={}
    for key,f in s['fields'].items():
        guard()
        # Native unavailable receipts are barriers, not absent samples. Only
        # snapshot-derived expiry/future filtering is omitted: rereading an old
        # receipt must not manufacture a new disconnection event or alter it.
        if (f['observed_at'] is None or f['source_ref'] is None or f['available_at'] is None
                or f['reason'] in ('expired_source','future_source')):
            omitted[key]=f['reason'] or 'physical_observation_unavailable';continue
        available=max(entered,clock(f['available_at'])).isoformat()
        epoch=identity({'source_epoch':f['source_epoch'],'hardware_epoch':f['hardware_epoch'],
          'mapping_epoch':f['mapping_epoch'],'transform_version':f['transform_version']})
        fact=dict(schema='earthship-household-history-fact/v1',key=key,kind=f['kind'],value=f['value'],reason=f['reason'],
          unit=f['unit'],event_at=f['observed_at'],available_at=available,valid_until=f['valid_until'],epoch=epoch,
          source_ref=f['source_ref'],supersedes_id=None)
        if key in native_keys:
            from .state_history import NATIVE_FACT_SCHEMA,native_observation_id
            fact['schema']=NATIVE_FACT_SCHEMA
            fact['native_observation_id']=native_observation_id(fact)
        fact['fact_id']=identity(fact);facts.append(fact)
    ids=store.append_facts(facts,guard=guard)
    references=store.references()
    checkpoint={'history_checkpoint':True} if getattr(store,'emits_checkpoints',False) else {}
    return {'references':references,'fact_ids':ids,'omitted':omitted,**checkpoint,
      'classification':'source_events_with_actual_interpretation_availability','automatic_actuation':False}
