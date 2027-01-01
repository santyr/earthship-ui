"""Offline fixtures for the effective HOME issuer and trigger inventory."""
import json
import re
from pathlib import Path
import pytest
import check_household_authority as audit

REVISION = 'a' * 40
STORE = '/shared'


def selection():
    commands, units = {}, {}
    values = {'--shared-state-revision': REVISION, '--shared-state-store': STORE,
              '--shared-weather-store': STORE}
    for name, tokens in audit.selection.items():
        commands[name] = ' '.join(t + ' ' + values.get(t, '') for t in tokens)
        key = audit.trigger_for(name)
        parked = name in (audit.CAPTURE, audit.DELIVERY)
        units[name] = dict(Id=name, LoadState='loaded', Result='success', UnitFileState='static',
                           ActiveState='inactive', TriggeredBy='' if parked else key)
        units[key] = dict(Id=key, LoadState='loaded', Result='success', Triggers=name,
                          UnitFileState='disabled' if parked else 'enabled',
                          ActiveState='inactive' if parked else 'active')
    return commands, units


def test_inventory_and_selected_issuer():
    record = json.loads((Path(__file__).resolve().parents[1] /
                         'docs/operations/household-state-consumers-20261220.json').read_bytes())
    result = audit.verify_routes(*selection(), STORE, REVISION)
    assert result['forecast_issuer'] == record['forecast_issuer'] == audit.ISSUER
    assert set(result['parked'].values()) == {audit.CAPTURE, audit.DELIVERY}
    assert len(result["active"]) == 11
    assert not record['automatic_actuation'] and not record['retirement_actions_performed']
    assert len({entry['surface'] for entry in record['entries']}) == 8
    revisions = [*record["earlier_writer_revisions"], record["selected_writer_revision"]]
    assert len(set(revisions)) == len(revisions)
    assert all(re.fullmatch(r"[0-9a-f]{40}", revision) for revision in revisions)
    for field in ("selected_deployment_sha256", "issuer_deployment_sha256"):
        assert re.fullmatch(r"[0-9a-f]{64}", record[field])
    for entry in record['entries']:
        assert all(entry[key] for key in ('consumers', 'writer', 'replacement', 'gate', 'rollback'))


@pytest.mark.parametrize('damage', ['extra', 'mixed', 'withdrawn', 'double', 'legacy',
                                    'different_store', 'different_revision', 'parked_active'])
def test_mixed_or_withdrawn_selection_rejected(damage):
    commands, units = selection()
    if damage == 'extra':
        commands['household-other.service'] = commands[audit.ISSUER]
    if damage == 'mixed':
        commands[audit.ISSUER] += ' --shared-observations'
    if damage == 'withdrawn':
        del commands[audit.ISSUER]
    if damage == 'double':
        commands[audit.ISSUER] += ' --publish'
    if damage == 'legacy':
        commands[audit.WEATHER] = 'weather_publish.py --publish'
    if damage == 'different_store':
        commands[audit.ISSUER] = commands[audit.ISSUER].replace(STORE, '/other')
    if damage == 'different_revision':
        commands[audit.ISSUER] = commands[audit.ISSUER].replace(REVISION, 'b'*40)
    if damage == 'parked_active':
        units[audit.trigger_for(audit.DELIVERY)]['ActiveState'] = 'active'
    with pytest.raises(ValueError):
        audit.verify_routes(commands, units, STORE, REVISION)


