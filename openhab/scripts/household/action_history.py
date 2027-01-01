"""Action journal entry point; the ledger has no equipment transport."""
from .state_history import ACTION_KEYS, KINDS, THERMAL_REPORT_MAPPING

def append_action_event(event,*,store,guard):return store.append_action_event(event,guard=guard)

def import_operator_feedback(record,*,source_ref,store,guard,known_at=None,predecessor=None):
    """Existing journal timestamps are entry clocks, never physical confirmation.

    Caller supplies the retained original document reference. Importing an old
    human acknowledgment cannot establish a backdated equipment action.
    """
    from .codec import identity
    from .state_fields import clock
    if not isinstance(record,dict) or source_ref!=identity(record):
        raise ValueError('retained individual operator record identity required')
    if known_at is not None:
        source=dict(schema=OPERATOR_SCHEMA,record=record,captured_at=known_at,predecessor=predecessor)
        return store.append_action_event(_operator_event(source),source_original=source,guard=guard)
    # Compatibility for abbreviated historical records only. Never lose a
    # correction link or downgrade a full journal record to a legacy event.
    if (predecessor is not None or record.get('kind')=='undo' or
            set(record)!={'origin','event_id','episode_id','recommendation_id','at','kind'}):
        raise ValueError('original operator capture time required')
    if record.get('origin')!='operator' or record.get('kind') not in OPERATOR_KINDS:raise ValueError('existing operator journal record required')
    clock(record['at'])
    event=dict(schema='earthship-household-action-event/v1',event_kind=OPERATOR_KINDS[record['kind']],episode_id=record['episode_id'],
      entity_id='human_advice',event_at=record['at'],received_at=record['at'],available_at=record['at'],source_ref=source_ref,
      source_sequence=record['event_id'],recommendation_id=record['recommendation_id'],request_id=None,owner_id='operator',scenario_id=None,
      requested_value=None,confirmed_value=None,evidence_class='operator_report',reason_code=record['kind'],
      supersedes_event_id=None,mapping_epoch='operator_journal/v1')
    event['event_id']=identity(event)
    return append_action_event(event,store=store,guard=guard)

OPERATOR_SCHEMA='earthship-operator-feedback-original/v1'
OPERATOR_MAPPING='operator_journal/v2'
OPERATOR_KINDS={'acknowledge':'acknowledged','dismiss':'cancelled','snooze':'acknowledged',
                'report_action_taken':'operator_reported','undo':'cancelled'}


def _operator_event(source):
    """Reproduce a journal event from its own receipt, never physical feedback."""
    import re
    from datetime import timedelta
    from .codec import identity
    from .state_fields import DIGEST, clock

    if (not isinstance(source,dict) or set(source)!={'schema','record','captured_at','predecessor'}
            or source['schema']!=OPERATOR_SCHEMA):
        raise ValueError('closed operator original required')
    row=source['record']
    if (not isinstance(row,dict) or set(row)!={'origin','event_id','report_id','recommendation_id',
            'episode_id','kind','at','snooze_until','corrects'} or row['origin']!='operator'
            or not isinstance(row['kind'],str) or row['kind'] not in OPERATOR_KINDS
            or not isinstance(row['event_id'],str)
            or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_. -]{0,79}',row['event_id'])
            or any(not isinstance(row[k],str) or not DIGEST.fullmatch(row[k])
                   for k in ('episode_id','recommendation_id','report_id'))):
        raise ValueError('original operator journal record required')
    at,known=clock(row['at']),clock(source['captured_at'])
    if at>known:
        raise ValueError('operator entry unavailable at capture')
    if row['kind']=='snooze':
        if not timedelta(0)<clock(row['snooze_until'])-at<=timedelta(days=1):
            raise ValueError('bounded snooze required')
    elif row['snooze_until'] is not None:
        raise ValueError('unexpected snooze deadline')

    parent=source['predecessor']
    parent_id=None
    if row['kind']=='undo':
        if (not isinstance(parent,dict) or set(parent)!={'record','captured_at'}
                or not isinstance(parent['record'],dict) or parent['record'].get('kind')=='undo'):
            raise ValueError('one original operator response required')
        prior=_operator_event(dict(parent,schema=OPERATOR_SCHEMA,predecessor=None))
        if (row['corrects']!=prior['source_sequence'] or row['event_id']==row['corrects']
                or any(row[k]!=parent['record'][k] for k in ('episode_id','recommendation_id','report_id'))
                or at<clock(prior['event_at']) or known<clock(prior['available_at'])):
            raise ValueError('operator undo target or clocks differ')
        parent_id=prior['event_id']
    elif parent is not None or row['corrects'] is not None:
        raise ValueError('only undo can supersede operator feedback')

    event=dict(schema='earthship-household-action-event/v1',event_kind=OPERATOR_KINDS[row['kind']],
        episode_id=row['episode_id'],entity_id='human_advice',event_at=row['at'],received_at=row['at'],
        available_at=source['captured_at'],source_ref=identity(source),source_sequence=row['event_id'],
        recommendation_id=row['recommendation_id'],request_id=None,owner_id='operator',scenario_id=None,
        requested_value=None,confirmed_value=None,evidence_class='operator_report',reason_code=row['kind'],
        supersedes_event_id=parent_id,mapping_epoch=OPERATOR_MAPPING)
    event['event_id']=identity(event)
    return event


def import_operator_journal(journal, *, source_ref, first_captures, writer, guard):
    """Replay the private server journal with retained first receipt clocks.

    Supply the original first capture of each row, including on retry. Validate
    the complete document before append. Ledger writes are individually durable,
    so interruption is recoverable by replaying the same inputs.
    """
    prepared=_prepare_operator_journal(journal,source_ref,first_captures,guard)
    ids=[]
    for start in range(0,len(prepared),32):
        ids.extend(writer.append_action_originals(prepared[start:start+32],guard=guard))
    return tuple(ids)


