"""Local-only continuity sample for the existing sanity timer."""
import contextlib
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import importlib.util
from io import StringIO
import json
from pathlib import Path
import shlex
import subprocess
import sys

class SelectionChanged(ValueError):
    pass


def verify_selected_reader(selected):
    output = subprocess.check_output(
        ['systemctl', '--user', 'show', 'household-calibrated-score.service',
         '-p', 'WorkingDirectory', '-p', 'ExecStart'],
        text=True, timeout=2,
    )
    properties = dict(line.split('=', 1) for line in output.splitlines())
    command = shlex.split(properties['ExecStart'].split('argv[]=', 1)[1].split(' ; ', 1)[0])
    if Path(properties['WorkingDirectory']) / 'openhab/scripts' != Path(selected['source']):
        raise SelectionChanged
    for flag, key in (
        ('--shared-state-store', 'owner'),
        ('--shared-archive-journal', 'archive_journal'),
        ('--shared-archive-intent-sha256', 'archive_intent'),
    ):
        if command.count(flag) != 1 or command[command.index(flag) + 1] != selected[key]:
            raise SelectionChanged


release = Path(__file__).resolve().parent
try:
    selected = json.loads((release / 'selection.json').read_bytes())
    verify_selected_reader(selected)
    source = Path(selected['source'])
    for name, digest in selected['reader_digests'].items():
        if sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError('archive reader selection changed')
    sys.path.insert(0, str(source))
    for name, path in (
        ('household.weather_confirmation_continuity', 'weather_confirmation_continuity.py'),
        ('continuity_audit', 'household_state_audit.py'),
    ):
        spec = importlib.util.spec_from_file_location(name, release / path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)

    end = datetime.now(timezone.utc) - timedelta(minutes=2)
    start = end - timedelta(minutes=45)
    output = StringIO()
    with contextlib.redirect_stdout(output):
        status = module.main([
            '--state-health-store', selected['owner'], '--inspect-weather-continuity-window',
            start.isoformat(), end.isoformat(), '--shared-archive-journal', selected['archive_journal'],
            '--shared-archive-intent-sha256', selected['archive_intent'],
        ])
    if status:
        raise ValueError('continuity audit did not complete')
    verify_selected_reader(selected)
    result = json.loads(output.getvalue())['weather_confirmation_continuity']
    report = dict(status=result['status'], scope=result['coverage_scope'],
                  checkpoint_selection=result['checkpoint_selection'],
                  usable_weather_roots=result['usable_weather_roots'],
                  gaps=[{key: gap[key] for key in ('start', 'end', 'seconds')}
                        for gap in result['gaps']])
except (OSError, ValueError, KeyError, TypeError, ImportError, IndexError, SystemExit, subprocess.SubprocessError) as error:
    report = dict(status='unavailable', reason=type(error).__name__)
print('Weather continuity ' + json.dumps(report, sort_keys=True), flush=True)
raise SystemExit(1 if report['status'] == 'unavailable' else 0)