def deployment(tmp_path, **changes):
    from hashlib import sha256
    commands, units = selection()
    paths = {}
    for name in (audit.CYCLE, audit.ISSUER, audit.CAPTURE, audit.DELIVERY):
        script = audit.selection[name][0]
        key = 'openhab/scripts/' + script
        path = tmp_path/'sources'/key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'# example')
        paths[key] = sha256(path.read_bytes()).hexdigest()
        commands[name] = commands[name].replace(script, str(path))
    doc = dict(stage=str(tmp_path), code_revision=REVISION, source_manifest=paths,
               automatic_actuation=False)
    doc.update(changes)
    raw = json.dumps(doc).encode()
    (tmp_path/'deployment.json').write_bytes(raw)
    pin = sha256(raw).hexdigest()
    commands[audit.CYCLE] = commands[audit.CYCLE].replace('--stage', f'--stage {tmp_path}')
    commands[audit.CYCLE] += ' --deployment-sha256=' + pin
    return commands, units, pin


def test_release_reports_only_pins_and_count(tmp_path):
    commands, _, pin = deployment(tmp_path)
    assert audit.verify_release(commands, REVISION, pin) == dict(deployment_sha256=pin, source_files=2)


@pytest.mark.parametrize('case', ['cycle', 'issuer', 'capture', 'delivery', 'double_stage',
                                  'pin', 'revision', 'file', 'manifest', 'authority', 'missing'])
def test_same_revision_cannot_hide_different_release(tmp_path, case):
    commands, _, pin = deployment(tmp_path, automatic_actuation=case == 'authority')
    if case in ('cycle', 'issuer', 'capture', 'delivery'):
        name = getattr(audit, case.upper())
        commands[name] = commands[name].replace('/sources/', '/other/')
    elif case == 'double_stage':
        commands[audit.CYCLE] += ' --stage=' + str(tmp_path)
    elif case == 'pin':
        pin = 'd' * 64
    elif case == 'revision':
        commands, _, pin = deployment(tmp_path, code_revision='e' * 40)
    elif case == 'file':
        (tmp_path/'sources/openhab/scripts/household_cycle.py').write_text('different')
    elif case == 'manifest':
        (tmp_path/'deployment.json').write_text('{}')
    elif case == 'missing':
        commands, _, pin = deployment(tmp_path, source_manifest={})
    with pytest.raises(ValueError):
        audit.verify_release(commands, REVISION, pin)


def test_recheck_rejects_switch_during_file_read(tmp_path, monkeypatch):
    commands, units, pin = deployment(tmp_path)
    routes = audit.verify_routes(commands, units, STORE, REVISION)
    changed = {**commands, audit.DELIVERY: commands[audit.DELIVERY].replace('/sources/', '/other/')}
    calls = iter([(routes, commands), (routes, changed)])
    monkeypatch.setattr(audit, '_installed_selection', lambda revision: next(calls))
    with pytest.raises(ValueError, match='changed during verification'):
        audit.installed_routes(REVISION, pin)


def test_scheduled_fit_requires_both_pins_and_identical_sources(tmp_path):
    commands, _, selected = deployment(tmp_path/'fit')
    prior, _, issuer = deployment(tmp_path/'prior')
    commands[audit.ISSUER] = prior[audit.ISSUER]
    with pytest.raises(ValueError):
        audit.verify_release(commands, REVISION, selected)
    report = audit.verify_release(commands, REVISION, selected, issuer)
    assert report == dict(deployment_sha256=selected, issuer_deployment_sha256=issuer, source_files=2)
    with pytest.raises(ValueError):
        audit.verify_release(commands, REVISION, selected, selected)
    script = tmp_path/'prior/sources/openhab/scripts'/audit.selection[audit.CYCLE][0]
    script.write_bytes(b'changed non-entry source')
    with pytest.raises(ValueError, match='source differs'):
        audit.verify_release(commands, REVISION, selected, issuer)


def test_separate_issuer_cannot_add_files(tmp_path):
    import hashlib
    commands, _, selected = deployment(tmp_path/'fit')
    prior, _, _ = deployment(tmp_path/'prior')
    commands[audit.ISSUER] = prior[audit.ISSUER]
    path = tmp_path/'prior/deployment.json'
    doc = json.loads(path.read_bytes())
    (tmp_path/'prior/sources/extra').write_bytes(b'')
    doc['source_manifest']['extra'] = hashlib.sha256(b'').hexdigest()
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match='manifests differ'):
        audit.verify_release(commands, REVISION, selected, hashlib.sha256(path.read_bytes()).hexdigest())


