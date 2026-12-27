"""Original policy bytes and human advice survive configuration changes."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from household.codec import canonical,identity
from household.state_policy import read_effective_advice_policy_context,replay_effective_advice_policy
from household.state_advice_originals import prepare_advice_original,read_advice_original
from household.state_publication import assemble_household_state,publish_household_state
from household.advisories import coordinate_advice
from test_household_state_baseline_scenarios import arguments,NOW


PRE_BINDING_CONTRACT = '87657f26d19c37a665e79e7b8490d75047a83eaab4896c9dea5892e8d530cae9'


def made(tmp_path):
    path=tmp_path/'preferences.json'
    raw=b'{ "schema": "earthship-provisional-advice-preferences/v1", "enabled": true, "comfort_min_f": 70, "comfort_max_f": 76, "timezone": "America/Denver" }\n'
    path.write_bytes(raw);path.chmod(0o600)
    policy,context,guard=read_effective_advice_policy_context(tmp_path/'missing.json',thermal_preferences_path=path,now=NOW)
    args=arguments();args['policy']=policy
    advice=coordinate_advice(**args,candidate_scenarios=[],capability_registry={},previous_report=None)
    state=assemble_household_state(snapshot=args['snapshot'],forecast=args['forecast_bundle'],advisories=advice,history={},applicability={},previous_state=None,now=NOW)
    return state,context,guard,path


def test_exact_context_replays_without_rereading_changed_preferences(tmp_path):
    state,context,guard,path=made(tmp_path);expected=deepcopy(context['policy'])
    original=prepare_advice_original(state,policy_context=context,previous_state=None)
    path.write_bytes(b'{}')
    assert replay_effective_advice_policy(context)==expected
    with pytest.raises(ValueError):guard()
    from household.state_advice_originals import replay_advice_original
    assert replay_advice_original(original,state=state)==state['advisories']


def test_changed_effective_policy_cannot_override_retained_bytes(tmp_path):
    state,context,guard,path=made(tmp_path);context['policy']['existing_thermal_preferences']['comfort_f']['low']=50
    context['context_id']=identity({k:v for k,v in context.items() if k!='context_id'})
    with pytest.raises(ValueError,match='original bytes'):replay_effective_advice_policy(context)


def test_publication_retains_context_before_pointer_and_counts_same_quota(tmp_path):
    state,context,guard,path=made(tmp_path);store=tmp_path/'store';seen=[]
    def check():
        guard()
        if (store/'current.json').exists():seen.append('published')
    publish_household_state(state,store=store,expected_current_id=None,guard=check,advice_context=context)
    capsule,report=read_advice_original(store,state['state_id'])
    assert report==state['advisories'] and capsule['inputs']['policy_context']==context
    from household.weather_originals import archive_inventory
    inventory=archive_inventory(store)
    assert {p.parent.name for p,size in inventory}=={'objects','advice-originals'}
    assert len(inventory)==3
    from household.state_advice_originals import read_confirmed_advice
    marker,issued=read_confirmed_advice(store,state['state_id'])
    assert marker['issued'] is True and issued==state['advisories']
    assert capsule['issued'] is False


def test_quota_failure_retains_no_pointer_or_partial_original(tmp_path):
    state,context,guard,path=made(tmp_path);store=tmp_path/'store'
    with pytest.raises(ValueError,match='budget'):
        publish_household_state(state,store=store,expected_current_id=None,guard=guard,advice_context=context,maximum_store_bytes=len(canonical(state))+1)
    assert not (store/'current.json').exists()
    assert not list((store/'objects').glob('*.json'))
    assert not (store/'advice-originals').exists()


def test_new_baseline_without_original_context_cannot_be_published(tmp_path):
    state,context,guard,path=made(tmp_path)
    with pytest.raises(ValueError,match='original advice'):
        publish_household_state(state,store=tmp_path/'store',expected_current_id=None,guard=guard)


def test_failure_after_original_retention_keeps_old_pointer_unadvanced(tmp_path,monkeypatch):
    state,context,guard,path=made(tmp_path);store=tmp_path/'store'
    from household import state_publication as publication
    original=publication._write
    def fail(path,raw):
        if path.name.startswith('.state-'):raise OSError('injected pointer preparation failure')
        return original(path,raw)
    monkeypatch.setattr(publication,'_write',fail)
    with pytest.raises(OSError):publish_household_state(state,store=store,expected_current_id=None,guard=guard,advice_context=context)
    assert not (store/'current.json').exists()
    assert (store/'advice-originals'/(state['state_id']+'.json')).exists()
    assert read_advice_original(store,state['state_id'])[1]==state['advisories']
    from household.state_advice_originals import read_confirmed_advice
    with pytest.raises(FileNotFoundError):read_confirmed_advice(store,state['state_id'])


def test_crash_after_retaining_advice_preserves_parent_for_next_writer(tmp_path):
    import os

    from household import weather_originals as archive
    from household.state_advice_originals import read_confirmed_advice
    from household.state_archive_catalog import capture, catalog_rows
    from household.state_publication import read_current

    candidate, context, guard, _ = made(tmp_path)
    store = tmp_path / 'store'
    first = assemble_household_state(snapshot=candidate['snapshot'], forecast=candidate['forecast'],
        advisories=None, history={}, applicability={}, previous_state=None, now=NOW)
    publish_household_state(first, store=store, expected_current_id=None, guard=guard)
    candidate = assemble_household_state(snapshot=candidate['snapshot'], forecast=candidate['forecast'],
        advisories=candidate['advisories'], history={}, applicability={}, previous_state=first, now=NOW)

    child = os.fork()
    if child == 0:
        retain = archive.retain_under_lock

        def retain_then_exit(path, raw):
            retain(path, raw)
            if path.parent.name == 'advice-originals':
                os._exit(73)

        archive.retain_under_lock = retain_then_exit
        try:
            publish_household_state(candidate, store=store, expected_current_id=first['state_id'],
                                    guard=guard, advice_context=context)
        finally:
            os._exit(74)

    assert os.waitstatus_to_exitcode(os.waitpid(child, 0)[1]) == 73
    assert read_current(store) == first
    advice_path = store / 'advice-originals' / (candidate['state_id'] + '.json')
    original_advice_bytes = advice_path.read_bytes()
    with pytest.raises(ValueError, match='missing internal archive dependency'):
        capture(store)
    successor = assemble_household_state(snapshot=first['snapshot'], forecast=first['forecast'],
        advisories=None, history={'event_count': 1}, applicability={}, previous_state=first, now=NOW)
    assert publish_household_state(successor, store=store, expected_current_id=first['state_id'],
                                   guard=guard) == successor

    state_path = store / 'objects' / (candidate['state_id'] + '.json')
    assert state_path.read_bytes() == canonical(candidate)
    assert advice_path.read_bytes() == original_advice_bytes
    original, report = read_advice_original(store, candidate['state_id'])
    assert original['issued'] is False and report == candidate['advisories']
    with pytest.raises(FileNotFoundError):
        read_confirmed_advice(store, candidate['state_id'])
    assert read_current(store) == successor
    rows = {row['path']: row for row in catalog_rows(capture(store))}
    relative = advice_path.relative_to(store).as_posix()
    assert rows[relative]['required_paths'] == [state_path.relative_to(store).as_posix()]


def test_retry_after_failure_before_advice_retention(tmp_path, monkeypatch):
    from household import weather_originals as archive
    from household.state_advice_originals import read_confirmed_advice

    candidate, context, guard, _ = made(tmp_path)
    store = tmp_path / 'store'
    with monkeypatch.context() as patch:
        def failed_retention(*args):
            raise OSError('injected advice write failure')

        patch.setattr(archive, 'retain_under_lock', failed_retention)
        with pytest.raises(OSError, match='injected advice write failure'):
            publish_household_state(candidate, store=store, expected_current_id=None,
                                    guard=guard, advice_context=context)
    assert not (store / 'current.json').exists()
    assert not list((store / 'objects').glob('*.json'))

    assert publish_household_state(candidate, store=store, expected_current_id=None,
                                   guard=guard, advice_context=context) == candidate
    marker, _ = read_confirmed_advice(store, candidate['state_id'])
    assert marker['issued'] is True
    assert {path.name for path in (store / 'objects').iterdir()} == {candidate['state_id'] + '.json'}


def test_recovery_keeps_pending_state_when_retained_advice_binding_differs(tmp_path, monkeypatch):
    from household import state_publication as publication

    candidate, context, guard, _ = made(tmp_path)
    store = tmp_path / 'store'

    def stop_after_advice_retained(*args):
        raise OSError('injected interruption before installing the staged state')

    with monkeypatch.context() as patch:
        patch.setattr(publication, '_install_advice_parent', stop_after_advice_retained)
        with pytest.raises(OSError, match='injected interruption'):
            publish_household_state(candidate, store=store, expected_current_id=None,
                                    guard=guard, advice_context=context)
    advice_path = store / 'advice-originals' / (candidate['state_id'] + '.json')
    original = advice_path.read_bytes()
    changed = json.loads(original)
    changed['state_bytes_sha256'] = '0' * 64
    changed['evidence_id'] = identity({key: value for key, value in changed.items() if key != 'evidence_id'})
    advice_path.write_bytes(canonical(changed))
    stage = store / 'objects' / publication._ADVICE_PARENT_STAGE
    with pytest.raises(ValueError, match='staged state parent'):
        publish_household_state(candidate, store=store, expected_current_id=None,
                                guard=guard, advice_context=context)
    assert stage.read_bytes() == canonical(candidate)
    assert advice_path.read_bytes() == canonical(changed)
    assert not (store / 'current.json').exists()

    advice_path.write_bytes(original)
    assert publish_household_state(candidate, store=store, expected_current_id=None,
                                   guard=guard, advice_context=context) == candidate
    assert not stage.exists()


def test_expiry_during_final_advice_replay_preserves_previous_publication(tmp_path,monkeypatch):
    from household import state_advice_originals as advice_originals
    from household.state_publication import read_current

    candidate,context,policy_guard,_=made(tmp_path)
    store=tmp_path/'store'
    first=assemble_household_state(snapshot=candidate['snapshot'],forecast=candidate['forecast'],advisories=None,
        history={},applicability={},previous_state=None,now=NOW)
    publish_household_state(first,store=store,expected_current_id=None,guard=policy_guard)
    candidate=assemble_household_state(snapshot=candidate['snapshot'],forecast=candidate['forecast'],
        advisories=candidate['advisories'],history={},applicability={},previous_state=first,now=NOW)
    before=(store/'current.json').read_bytes()
    expired=False
    replay=advice_originals.replay_advice_original
    def replay_then_expire(value,*,state):
        nonlocal expired
        result=replay(value,state=state)
        if any(store.glob('.state-*')):
            expired=True
        return result
    def check():
        policy_guard()
        if expired:
            raise TimeoutError('publication budget expired during final advice replay')
    with monkeypatch.context() as patch:
        patch.setattr(advice_originals,'replay_advice_original',replay_then_expire)
        with pytest.raises(TimeoutError,match='publication budget expired'):
            publish_household_state(candidate,store=store,expected_current_id=first['state_id'],
                                    guard=check,advice_context=context)
    assert expired
    assert (store/'current.json').read_bytes()==before and read_current(store)==first
    assert not list(store.glob('.state-*'))
    assert advice_originals.read_advice_original(store,candidate['state_id'])[1]==candidate['advisories']
    with pytest.raises(FileNotFoundError):
        advice_originals.read_confirmed_advice(store,candidate['state_id'])
    assert publish_household_state(candidate,store=store,expected_current_id=first['state_id'],
                                   guard=policy_guard,advice_context=context)==candidate


def test_confirmation_failure_does_not_relabel_actual_publication(tmp_path,monkeypatch):
    state,context,guard,path=made(tmp_path);store=tmp_path/'store'
    from household import weather_originals as archive
    real=archive.retain_under_lock
    def fail(path,raw):
        if json.loads(raw).get('schema')=='earthship-confirmed-shared-advice/v1':raise OSError('injected marker write failure')
        return real(path,raw)
    monkeypatch.setattr(archive,'retain_under_lock',fail)
    result=publish_household_state(state,store=store,expected_current_id=None,guard=guard,advice_context=context)
    assert result==state and json.loads((store/'current.json').read_bytes())==state
    assert (store/'advice-originals'/(state['state_id']+'.json')).exists()
    from household.state_advice_originals import read_confirmed_advice
    with pytest.raises(FileNotFoundError):read_confirmed_advice(store,state['state_id'])


def test_interrupted_confirmation_link_uses_existing_recovery_without_rewriting(tmp_path):
    import os
    from household.state_advice_originals import read_confirmed_advice
    state,context,guard,path=made(tmp_path);store=tmp_path/'store'
    publish_household_state(state,store=store,expected_current_id=None,guard=guard,advice_context=context)
    marker,_=read_confirmed_advice(store,state['state_id'])
    committed=store/'advice-originals'/(marker['confirmation_id']+'.json');before=committed.read_bytes()
    pending=committed.parent/('.pending-'+'a'*32);os.link(committed,pending)
    now='2026-10-31T12:01:01Z'
    advice=coordinate_advice(snapshot=state['snapshot'],forecast_bundle=state['forecast'],policy=context['policy'],now=now,candidate_scenarios=[],capability_registry={},previous_report=state['advisories'])
    next_state=assemble_household_state(snapshot=state['snapshot'],forecast=state['forecast'],advisories=advice,history={},applicability={},previous_state=state,now=now)
    publish_household_state(next_state,store=store,expected_current_id=state['state_id'],guard=guard,advice_context=context)
    assert not pending.exists() and committed.read_bytes()==before
    assert read_confirmed_advice(store,next_state['state_id'])[1]==next_state['advisories']


def test_runtime_or_original_policy_cannot_be_reidentified_into_different_history(tmp_path):
    from household.state_advice_originals import replay_advice_original
    state,context,guard,path=made(tmp_path)
    value=prepare_advice_original(state,policy_context=context,previous_state=None)
    value['runtime_manifest']['advisories.py']='a'*64
    value['evidence_id']=identity({k:v for k,v in value.items() if k!='evidence_id'})
    with pytest.raises(ValueError,match='runtime'):replay_advice_original(value,state=state)


def test_invalid_utf8_original_and_unavailable_source_remain_distinct(tmp_path):
    path=tmp_path/'preferences.json';path.write_bytes(b'\xff');path.chmod(0o600)
    policy,context,guard=read_effective_advice_policy_context(tmp_path/'missing.json',thermal_preferences_path=path,now=NOW)
    assert policy['thermal_preference_status']=='invalid' and context['thermal_original'] is not None
    assert replay_effective_advice_policy(context)==policy
    path.chmod(0o644)
    policy,context,guard=read_effective_advice_policy_context(tmp_path/'missing.json',thermal_preferences_path=path,now=NOW)
    assert policy['thermal_preference_status']=='unavailable' and context['thermal_original'] is None
    path.chmod(0o600);path.write_bytes(b'{}')
    assert replay_effective_advice_policy(context)==policy


def test_policy_change_after_capsule_write_prevents_pointer_advance(tmp_path,monkeypatch):
    state,context,guard,path=made(tmp_path);store=tmp_path/'store'
    from household import weather_originals as archive
    real=archive.retain_under_lock
    def changed(destination,raw):
        result=real(destination,raw)
        if json.loads(raw).get('schema')=='earthship-household-advice-original/v2':path.write_bytes(b'{}')
        return result
    monkeypatch.setattr(archive,'retain_under_lock',changed)
    with pytest.raises(ValueError,match='policy source changed'):
        publish_household_state(state,store=store,expected_current_id=None,guard=guard,advice_context=context)
    assert not (store/'current.json').exists()
    assert (store/'advice-originals'/(state['state_id']+'.json')).exists()


def test_storage_aware_baseline_withdrawal_and_reenable_preserve_originals(tmp_path):
    from household.state_advice_originals import read_confirmed_advice
    from household.weather_originals import archive_inventory
    state,context,guard,path=made(tmp_path);store=tmp_path/'store'
    publish_household_state(state,store=store,expected_current_id=None,guard=guard,advice_context=context)
    original={str(p.relative_to(store)):p.read_bytes() for p,size in archive_inventory(store)}
    previous=state
    for enabled,now in [(False,'2026-10-31T12:01:01Z'),(True,'2026-10-31T12:01:02Z')]:
        advice=coordinate_advice(snapshot=state['snapshot'],forecast_bundle=state['forecast'],policy=context['policy'],
            candidate_scenarios=[],capability_registry={},previous_report=previous['advisories'],now=now,baseline_thermal_enabled=enabled)
        current=assemble_household_state(snapshot=state['snapshot'],forecast=state['forecast'],advisories=advice,history={},applicability={},previous_state=previous,now=now)
        publish_household_state(current,store=store,expected_current_id=previous['state_id'],guard=guard,advice_context=context,advice_baseline_enabled=enabled)
        assert bool(advice['suggestions']) is enabled
        assert current['forecast']==state['forecast'] and read_confirmed_advice(store,current['state_id'])[1]==advice
        previous=current
    assert all((store/p).read_bytes()==raw for p,raw in original.items())
    assert len(archive_inventory(store))==9


def test_event_only_runtime_replays_but_other_runtime_changes_are_refused(tmp_path):
    from household.state_advice_originals import EVENT_ONLY_ADVICE_RUNTIME, replay_advice_original
    from household.state_contracts import seal

    state,context,_,_=made(tmp_path)
    legacy=prepare_advice_original(state,policy_context=context,previous_state=None)
    legacy['runtime_manifest'].pop('advice/policy.py')
    legacy['runtime_manifest'].update(EVENT_ONLY_ADVICE_RUNTIME)
    legacy['evidence_id']=identity({k:v for k,v in legacy.items() if k!='evidence_id'})
    assert replay_advice_original(legacy,state=state)==state['advisories']

    unrelated=deepcopy(legacy)
    unrelated['runtime_manifest']['advisories.py']='e'*64
    unrelated['evidence_id']=identity({k:v for k,v in unrelated.items() if k!='evidence_id'})
    with pytest.raises(ValueError,match='context/runtime differs'):
        replay_advice_original(unrelated,state=state)

    body={k:v for k,v in state.items() if k!='state_id'}
    body['component_status']={**body['component_status'],
        'history_checkpoint':{'available':True,'reason':None},
        'outcome_checkpoint':{'available':True,'reason':None}}
    body['history']={'event_count':1,'event_watermark':'a'*64,
                     'outcome_count':1,'outcome_watermark':'b'*64}
    new=seal(body,'state_id')
    with pytest.raises(ValueError,match='context/runtime differs'):
        replay_advice_original(legacy,state=new)


def test_previous_runtime_requires_both_exact_module_hashes(tmp_path):
    from household.state_advice_originals import PREVIOUS_ADVICE_RUNTIME, replay_advice_original

    state, context, _, _ = made(tmp_path)
    original = prepare_advice_original(state, policy_context=context, previous_state=None)
    for keys in (list(PREVIOUS_ADVICE_RUNTIME), ['advisories.py'], ['state_advice_originals.py']):
        candidate = deepcopy(original)
        candidate['runtime_manifest']['state_contracts.py'] = PRE_BINDING_CONTRACT
        candidate['runtime_manifest'].pop('advice/policy.py')
        for key in keys:
            candidate['runtime_manifest'][key] = PREVIOUS_ADVICE_RUNTIME[key]
        candidate['evidence_id'] = identity({k:v for k,v in candidate.items() if k!='evidence_id'})
        if len(keys) == 2:
            assert replay_advice_original(candidate, state=state) == state['advisories']
        else:
            with pytest.raises(ValueError, match='context/runtime differs'):
                replay_advice_original(candidate, state=state)

def test_scoped_storage_advice_replays_only_with_exact_previous_file_set(tmp_path):
    from household.state_advice_originals import SCOPED_STORAGE_RUNTIME, replay_advice_original
    state,context,_,_=made(tmp_path)
    supplied=prepare_advice_original(state,policy_context=context,previous_state=None)
    assert not any(supplied['runtime_manifest'][k]==v for k,v in SCOPED_STORAGE_RUNTIME.items())
    for keys in (['advisories.py'], ['state_advice_originals.py'], list(SCOPED_STORAGE_RUNTIME)):
        receipt=deepcopy(supplied)
        receipt['runtime_manifest']['state_contracts.py'] = PRE_BINDING_CONTRACT
        receipt['runtime_manifest'].pop('advice/policy.py')
        receipt['runtime_manifest'].update({k:SCOPED_STORAGE_RUNTIME[k] for k in keys})
        receipt['evidence_id']=identity({k:v for k,v in receipt.items() if k!='evidence_id'})
        if len(keys)==1:
            with pytest.raises(ValueError,match='context/runtime differs'):
                replay_advice_original(receipt,state=state)
        else:
            assert replay_advice_original(receipt,state=state)==state['advisories']
            receipt['runtime_manifest']['state_policy.py']='f'*64
            receipt['evidence_id']=identity({k:v for k,v in receipt.items() if k!='evidence_id'})
            with pytest.raises(ValueError,match='context/runtime differs'):
                replay_advice_original(receipt,state=state)


def test_unqualified_scenario_and_legacy_conflict_differ_only_on_explicit_replay():
    from test_household_advice_arbitration import Arbitration
    args=Arbitration().args()
    first=args['candidate_scenarios'][0]
    other={**first,'suggestions':[dict(domains=['thermal'],text='Contradictory option')]}
    args['candidate_scenarios']=[first,other]
    current=coordinate_advice(**args)
    assert current['scenario_id'] is None and not current['suggestions']
    assert 'conflicting_scenario_definitions' in current['reasons']
    prior=coordinate_advice(**args,_replay_v3=True)
    assert prior['suggestions']==first['suggestions']
    assert not prior['automatic_actuation'] and not current['automatic_actuation']
    args['candidate_scenarios']=[{k:v for k,v in first.items() if k!='actions'}]
    assert not coordinate_advice(**args)['suggestions']
    assert coordinate_advice(**args,_replay_v3=True)['suggestions']==first['suggestions']
    args['candidate_scenarios']=[first]
    args['capability_registry']=None
    assert not coordinate_advice(**args)['suggestions']


def test_native_age_endpoint_and_earlier_field_deadline_preserved_for_replay():
    from test_household_advice_arbitration import Arbitration
    args=Arbitration().args()
    field=dict(value=12,status='available',observed_at='2026-10-31T11:59:30Z',
               available_at=args['now'],valid_until='2026-10-31T12:14:00Z',max_age_seconds=90)
    args['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']=field
    assert coordinate_advice(**args, _replay_v3=True)['valid_until']=='2026-10-31T12:01:00+00:00'
    assert coordinate_advice(**args, _inclusive_age=True)['valid_until']=='2026-10-31T12:01:00.000001+00:00'
    assert coordinate_advice(**args, _inclusive_age=False)['valid_until']=='2026-10-31T12:01:00+00:00'
    field['valid_until']='2026-10-31T12:00:03Z'
    assert coordinate_advice(**args)['valid_until']=='2026-10-31T12:00:03+00:00'


def critical_receipt(tmp_path):
    """Make a genuine sealed v3 *fixture*. No persistence or transport."""
    from household.state_fields import normalize_observation, build_household_snapshot
    from test_household_state_contracts import receipt, spec
    _, context, _, _ = made(tmp_path)
    args = arguments()
    original = args['snapshot']
    key = 'energy/battery_bank/reported_soc/bms_aggregate'
    field = normalize_observation(
        {**receipt(12), 'source_id': 'bank'},
        field_spec={**spec('bank'), 'key': key, 'unit': 'percent', 'max_age_seconds': 90},
        available_at='2026-10-31T12:00:00+00:00')
    current = build_household_snapshot(
        observations=[field], estimates=[], entity_registry=original['entity_registry'],
        operating_context=original['operating_context'], temporal_policy=original['temporal_policy'],
        code_revision=original['code_revision'], config_revision=original['config_revision'],
        as_of=NOW, known_at=NOW).to_dict()
    args.update(snapshot=current, forecast_snapshot=original, policy=context['policy'],
                candidate_scenarios=[], capability_registry={}, previous_report=None)
    advice = coordinate_advice(**args)
    state = assemble_household_state(snapshot=current, forecast=args['forecast_bundle'],
        advisories=advice, history={}, applicability={}, previous_state=None, now=NOW)
    value = prepare_advice_original(state, policy_context=context, previous_state=None,
                                    forecast_snapshot=original)
    return state, value


def test_critical_original_pins_deadline_semantics_and_every_remaining_file(tmp_path):
    from household.advisories import INCLUSIVE_AGE_DEADLINE
    from household.state_advice_originals import (
        INCLUSIVE_ADVISORIES_SHA256, WITHDRAWN_ADVISORIES_SHA256, replay_advice_original)
    state, receipt = critical_receipt(tmp_path)
    assert state['advisories']['outlook']['status'] == 'actual_critical'
    assert state['advisories']['automatic_actuation'] is False
    current, peer = (INCLUSIVE_ADVISORIES_SHA256, WITHDRAWN_ADVISORIES_SHA256)
    if not INCLUSIVE_AGE_DEADLINE:
        current, peer = peer, current
    from household.advisories import EXPLAIN_THERMAL_TRANSITIONS
    if not EXPLAIN_THERMAL_TRANSITIONS:
        from household.state_advice_originals import _NO_EXPLANATIONS
        current = _NO_EXPLANATIONS
    assert current != peer and receipt['runtime_manifest']['advisories.py'] == current
    assert replay_advice_original(receipt, state=state) == state['advisories']
    bound = '2026-10-31T12:01:30' + ('.000001' if INCLUSIVE_AGE_DEADLINE else '') + '+00:00'
    assert state['advisories']['valid_until'] == bound
    for changed in [None, *receipt['runtime_manifest']]:
        forged = deepcopy(receipt)
        files = forged['runtime_manifest']
        files['advisories.py'] = peer
        if changed is not None:
            files[changed] = 'f' * 64
        forged['evidence_id'] = identity({k:v for k,v in forged.items() if k != 'evidence_id'})
        reason = 'context/runtime differs' if changed is not None else 'replay differs'
        with pytest.raises(ValueError, match=reason):
            replay_advice_original(forged, state=state)


def test_unaffected_report_can_reopen_on_only_the_matching_peer(tmp_path):
    from household.state_advice_originals import (
        INCLUSIVE_ADVISORIES_SHA256, WITHDRAWN_ADVISORIES_SHA256, replay_advice_original)
    state, context, _, _ = made(tmp_path)
    value = prepare_advice_original(state, policy_context=context, previous_state=None)
    for peer in [INCLUSIVE_ADVISORIES_SHA256, WITHDRAWN_ADVISORIES_SHA256]:
        candidate = deepcopy(value)
        candidate['runtime_manifest']['advisories.py'] = peer
        candidate['evidence_id'] = identity({k:v for k,v in candidate.items() if k != 'evidence_id'})
        assert replay_advice_original(candidate, state=state) == state['advisories']


def test_prior_deadline_coordinators_require_exact_original_reader(tmp_path):
    from household import state_advice_originals as originals
    state, context, _, _ = made(tmp_path)
    value = prepare_advice_original(state, policy_context=context, previous_state=None)
    for peer in originals._PRIOR_DEADLINE_PAIR:
        for reader in (None, originals._PRIOR_READER):
            candidate = deepcopy(value)
            candidate['runtime_manifest']['state_contracts.py'] = PRE_BINDING_CONTRACT
            candidate['runtime_manifest'].pop('advice/policy.py')
            candidate['runtime_manifest']['advisories.py'] = peer
            if reader:
                candidate['runtime_manifest']['state_advice_originals.py'] = reader
            candidate['evidence_id'] = identity({k:v for k,v in candidate.items() if k != 'evidence_id'})
            if reader:
                assert originals.replay_advice_original(candidate, state=state) == state['advisories']
            else:
                with pytest.raises(ValueError, match='context/runtime differs'):
                    originals.replay_advice_original(candidate, state=state)


def test_thermal_withdrawal_is_independent_of_battery_deadline(tmp_path, monkeypatch):
    from hashlib import sha256
    from pathlib import Path
    from household import advisories, state_advice_originals as originals
    code = Path(advisories.__file__).read_bytes()
    code = code.replace(b'INCLUSIVE_AGE_DEADLINE = False', b'INCLUSIVE_AGE_DEADLINE = True')
    withdrawn = code.replace(b'EXPLAIN_THERMAL_TRANSITIONS = True', b'EXPLAIN_THERMAL_TRANSITIONS = False')
    assert sha256(withdrawn).hexdigest() == originals._NO_EXPLANATIONS
    state, context, _, _ = made(tmp_path)
    value = prepare_advice_original(state, policy_context=context, previous_state=None)
    current = {**value['runtime_manifest'], 'advisories.py': originals.INCLUSIVE_ADVISORIES_SHA256}
    peer = {**current, 'advisories.py': originals._NO_EXPLANATIONS}
    calls = []
    def record(**kwargs):
        calls.append((kwargs['_inclusive_age'], kwargs['_explain_thermal']))
        return advisories.coordinate_advice(**kwargs)
    monkeypatch.setattr(originals, 'coordinate_advice', record)
    for installed, archived in [(peer, current), (current, peer)]:
        monkeypatch.setattr(originals, 'runtime_manifest', lambda: installed)
        candidate = {**value, 'runtime_manifest': archived}
        candidate['evidence_id'] = identity({k:v for k,v in candidate.items() if k != 'evidence_id'})
        assert originals.replay_advice_original(candidate, state=state) == state['advisories']
    assert calls == [(True, True), (True, False)]


def test_previous_capability_rules_require_exact_predecessor_manifest(tmp_path, monkeypatch):
    from household import advisories, state_advice_originals as originals
    state,context,_,_=made(tmp_path)
    value=prepare_advice_original(state,policy_context=context,previous_state=None)
    calls=[]
    def record(**kwargs):
        calls.append((kwargs['_replay_unbound'],kwargs['_inclusive_age'],kwargs['_explain_thermal']))
        return advisories.coordinate_advice(**kwargs)
    monkeypatch.setattr(originals,'coordinate_advice',record)
    for peer in originals._UNBOUND_COORDINATORS:
        for damage in ('reader','extra','changed',None):
            candidate=deepcopy(value)
            manifest=candidate['runtime_manifest']
            manifest['state_contracts.py'] = PRE_BINDING_CONTRACT
            manifest['advisories.py']=peer
            if damage!='reader':
                manifest['state_advice_originals.py']=originals._UNBOUND_READER
            if damage!='extra':
                manifest.pop('advice/policy.py')
            if damage=='changed':
                manifest['codec.py']='f'*64
            candidate['evidence_id']=identity({k:v for k,v in candidate.items() if k!='evidence_id'})
            if damage:
                with pytest.raises(ValueError,match='context/runtime differs'):
                    originals.replay_advice_original(candidate,state=state)
            else:
                assert originals.replay_advice_original(candidate,state=state)==state['advisories']
    assert calls==[(True,True,True),(True,False,True),(True,True,False)]


def test_no_freshness_retrofit_during_old_scenario_replay():
    from test_household_advice_arbitration import Arbitration
    args=Arbitration().args()
    args['capability_registry']['fan1'].pop('available_at')
    assert coordinate_advice(**args)['suggestions']==[]
    assert coordinate_advice(**args,_replay_unbound=True)['suggestions']


def issued_suggestion(tmp_path):
    from test_household_advice_arbitration import Arbitration
    from household.state_advice_originals import replay_advice_original
    policy_path = tmp_path / 'approved.json'
    policy = dict(schema='earthship-shared-household-advice-policy/v1',
                  approved_at='2026-10-31T10:00:00Z', valid_until='2026-10-31T13:00:00Z',
                  approval_ref='a'*64, reserve_soc_pct=20, plan_ahead_soc_pct=30,
                  comfort_f=None, scenario_preference=['baseline'])
    policy['policy_id'] = identity(policy)
    policy_path.write_bytes(canonical(policy))
    policy_path.chmod(0o600)
    args = arguments()
    args['policy'], context, guard = read_effective_advice_policy_context(
        policy_path, thermal_preferences_path=tmp_path/'absent', now=NOW)
    fixture = Arbitration().args()
    candidate = fixture['candidate_scenarios'][0]
    registry = fixture['capability_registry']
    for key in ('bundle_id', 'input_snapshot_id', 'scenario_id'):
        candidate[key] = args['forecast_bundle'][key]
    registry['fan1'].update(snapshot_id=args['snapshot']['snapshot_id'],
                            valid_until='2026-10-31T12:01:30Z')
    original = dict(candidate_scenarios=[candidate], capability_registry=registry)
    report = coordinate_advice(**args, **original, previous_report=None)
    assert report['suggestions'] == candidate['suggestions']
    assert report['valid_until'] == '2026-10-31T12:01:30+00:00'
    state = assemble_household_state(snapshot=args['snapshot'], forecast=args['forecast_bundle'],
        advisories=report, history={}, applicability={}, previous_state=None, now=NOW)
    guard()
    receipt = prepare_advice_original(state, policy_context=context, previous_state=None, **original)
    assert replay_advice_original(receipt, state=state) == report
    return state, receipt


def test_issued_suggestion_replay_requires_original_capability_and_protected_policy(tmp_path):
    from household.state_advice_originals import replay_advice_original
    state, receipt = issued_suggestion(tmp_path)
    for change in ('override', 'policy'):
        altered = deepcopy(receipt)
        if change == 'override':
            altered['inputs']['capability_registry']['fan1']['manual_override'] = True
        else:
            altered['runtime_manifest']['state_contracts.py'] = PRE_BINDING_CONTRACT
            altered['runtime_manifest'].pop('advice/policy.py')
        altered['evidence_id'] = identity({k:v for k,v in altered.items() if k != 'evidence_id'})
        with pytest.raises(ValueError, match='replay differs|context/runtime differs'):
            replay_advice_original(altered, state=state)


def test_exact_name_replay_requires_matching_reader_and_policy(tmp_path, monkeypatch):
    from household import advisories, state_advice_originals as originals
    state, receipt = issued_suggestion(tmp_path)
    calls = []

    def record(**kwargs):
        calls.append((kwargs['_replay_exact_names'], kwargs['_inclusive_age'],
                      kwargs['_explain_thermal'], kwargs['_replay_unbound']))
        return advisories.coordinate_advice(**kwargs)

    monkeypatch.setattr(originals, 'coordinate_advice', record)
    for peer in originals._EXACT_COORDINATORS:
        for damage in (*originals._EXACT_FILES, 'codec.py', None):
            candidate = deepcopy(receipt)
            manifest = candidate['runtime_manifest']
            manifest['state_contracts.py'] = PRE_BINDING_CONTRACT
            manifest.update(originals._EXACT_FILES)
            manifest['advisories.py'] = peer
            if damage:
                manifest[damage] = 'f' * 64
            candidate['evidence_id'] = identity({k:v for k,v in candidate.items() if k != 'evidence_id'})
            if damage:
                with pytest.raises(ValueError, match='context/runtime differs'):
                    originals.replay_advice_original(candidate, state=state)
            else:
                assert originals.replay_advice_original(candidate, state=state) == state['advisories']
    assert calls == [(True, True, True, False), (True, False, True, False), (True, True, False, False)]


def test_exact_name_replay_preserves_prior_conflict_rule():
    from test_household_advice_arbitration import Arbitration
    args = Arbitration().args()
    args['policy']['protected_entities'] = ['FAN1']
    assert not coordinate_advice(**args)['suggestions']
    assert coordinate_advice(**args, _replay_exact_names=True)['suggestions']
    args['capability_registry']['fan1']['manual_override'] = True
    assert not coordinate_advice(**args, _replay_exact_names=True)['suggestions']


def test_previous_reader_requires_previous_validator(tmp_path, monkeypatch):
    from household import state_advice_originals as originals
    state, context, _, _ = made(tmp_path)
    original = prepare_advice_original(state, policy_context=context, previous_state=None)
    current = original['runtime_manifest']
    previous_reader = '625068d01a3c73b51436209e46dac9dbc1fd4c8b8884041eeedbe22af23e38fb'
    strict = 'cc92604395f8dfa7000342c15bb684fdeaa379b4f32fb4516951fc85ec87b58c'
    assert current['state_contracts.py'] in (strict, PRE_BINDING_CONTRACT)
    previous = {**current, 'state_contracts.py': PRE_BINDING_CONTRACT,
                'state_advice_originals.py': previous_reader,
                'advisories.py': originals._INDIVIDUAL_COORDINATORS[0]}
    forward = {**current, 'state_contracts.py': strict}
    rollback = {**current, 'state_contracts.py': PRE_BINDING_CONTRACT}
    for installed in (forward, rollback):
        monkeypatch.setattr(originals, 'runtime_manifest', lambda: installed)
        for manifest in (previous, forward, rollback,
                         {**previous, 'state_contracts.py': strict},
                         {**rollback, 'codec.py': 'e' * 64},
                         {**forward, 'state_contracts.py': 'f' * 64}):
            receipt = {**original, 'runtime_manifest': manifest}
            receipt['evidence_id'] = identity({k:v for k,v in receipt.items() if k != 'evidence_id'})
            if manifest in (previous, forward, rollback):
                assert originals.replay_advice_original(receipt, state=state) == state['advisories']
            else:
                with pytest.raises(ValueError, match='context/runtime differs'):
                    originals.replay_advice_original(receipt, state=state)


def test_only_exact_previous_runtime_preserves_issued_multi_action_without_joint_result(tmp_path):
    from household import state_advice_originals as originals
    state, receipt = issued_suggestion(tmp_path)
    # Same expiry and text, but two individually qualified actions.
    inputs = receipt['inputs']
    registry = inputs['capability_registry']
    registry['fan2'] = dict(registry['fan1'])
    inputs['candidate_scenarios'][0]['actions'].append(dict(entity_id='fan2', effect_qualified=True))

    def with_manifest(**files):
        candidate = {**receipt, 'runtime_manifest': {**receipt['runtime_manifest'], **files}}
        candidate['evidence_id'] = identity({k:v for k,v in candidate.items() if k != 'evidence_id'})
        return originals.replay_advice_original(candidate, state=state)

    with pytest.raises(ValueError, match='replay differs'):
        with_manifest()
    reader = {'state_advice_originals.py': originals._INDIVIDUAL_READER}
    with pytest.raises(ValueError, match='context/runtime differs'):
        with_manifest(**reader)
    for peer in originals._INDIVIDUAL_COORDINATORS:
        coordinator = {'advisories.py': peer}
        with pytest.raises(ValueError, match='context/runtime differs'):
            with_manifest(**coordinator)
        assert with_manifest(**reader, **coordinator) == state['advisories']
        with pytest.raises(ValueError, match='context/runtime differs'):
            with_manifest(**reader, **coordinator, **{'codec.py': 'e' * 64})
