"""The capacity path is opt-in, paired and reversible only before rollover."""
from copy import deepcopy

import pytest
import household_native_common_capture as common
import household_native_handoff as handoff
from household_native_source_upgrade import verify_capacity_reselection
from household_history_transition import predecessor
from household.state_history import HistoryStore
from household import state_history_catalog as history
from test_household_history_transition import full_catalog, guard
from test_native_source_upgrade import original


@pytest.fixture(params=[3, 4])
def pair(tmp_path, request, monkeypatch):
    root, low, state, _ = full_catalog(tmp_path, request.param)
    low.update(shared_state_store='/store', weather_config='/weather')
    state['state_id'] = '4'*64
    high = deepcopy(low)
    high['history_catalog']['max_segments'] = request.param + 1
    captures = {'small': low, 'large': high}
    monkeypatch.setattr(common, 'read_config', lambda path, pin: (captures[path], b''))
    model = dict(original(), code_revision='2'*40)
    model['source_manifest']['openhab/scripts/household_history_transition.py'] = '3'*64
    proof = predecessor(low, state, guard=guard)
    proof['state_id'] = state['state_id']
    params = dict(previous_capture=dict(path='small', sha256='1'*64),
                  selected_capture=dict(path='large', sha256='2'*64),
                  catalog_sha256=proof['catalog_sha256'], guard=guard)
    return root, model, captures, params, state, proof


@pytest.mark.parametrize('reverse', [False, True])
def test_explicit_capacity_only(pair, reverse):
    _, model, captures, params, state, proof = pair
    if reverse:
        params['previous_capture'], params['selected_capture'] = params['selected_capture'], params['previous_capture']
    approved = verify_capacity_reselection(model, model, b'config', b'config', **params)
    approved['proof'] = proof
    old, new = [dict(common_capture=params[key]) for key in ('previous_capture', 'selected_capture')]
    with pytest.raises(ValueError, match='exact history catalog'):
        handoff._require_history_custody(new, old, state, guard=guard)
    assert handoff._require_history_custody(new, old, state, guard=guard, capacity=approved)
    with pytest.raises(ValueError, match='confirmed predecessor'):
        handoff._require_history_custody(new, old, dict(state, state_id='5'*64), guard=guard, capacity=approved)
    options = {role: dict(history_catalog=captures[params[role+'_capture']['path']]['history_catalog']['path'],
                          history_store=None, baseline_advice=False, openhab_projection=True,
                          history_max_segments=approved[role]) for role in ('previous', 'selected')}
    handoff._verify_capacity_options(options, approved)
    with pytest.raises(ValueError):
        handoff._verify_capacity_options(dict(selected=options['selected']), approved)
    for drift in [dict(baseline_advice=True), dict(openhab_projection=1), dict(history_catalog='/other'),
                  dict(history_max_segments=approved['previous']), dict(history_store='/flat')]:
        with pytest.raises(ValueError, match='paired observation'):
            handoff._verify_capacity_options(dict(options, selected=dict(options['selected'], **drift)), approved)


@pytest.mark.parametrize('drift', ['model', 'source', 'revision', 'config', 'archive', 'catalog',
                                    'allowance', 'head', 'weather', 'module'])
def test_forbid_combined_transitions(pair, drift):
    _, model, captures, params, _, _ = pair
    target = deepcopy(model)
    high = captures['large']
    if drift == 'model':
        target['artifact_sha256'] = 'f'*64
    elif drift == 'revision':
        target['code_revision'] = 'e'*40
    elif drift == 'source':
        target['source_manifest']['other'] = '1'*64
    elif drift == 'module':
        model['source_manifest'].clear()
        target['source_manifest'].clear()
    elif drift == 'archive':
        high['history_membership_archive'] = dict(directory='/other', sha256='a'*64)
    elif drift == 'catalog':
        high['history_catalog']['path'] = '/other'
    elif drift == 'allowance':
        high['history_catalog']['max_segments'] += 1
    elif drift == 'head':
        params['catalog_sha256'] = 'c'*64
    elif drift == 'weather':
        high['weather_config'] = '/other'
    with pytest.raises(ValueError):
        verify_capacity_reselection(model, target, b'config', b'other' if drift == 'config' else b'config', **params)


def test_never_shrink_after_next_selection(pair, tmp_path):
    root, model, _, params, _, proof = pair
    pin = history.publish_history_catalog(root, active=HistoryStore(tmp_path/'next').directory,
        previous_history=proof['active_history'], expected=proof['catalog_sha256'], max_segments=proof["proposed_limit"], guard=guard)
    params['previous_capture'], params['selected_capture'] = params['selected_capture'], params['previous_capture']
    for head in (proof['catalog_sha256'], pin):
        with pytest.raises(ValueError, match='bounded history catalog'):
            verify_capacity_reselection(model, model, b'config', b'config', **dict(params, catalog_sha256=head))