@pytest.mark.parametrize('name,verb,flag', [
    ('energy-current-forecast-snapshot.service', 'current-forecast-snapshot', '--shared-state-store'),
    ('energy-data-quality.service', 'data-quality', '--shared-forecasts'),
    ('energy-ui-publish.service', 'energy-ui-publish', '--shared-forecasts'),
])
def test_analytics_reader_requires_own_role_and_shared_mode(name, verb, flag):
    commands, units = selection()
    assert name in commands and verb in commands[name].split()
    for bad in (commands[name].replace(verb, 'other-reader'),
                commands[name].replace(flag, '--unused'),
                commands[name] + ' --publish',
                commands[name] + ' ' + flag,
                commands[name] + ' --shared-common-prepare'):
        with pytest.raises(ValueError):
            audit.verify_routes({**commands, name: bad}, units, STORE, REVISION)
    units[name]['TriggeredBy'] += ' extra.timer'
    with pytest.raises(ValueError, match='trigger relationship'):
        audit.verify_routes(commands, units, STORE, REVISION)


def test_analytics_collector_rejects_different_store():
    commands, units = selection()
    key = 'energy-current-forecast-snapshot.service'
    commands[key] = commands[key].replace(STORE, '/other')
    with pytest.raises(ValueError, match='different selection'):
        audit.verify_routes(commands, units, STORE, REVISION)


def test_analytics_role_cannot_be_inferred_from_path_or_duplicated():
    commands, _ = selection()
    name = 'energy-data-quality.service'
    for bad in ('/usr/bin/data-quality --shared-forecasts',
                'other-reader --config /config/data-quality --shared-forecasts',
                'data-quality energy-ui-publish --shared-forecasts'):
        with pytest.raises(ValueError):
            audit.verify({**commands, name: bad})
    with pytest.raises(ValueError, match='unexpected worker'):
        audit.verify({**commands, 'energy-data-quality-extra.service': commands[name]})


def test_installed_inventory_queries_both_analytics_families(monkeypatch):
    from fnmatch import fnmatchcase
    commands, _ = selection()

    def query(argv, **kwargs):
        if 'list-unit-files' in argv:
            patterns = argv[argv.index('--no-legend') + 1:]
            return ''.join(name + ' static\n' for name in commands
                           if any(fnmatchcase(name, p) for p in patterns))
        return commands[argv[argv.index('show') + 1]]

    monkeypatch.setattr(audit.subprocess, 'check_output', query)
    assert audit.installed()['concrete_units'] == len(commands)


SCORE = 'thermal-provisional-score.service'


def deferred(stage='/release/final', pin='a' * 64):
    root = f'{stage}/sources/openhab/scripts'
    scorer = f'{root}/household_forecast_score.py'
    return ('{ path=/usr/bin/python3 ; argv[]=/usr/bin/python3 '
            f'{scorer} --defer-admission /usr/bin/python3 {root}/household_job_run.py '
            '--production --minimum-mib 256 --preferred-mib 768 --tasks 24 --seconds 120 '
            f'-- /venv/bin/python3.12 {scorer} --config /config.json --stage {stage} '
            f'--deployment-sha256 {pin} --shared-state-store {STORE} ; ignore_errors=no }}')


def test_deferred_scorer_is_one_worker():
    commands, units = selection()
    commands[SCORE] = deferred()
    assert audit.verify_routes(commands, units, STORE, REVISION)['forecast_issuer'] == audit.ISSUER


