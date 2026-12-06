"""Run the approved serving learner with a separately qualified pause controller."""
import argparse
import importlib.util
from pathlib import Path
import re
import subprocess
import sys


CONTROLLER_FILES = frozenset({
    'openhab/scripts/household_job_launch.py',
    'openhab/scripts/household_native_lifecycle.py',
    'openhab/scripts/household_native_postboot.py',
    'openhab/scripts/household_native_postboot_recovery.py',
    'openhab/systemd/user/earthship-work-nativeverification.slice',
    'scripts/run-native-cleanup-learner.py',
})


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], timeout=10).decode()


def serving_revision(serving, controller):
    for root in (serving, controller):
        if (root.resolve() != root or git(root, 'rev-parse', '--show-toplevel').strip() != str(root)
                or git(root, 'status', '--porcelain').strip()):
            raise ValueError('clean exact native source checkout required')
    revision = git(serving, 'rev-parse', 'HEAD').strip()
    if re.fullmatch('[a-f0-9]{40}', revision) is None:
        raise ValueError('exact serving source revision required')
    git(controller, 'merge-base', '--is-ancestor', revision, 'HEAD')
    changed = git(controller, 'diff', '--name-only', '-z', revision, 'HEAD', '--').split('\0')
    if any(name and name not in CONTROLLER_FILES and
           re.fullmatch(r'openhab/scripts/test_[^/]+\.py', name) is None for name in changed):
        raise ValueError('native controller differs outside the cleanup repair')
    return revision


def verify_pairing(serving, revision):
    from household_cycle_deploy import _service_state, verify_stage
    from household_native_training import effective_selection
    from household_native_source_upgrade import verify_common_writer_revision
    from household_native_family import selected_common_capture

    selection = effective_selection()
    stage = Path(selection['stage'])
    pin = selection['deployment_sha256']
    if verify_stage(stage, expected_deployment_sha256=pin)['code_revision'] != revision:
        raise ValueError('learner serving checkout differs from the installed forecast revision')
    verify_common_writer_revision(
        common_capture=selected_common_capture(stage, deployment_sha256=pin, guard=lambda: None),
        code_revision=revision, writer_state=_service_state(Path('household-calibrated-energy.service')),
    )
    import household_native_daily
    import household_native_training
    for module in (household_native_daily, household_native_training):
        if Path(module.__file__).resolve() != serving/'openhab/scripts'/Path(module.__file__).name:
            raise ValueError('learner modules must come from the approved serving checkout')
    return household_native_daily.main


def select_controller(controller):
    name = 'household_native_lifecycle'
    if name in sys.modules:
        raise ValueError('cleanup controller must be selected before learner imports it')
    source = controller/'openhab/scripts'/f'{name}.py'
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.modules[name] = module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serving-root', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--config', type=Path)
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    controller = Path(__file__).resolve().parents[1]
    serving = args.serving_root
    revision = serving_revision(serving, controller)
    sys.path.insert(0, str(serving/'openhab/scripts'))
    learner = verify_pairing(serving, revision)
    select_controller(controller)
    if args.check:
        print(revision, flush=True)
        return 0
    return learner(['--config', str(args.config)])


if __name__ == '__main__':
    raise SystemExit(main())
