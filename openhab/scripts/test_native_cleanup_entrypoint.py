"""A cleanup-only update must keep the learner and writer's serving revision."""
import importlib.util
from pathlib import Path
import sys

import pytest


def entrypoint():
    script = Path(__file__).resolve().parents[2]/'scripts/run-native-cleanup-learner.py'
    spec = importlib.util.spec_from_file_location('cleanup_entrypoint_test', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_allow_only_clean_cleanup_controller_difference(tmp_path, monkeypatch):
    launcher = entrypoint()
    serving = tmp_path/'serving'
    controller = tmp_path/'controller'
    revision = 'a'*40
    changed = ['openhab/scripts/household_native_lifecycle.py',
               'openhab/scripts/test_native_cleanup_entrypoint.py']
    clean = True

    def git(root, *args):
        if args == ('rev-parse', '--show-toplevel'):
            return str(root)
        if args == ('rev-parse', 'HEAD'):
            assert root == serving
            return revision
        if args == ('status', '--porcelain'):
            return '' if clean else 'a local edit'
        if args == ('merge-base', '--is-ancestor', revision, 'HEAD'):
            assert root == controller
            return ''
        assert args == ('diff', '--name-only', '-z', revision, 'HEAD', '--')
        return '\0'.join(changed)

    monkeypatch.setattr(launcher, 'git', git)
    assert launcher.serving_revision(serving, controller) == revision
    changed.append('openhab/scripts/household_native_training.py')
    with pytest.raises(ValueError, match='outside the cleanup repair'):
        launcher.serving_revision(serving, controller)
    clean = False
    with pytest.raises(ValueError, match='clean exact native source'):
        launcher.serving_revision(serving, controller)


def test_require_the_incumbent_and_writer_revision(monkeypatch,tmp_path):
    import household_cycle_deploy as deploy
    import household_native_family as family
    import household_native_training as training

    launcher = entrypoint()
    serving = Path(training.__file__).resolve().parents[2]
    revision = 'a'*40
    installed = {'code_revision': revision}
    import json
    from hashlib import sha256
    from household_native_common_capture import PATHS, SCHEMA
    config={key:str(tmp_path/key) for key in PATHS}
    config.update(schema=SCHEMA,profile_sha256='d'*64,maximum_store_bytes=8192,extended_pv=False)
    path=tmp_path/'capture.json'
    path.write_text(json.dumps(config))
    path.chmod(0o600)
    reference={'path':str(path),'sha256':sha256(path.read_bytes()).hexdigest()}
    command=f"argv[]=cmd --shared-common-prepare --shared-independent-capture --shared-state-revision {revision} --shared-weather-config {config['weather_config']}"
    writer={'ExecStart':command}
    monkeypatch.setattr(training, 'effective_selection', lambda: {'stage': '/approved', 'deployment_sha256': 'b'*64})
    monkeypatch.setattr(deploy, 'verify_stage', lambda *a, **kw: installed)
    monkeypatch.setattr(deploy, '_service_state', lambda *a: writer)
    monkeypatch.setattr(family, 'selected_common_capture', lambda *a, **kw: reference)
    assert launcher.verify_pairing(serving, revision).__module__ == 'household_native_daily'
    writer['ExecStart']=command+'-alternate'
    with pytest.raises(ValueError,match='paired common writer weather configuration'):
        launcher.verify_pairing(serving,revision)
    writer['ExecStart']=command
    installed['code_revision'] = 'c'*40
    with pytest.raises(ValueError, match='installed forecast revision'):
        launcher.verify_pairing(serving, revision)
    installed['code_revision'] = revision
    writer['ExecStart'] = writer['ExecStart'].replace(revision, 'c'*40)
    with pytest.raises(ValueError, match='paired common writer revision'):
        launcher.verify_pairing(serving, revision)


def test_select_cleanup_without_replacing_training_module(monkeypatch):
    import household_native_training as training

    launcher = entrypoint()
    controller = Path(__file__).resolve().parents[2]
    # Seed the key so the pytest fixture restores the previous module on exit.
    noop = object()
    monkeypatch.setitem(sys.modules, 'household_native_lifecycle', noop)
    with pytest.raises(ValueError, match='before learner imports'):
        launcher.select_controller(controller)
    sys.modules.pop('household_native_lifecycle')
    launcher.select_controller(controller)
    assert sys.modules['household_native_training'] is training
    assert Path(sys.modules['household_native_lifecycle'].__file__) == controller/'openhab/scripts/household_native_lifecycle.py'