@pytest.mark.parametrize('old,new', [
    ('--defer-admission', ''), ('--defer-admission', '--defer-admission --defer-admission'),
    ('--production', '--publish'), ('--seconds 120', '--seconds 121'),
    ('--tasks 24', '--tasks 25'), ('--preferred-mib 768', '--preferred-mib 1024'),
    ('/release/', '/different/'), ('--stage /release', '--stage /other'),
    ('-- /venv', '-- -- /venv'), ('--config', '--publish --config'),
    ('--shared-state-store', 'household_forecast_score.py --shared-state-store'),
    ('--shared-state-store', '--shared-state-store /shared --shared-state-store'),
    ('--shared-state-store', '--publish --shared-state-store'),
    ('--shared-state-store', 'household_job_run.py --shared-state-store'),
    ('--shared-state-store', '--stage /other --shared-state-store'),
])
def test_broken_deferred_command_is_rejected(old, new):
    commands, _ = selection()
    commands[SCORE] = deferred().replace(old, new, 1)
    with pytest.raises(ValueError):
        audit.verify(commands)


def test_defer_marker_cannot_hide_a_missing_entry_or_move_to_another_role():
    for name in (SCORE, audit.CYCLE):
        commands, _ = selection()
        commands[name] += ' --defer-admission'
        with pytest.raises(ValueError):
            audit.verify(commands)


@pytest.mark.parametrize('damage', ['none', 'different_stage', 'different_pin', 'missing_launcher'])
def test_deferred_scorer_tracks_selected_release(tmp_path, damage):
    from hashlib import sha256
    commands, _, old = deployment(tmp_path)
    path = tmp_path / 'deployment.json'
    doc = json.loads(path.read_bytes())
    for script in ('household_forecast_score.py', 'household_job_run.py'):
        if damage == 'missing_launcher' and script == 'household_job_run.py':
            continue
        key = 'openhab/scripts/' + script
        (tmp_path / 'sources' / key).write_bytes(b'# paired')
        doc['source_manifest'][key] = sha256(b'# paired').hexdigest()
    path.write_text(json.dumps(doc))
    pin = sha256(path.read_bytes()).hexdigest()
    commands[audit.CYCLE] = commands[audit.CYCLE].replace(old, pin)
    commands[SCORE] = deferred('/other' if damage == 'different_stage' else str(tmp_path),
                               old if damage == 'different_pin' else pin)
    if damage == 'none':
        assert audit.verify_release(commands, REVISION, pin)['source_files'] == 4
    else:
        with pytest.raises(ValueError, match='deferred score differs'):
            audit.verify_release(commands, REVISION, pin)


def test_deferred_archive_pair_is_complete():
    commands, _ = selection()
    suffix = ' --shared-archive-journal /journal --shared-archive-intent-sha256 ' + 'b' * 64
    for tail in (suffix, suffix[:-1], ' --shared-archive-journal /journal', ' --retained-native'):
        commands[SCORE] = deferred().replace(' ; ignore_errors', tail + ' ; ignore_errors')
        if tail == suffix:
            assert audit.verify(commands) == audit.ISSUER
        else:
            with pytest.raises(ValueError):
                audit.verify(commands)


def test_scorer_change_during_source_verification_is_rejected(monkeypatch):
    commands, _ = selection()
    after = dict(commands)
    after[SCORE] = deferred()
    snapshots = iter([({}, commands), ({}, after)])
    monkeypatch.setattr(audit, '_installed_selection', lambda revision: next(snapshots))
    monkeypatch.setattr(audit, 'verify_release', lambda *args: {})
    with pytest.raises(ValueError, match='changed during verification'):
        audit.installed_routes(REVISION, 'a' * 64)


@pytest.mark.parametrize('name', [audit.ISSUER, audit.CAPTURE, audit.DELIVERY])
def test_unselected_receiver_cannot_appear_in_current_release_inventory(name):
    commands, units = selection()
    commands[name] += ' --shared-glazing-sha256 ' + 'e'*64
    with pytest.raises(ValueError, match='conflicting publication mode'):
        audit.verify_routes(commands,units,STORE,REVISION)