def test_paired_handoff_reconstructs_proof_and_rejects_later_append(pair, tmp_path, monkeypatch):
    """Use the serving fixture with simulated capture metadata and no unit manager."""
    import json
    from pathlib import Path
    from household import state_confirmation, state_publication
    import household_native_family as family
    from test_native_serving_upgrade import fixture
    from test_household_cycle_deploy import write

    root, _, captures, params, state, proof = pair
    work = tmp_path/'serving'
    work.mkdir(mode=0o700)
    deploy, _, target, kwargs, targets, previous = fixture(work, monkeypatch)
    base = targets['preparer_service'].parent
    timer = base/'thermal-provisional-forecast.timer.d'/'zzzz-household-native-forecast-timer.conf'
    timer.parent.mkdir(mode=0o700, exist_ok=True)
    write(timer, b'[Timer]\n')
    state.update(generation_sequence=415)
    monkeypatch.setattr(state_publication, 'read_current', lambda *_: state)
    monkeypatch.setattr(state_confirmation, 'read_confirmed_state',
                        lambda *_, **kw: (dict(confirmed_at='2026-10-31T11:00:00Z'), state))
    original_verify = family.verify
    native = {}
    schedules = {}
    for path, name, role in [(previous, 'small', 'previous'), (target, 'large', 'selected')]:
        native[path] = dict(original_verify(path, guard=guard),
                            common_capture=params[role+'_capture'], shared_state_store=str(root))
        captures[name]['shared_state_store'] = str(root)
        write(path/'forecast-timer.conf', timer.read_bytes())
        schedule = work/name
        schedule.mkdir(mode=0o700)
        schedules[schedule] = dict(family_path=str(path), options=dict(history_store=None,
            history_catalog=str(root), history_max_segments=captures[name]['history_catalog']['max_segments'],
            baseline_advice=True, openhab_projection=True))
        write(schedule/'observation-schedule.json', deploy._encode(schedules[schedule]))
        for unit in family.OBSERVATION_FILES.values():
            write(schedule/unit, name.encode())
            if role == 'previous':
                write(base/unit, name.encode())
    monkeypatch.setattr(family, 'verify', lambda path, **kw: native[Path(path)])
    monkeypatch.setattr(family, 'verify_observation_schedule', lambda path, **kw: schedules[Path(path)])
    monkeypatch.setattr(handoff, '_observation_units_inactive', lambda *_: None)
    original_stage = deploy.verify_stage
    def verify_stage(*args, **kw):
        result = original_stage(*args, **kw)
        result['source_manifest']['openhab/scripts/household_history_transition.py'] = '3'*64
        return result
    monkeypatch.setattr(deploy, 'verify_stage', verify_stage)
    from weather_learning import production_pv_runtime
    monkeypatch.setattr(production_pv_runtime, 'runtime_manifest',
                        lambda: {'openhab/scripts/household_history_transition.py': '3'*64})
    kwargs.update(previous_observation_schedule=work/'small', observation_schedule=work/'large')
    with pytest.raises(ValueError, match='exact history catalog'):
        handoff.prepare(target, **kwargs)
    handoff.prepare(target, **kwargs, capacity_catalog_sha256=proof['catalog_sha256'])
    output = kwargs['output']
    record = handoff.verify(output, guard=guard)
    assert record['history_capacity']['proof']['checkpoint'] == proof['checkpoint']
    assert set(family.OBSERVATION_FILES) <= set(record['changes'])
    receipt = output/'handoff.json'
    raw = receipt.read_bytes()
    forged = json.loads(raw)
    forged['history_capacity']['proof']['event_count'] += 1
    receipt.write_bytes(deploy._encode(forged))
    with pytest.raises(ValueError, match='original bindings'):
        handoff.verify(output, guard=guard)
    receipt.write_bytes(raw)
    from test_household_history_transition import event
    count = proof['previous_limit']
    HistoryStore(tmp_path/str(count - 1)).append_fact(event(count))
    with pytest.raises(ValueError, match='ledger differs'):
        handoff.verify(output, guard=guard)
    assert all((base/name).read_bytes() == b'small' for name in family.OBSERVATION_FILES.values())


@pytest.mark.parametrize('old,new', [(2, 3), (3, 5), (4, 4), (5, 6), (6, 5), (4.0, 5), (4, '5')])
def test_reject_unsupported_capacity_steps(old, new):
    from household_native_source_upgrade import supported_capacity_step
    assert not supported_capacity_step(old, new)


@pytest.mark.parametrize('key', ['previous_limit', 'proposed_limit', 'catalog_sha256'])
def test_require_matching_proof_even_for_unchanged_state(pair, key):
    _, model, _, params, state, proof = pair
    approved = verify_capacity_reselection(model, model, b'config', b'config', **params)
    approved['proof'] = dict(proof, **{key: 'f'*64 if key == 'catalog_sha256' else proof[key] + 1})
    with pytest.raises(ValueError, match='confirmed predecessor'):
        handoff._require_history_custody(dict(common_capture=params['selected_capture']),
                                         dict(common_capture=params['previous_capture']),
                                         state, guard=guard, capacity=approved)