def _prepare_operator_journal(journal,source_ref,first_captures,guard):
    from .codec import identity

    if (not isinstance(journal,dict) or set(journal)!={'schema','events'}
            or journal['schema']!='earthship-household-advice-feedback/v1'
            or not isinstance(journal['events'],list) or len(journal['events'])>128
            or not isinstance(first_captures,dict) or len(first_captures)!=len(journal['events'])
            ):
        raise ValueError('bounded operator journal and capture receipts required')
    prepared=[]
    seen={}
    for row in journal['events']:
        guard()
        if not isinstance(row,dict) or not isinstance(row.get('event_id'),str):
            raise ValueError('operator entry identity required')
        key=row['event_id']
        if key in seen or key not in first_captures:
            raise ValueError('one first capture per operator entry required')
        target=row.get('corrects')
        if target is not None and (not isinstance(target,str) or target not in seen):
            raise ValueError('earlier operator entry required')
        receipt=dict(record=row,captured_at=first_captures[key])
        source=dict(receipt,schema=OPERATOR_SCHEMA,predecessor=seen.get(target))
        prepared.append((_operator_event(source),source))
        seen[key]=receipt
    if source_ref!=identity(journal):
        raise ValueError('original journal identity required')
    return prepared


def import_thermal_journal_action(record, *, source_ref, known_at, store, guard, predecessor=None):
    """Index a retained human report at its confirmed capture knowledge time."""
    from .codec import identity
    from .state_fields import clock

    parent = record.get('supersedes') if isinstance(record, dict) else None
    parent_id = None
    if parent is not None:
        if (not isinstance(predecessor, dict) or predecessor.get('source_sequence') != parent
                or predecessor.get('event_id') != identity(
                    {key: value for key, value in predecessor.items() if key != 'event_id'})):
            raise ValueError('correction requires the original journal action')
        parent_id = predecessor['event_id']
    elif predecessor is not None:
        raise ValueError('original journal action cannot acquire a new parent')

    capsule = dict(schema='earthship-thermal-action-original/v1', record=record,
                   record_sha256=source_ref, captured_at=clock(known_at).isoformat())
    event = _thermal_journal_event(capsule, parent_id)
    return store.append_action_event(event, source_original=capsule, guard=guard)


def _thermal_journal_event(capsule, parent_id):
    from dataclasses import fields
    from thermal_model.schema import ACTION_KINDS_V2, ActionEvent
    from .codec import identity
    from .state_fields import DIGEST, clock

    if (not isinstance(capsule, dict) or set(capsule) != {'schema', 'record', 'record_sha256', 'captured_at'}
            or capsule['schema'] != 'earthship-thermal-action-original/v1'):
        raise ValueError('closed thermal action original required')
    record = capsule['record']
    receipt_fields = {'receipt_payload_digest', 'receipt_received_at', 'receipt_created_at'}
    if not isinstance(record, dict) or set(record) != {field.name for field in fields(ActionEvent)} | receipt_fields:
        raise ValueError('exact thermal action and receipt fields required')
    if capsule['record_sha256'] != identity(record):
        raise ValueError('thermal action source identity differs')
    if record['source'] not in ('manual_dm', 'nostr_confirmed') or record['action'] not in ACTION_KINDS_V2:
        raise ValueError('original human thermal action report required')
    if not isinstance(record['receipt_payload_digest'], str) or not DIGEST.fullmatch(record['receipt_payload_digest']):
        raise ValueError('original thermal message receipt required')

    effective, received, receipt_time, created, known = map(clock, (
        record['effective_at'], record['received_at'], record['receipt_received_at'],
        record['receipt_created_at'], capsule['captured_at'],
    ))
    if received != receipt_time or not effective <= received <= created <= known:
        raise ValueError('original thermal journal clocks or capture time differ')

    if (record['supersedes'] is None) != (parent_id is None):
        raise ValueError('original journal action correction required')

    event = dict(schema='earthship-household-action-event/v1', event_kind='operator_reported',
                 entity_id='thermal_journal/' + record['action'], episode_id=None,
                 event_at=effective.isoformat(), received_at=received.isoformat(), available_at=known.isoformat(),
                 source_ref=identity(capsule), source_sequence=record['event_id'], recommendation_id=None,
                 request_id=None, owner_id='thermal_journal', scenario_id=None, requested_value=None,
                 confirmed_value=None, evidence_class='operator_report', reason_code=record['source'],
                 supersedes_event_id=parent_id, mapping_epoch=THERMAL_REPORT_MAPPING)
    event['event_id'] = identity(event)
    return event


def shade_position_key(shade_id):
    """Keep canonical identifiers and reserve a digest namespace for other native names."""
    import re
    from .advice.contracts import name
    from .codec import identity

    segment = name(shade_id)
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,63}', segment) or re.fullmatch(r'id_[0-9a-f]{61}', segment):
        segment = 'id_' + identity(shade_id)[:61]
    return f'shades/{segment}/position_open_pct/motor_feedback'


def reference_shade_observation(event,*,store,guard):
    """Index existing ShadeHistory evidence; that owner retains the native original."""
    from .advice.shade_state import validate_event
    from .codec import identity
    e=validate_event(event)
    # This history key supplies an exposure held until expiry. A moving
    # observation remains in the native journal, never a settled endpoint.
    qualified=(e['quality']=='qualified' and e['feedback_basis']=='independent_position'
               and e['movement']=='stopped')
    fact=dict(schema='earthship-household-history-fact/v1',key=shade_position_key(e['shade_id']),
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
