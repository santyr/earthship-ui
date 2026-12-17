from hashlib import sha256
from pathlib import Path
from shutil import copyfile

import pytest

import household_native_common_capture as common
import household_native_family as family
import household_native_handoff as handoff
from household.codec import canonical
from household import state_history_catalog as history
from household.state_history import HistoryStore
from household.state_history_membership_pack import HistoryMembershipPack, write_membership_archive, write_membership_return
from household.state_storage import _write_new
from household_native_source_upgrade import verify_common_writer_revision
from test_household_state_history import fact

REVISION = 'a' * 40


def config(tmp_path, archive):
    body = {key: str(tmp_path / key) for key in common.PATHS}
    body.update(schema=common.MEMBERSHIP_SCHEMA if archive else common.HISTORY_SCHEMA,
                profile_sha256='a'*64, extended_pv=False, maximum_store_bytes=8*1024*1024,
                history_catalog=dict(path=str(tmp_path/'catalog'), max_segments=3, legacy_ledger=str(tmp_path/'older')))
    if archive:
        body['history_membership_archive'] = dict(directory=str(tmp_path/'pack'), sha256='b'*64)
    raw = canonical(body)
    path = tmp_path / ('packed-config.json' if archive else 'loose-config.json')
    _write_new(path, raw)
    pin = sha256(raw).hexdigest()
    assert common.read_config(path, pin) == (body, raw)
    return body, dict(path=str(path), sha256=pin)


def test_native_serving_and_observation_definitions_pin_the_same_pack(tmp_path, monkeypatch):
    body, reference = config(tmp_path, True)
    history_config = body['history_catalog']
    options = [
        '--shared-common-prepare', '--shared-independent-capture', '--shared-state-revision', REVISION,
        '--shared-weather-config', body['weather_config'], '--shared-state-store', body['shared_state_store'],
        '--shared-state-max-bytes', str(body['maximum_store_bytes']),
        '--profile', body['profile_path'], '--profile-sha256', body['profile_sha256'],
        '--shared-history-catalog', history_config['path'], '--shared-history-max-segments', '3',
    ]
    switches = [word for flag, values in common.history_membership_arguments(body).items()
                for word in (flag, *values)]
    writer = lambda args: dict(ExecStart='argv[]=/usr/bin/python3 ' + ' '.join(args) + ' ;')
    verify_common_writer_revision(common_capture=reference, code_revision=REVISION, writer_state=writer(options+switches))
    assert str(body['maximum_store_bytes']) in options
    # The profile, version and segment allowance are identical. A different
    # or ambiguous byte limit still makes this an incompatible writer.
    at = options.index('--shared-state-max-bytes')
    for replacement in ([], ['--shared-state-max-bytes','0'],
                        ['--shared-state-max-bytes', str(body['maximum_store_bytes'] + 1)],
                        ['--shared-state-max-bytes', str(body['maximum_store_bytes'] - 1)],
                        ['--shared-state-max-bytes'] * 2 + [str(body['maximum_store_bytes'])],
                        ['--shared-state-max-bytes', str(body['maximum_store_bytes'])] * 2,
                        ['--shared-state-max-bytes=' + str(body['maximum_store_bytes'])]):
        wrong = options[:at] + replacement + options[at+2:]
        with pytest.raises(ValueError, match='common writer.*budget'):
            verify_common_writer_revision(common_capture=reference, code_revision=REVISION,
                                          writer_state=writer(wrong+switches))

    with pytest.raises(ValueError, match='history selection required'):
        verify_common_writer_revision(common_capture=reference, code_revision=REVISION, writer_state=writer(options))
    _, loose = config(tmp_path, False)
    verify_common_writer_revision(common_capture=loose, code_revision=REVISION, writer_state=writer(options))
    with pytest.raises(ValueError, match='history selection required'):
        verify_common_writer_revision(common_capture=loose, code_revision=REVISION, writer_state=writer(options+switches))

    source = tmp_path/'stage/sources/openhab/scripts'
    source.mkdir(parents=True)
    modules = ['component_household_worker.py', 'household/state_history_catalog.py',
               'household/state_history_membership_pack.py', 'household/state_history_membership_rollover.py']
    for module in modules:
        (source/module).parent.mkdir(exist_ok=True)
        copyfile(Path(__file__).parent/module, source/module)
    monkeypatch.setattr(family, '_stage_record', lambda _stage, _pin: {'code_revision': REVISION})
    files = family._observation_schedule_files(
        dict(stage=str(tmp_path/'stage'), deployment_sha256='c'*64,
             common_capture=reference, shared_state_store=body['shared_state_store']),
        baseline_advice=False, openhab_projection=False, history_store=None,
        history_catalog=history_config['path'], history_max_segments=3,
    )
    for role in ('capture', 'delivery'):
        assert ' '.join(switches).encode() in files[f'household-observation-{role}.service']


def test_native_handoff_requires_loose_membership_before_retiring_or_rotating_pack(tmp_path, monkeypatch):
    root = tmp_path/'catalog'
    root.mkdir(mode=0o700)
    older = HistoryStore(tmp_path/'older')
    older.append_fact(fact())
    active = HistoryStore(tmp_path/'active')
    options = dict(max_segments=3, guard=lambda: None)
    original = history.publish_history_catalog(
        root, active=older.directory, expected=None, previous_history=None, **options,
    )
    history.publish_history_catalog(
        root, active=active.directory, expected=original, previous_history=older.references(), **options,
    )
    with history.catalog_history_writer(root, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:01:00Z')], guard=options['guard'])
        checkpoint = writer.references()
    archive = tmp_path/'pack'
    receipt = write_membership_archive(root, output=archive, guard=options['guard'])
    first = HistoryMembershipPack(archive, catalog=root, manifest_sha256=receipt['manifest_sha256'])
    with history.catalog_history_writer(root, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:02:00Z')], guard=options['guard'])
        current = writer.references()
    successor = tmp_path/'successor'
    retained = write_membership_archive(root, output=successor, previous=first, guard=options['guard'])
    next_pack = HistoryMembershipPack(successor, catalog=root, manifest_sha256=retained['manifest_sha256'])
    assert first.membership_identities(guard=options['guard']) < next_pack.membership_identities(guard=options['guard'])
    charges = history.history_membership_capacity(root, membership_pack=next_pack, **options)['membership']
    pack_bytes = sum(path.stat().st_size for directory in (archive, successor)
                     for path in directory.rglob('*') if path.is_file()
                     and path.parent != directory/'checkpoints')
    assert charges['packed_bytes']==pack_bytes
    loose = dict(path=str(root), max_segments=3, legacy_ledger=str(older.directory))
    packed = dict(loose, membership_archive=dict(directory=str(archive), sha256=receipt['manifest_sha256']))
    rotated = dict(loose, membership_archive=dict(directory=str(successor), sha256=retained['manifest_sha256']))
    monkeypatch.setattr(handoff, '_history_settings', lambda settings: settings)
    state = dict(history=checkpoint, component_status={'history_checkpoint': {'available': True, 'reason': None}})
    prior_pages = first.membership_identities(guard=options['guard'])
    page = root/'membership'/f'{next(iter(prior_pages))}.json'
    saved = tmp_path/page.name
    page.rename(saved)
    assert handoff._require_history_custody(packed, loose, state, guard=options['guard'])
    with pytest.raises(FileNotFoundError):
        handoff._require_history_custody(loose, packed, state, guard=options['guard'])
    with pytest.raises(FileNotFoundError):
        handoff._require_history_custody(rotated, packed, dict(state,history=current), guard=options['guard'])
    saved.rename(page)
    assert handoff._require_history_custody(loose, packed, state, guard=options['guard'])
    assert handoff._require_history_custody(rotated, packed, dict(state,history=current), guard=options['guard'])
    unrelated = tmp_path/'unrelated'
    unbound = write_membership_archive(root,output=unrelated,guard=options['guard'])
    arbitrary = dict(loose, membership_archive=dict(directory=str(unrelated),sha256=unbound['manifest_sha256']))
    with pytest.raises(ValueError, match='exact predecessor lineage'):
        handoff._require_history_custody(arbitrary, packed, dict(state,history=current), guard=options['guard'])

    rollback = tmp_path/'return'
    returned = write_membership_return(next_pack, output=rollback, guard=options['guard'])
    return_pack = HistoryMembershipPack(rollback, catalog=root, manifest_sha256=returned['manifest_sha256'])
    rollback_config = dict(loose, membership_archive=dict(directory=str(rollback), sha256=returned['manifest_sha256']))
    assert returned['charged_bytes'] == charges['charged_bytes']+(rollback/'MEMBERSHIP.json').stat().st_size
    returned_capacity = history.history_membership_capacity(root, membership_pack=return_pack, **options)['membership']
    assert returned_capacity['charged_bytes']==returned['charged_bytes']
    assert return_pack.membership_identities(guard=options['guard'])==prior_pages
    assert handoff._require_history_custody(rollback_config,rotated,dict(state,history=current),guard=options['guard'])
    assert handoff._require_history_custody(rotated,rollback_config,dict(state,history=current),guard=options['guard'])
    return_pack.verify(guard=options['guard'])

    import household_native_source_upgrade as upgrade
    from test_native_source_upgrade import original as original_model

    model = dict(original_model(),code_revision=REVISION)
    capture = dict(history_catalog=dict(path=str(root)), profile_path=str(tmp_path/'profile'))
    current_settings = dict(capture, history_membership_archive=rollback_config['membership_archive'])
    selected_settings = dict(capture, history_membership_archive=rotated['membership_archive'])
    monkeypatch.setattr(upgrade,'_capture_settings',lambda settings: settings)
    options_for_source = dict(previous_capture=current_settings,selected_capture=selected_settings,guard=options['guard'])
    upgrade.verify_membership_reselection(model,model,b'config',b'config',**options_for_source)
    with pytest.raises(ValueError,match='preserve exact forecast configuration'):
        upgrade.verify_membership_reselection(model,model,b'config',b'changed',**options_for_source)
    with pytest.raises(ValueError,match='change only the archive binding'):
        upgrade.verify_membership_reselection(model,model,b'config',b'config',
            **dict(options_for_source,selected_capture=dict(selected_settings,profile_path='other')))

    with pytest.raises(ValueError,match='exact successor'):
        handoff._require_history_custody(rollback_config,arbitrary,state,guard=options['guard'])
    with pytest.raises(ValueError,match='selected rotated membership archive'):
        write_membership_return(return_pack,output=tmp_path/'nested',guard=options['guard'])

    new_digest = next(iter(next_pack.membership_identities(guard=options['guard'])-prior_pages))
    new_file = root/'membership'/f'{new_digest}.json'
    assert next_pack.read(root/'membership',new_digest)==new_file.read_bytes()
    with pytest.raises(FileNotFoundError):
        return_pack.read(root/'membership',new_digest)
    saved_new = tmp_path/new_file.name
    new_file.rename(saved_new)
    with pytest.raises(FileNotFoundError):
        handoff._require_history_custody(rollback_config,rotated,state,guard=options['guard'])
    saved_new.rename(new_file)

    following = tmp_path/'following'
    following_receipt = write_membership_archive(root,output=following,previous=return_pack,guard=options['guard'])
    next_after_return = HistoryMembershipPack(following,catalog=root,manifest_sha256=following_receipt['manifest_sha256'])
    next_after_return.require_successor_of(next_pack,guard=options['guard'])

    later = tmp_path/'later-budget'
    monkeypatch.setattr(history,'MAX_MEMBERSHIP_STORE_BYTES',charges['charged_bytes']-1)
    with pytest.raises(ValueError,match='return exceeds the retained archive budget'):
        write_membership_return(next_pack,output=tmp_path/'return-over-budget',guard=options['guard'])
    with pytest.raises(ValueError,match='archive byte budget exhausted'):
        write_membership_archive(root,output=later,previous=first,guard=options['guard'])
    assert not (later/'MEMBERSHIP.json').exists()


def test_source_budget_only_adds_explicit_history_files():
    from household_cycle_deploy import _ADDITIONAL_HISTORY_SOURCE_FILES, _bounded_source_count, MAX_STAGED_SOURCES

    sources = {f'openhab/scripts/module_{number}.py': None for number in range(MAX_STAGED_SOURCES)}
    assert _bounded_source_count(sources)
    expanded = dict(sources, **dict.fromkeys(_ADDITIONAL_HISTORY_SOURCE_FILES))
    assert _bounded_source_count(expanded)
    expanded['openhab/scripts/unrelated.py'] = None
    assert not _bounded_source_count(expanded)
