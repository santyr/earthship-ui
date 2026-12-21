"""ExecCondition for HOME archive maintenance during a managed source change."""
from pathlib import Path
import os
import re
import subprocess
import sys

LEARNER = 'thermal-native-six-hourly.timer'
TRIGGERS = (LEARNER, 'daily-pv-score.timer', 'household-calibrated-energy.path',
            'household-calibrated-score.timer', 'thermal-provisional-forecast.timer',
            'thermal-provisional-score.timer', 'weathernext-evaluate.timer',
            'weathernext-publish.timer')


def show(units, fields):
    text = subprocess.check_output(
        ['systemctl', '--user', '--no-pager', 'show', '--property=Id,' + fields, *units],
        text=True, timeout=5)
    return [dict(line.split('=', 1) for line in block.splitlines())
            for block in text.strip().split('\n\n') if block]


def managed(row):
    return (row['ActiveState'] in ('activating', 'active') and int(row['MainPID']) > 0
            and re.fullmatch(r'earthship-job-[0-9a-f]{32}\.service', row['Id']) is not None
            and re.search(r'argv\[\]=\S+ -B /\S+/manage\.py managed-\S+ recover [0-9a-f]{64} ;',
                          row['ExecStopPost']) is not None)


def recovery_running():
    return any(managed(row) for row in show(
        ['earthship-job-*.service'], 'ActiveState,MainPID,ExecStopPost'))


def condition(rows, store, running):
    # Leave ordinary starts to the existing owner and its in-flight checks.
    if rows.get(LEARNER) == ('loaded', 'active'):
        return 0
    if (rows == dict.fromkeys(TRIGGERS, ('loaded', 'inactive'))
            and store.is_dir() and not os.path.lexists(store / 'pending') and running()):
        print('deferred for managed eight-trigger pause')
        return 1
    raise RuntimeError('learner unavailable outside a verified maintenance pause')


def main():
    try:
        rows = {row['Id']: (row['LoadState'], row['ActiveState'])
                for row in show(TRIGGERS, 'LoadState,ActiveState')}
        return condition(rows, Path.home() / '.local/state/household-schedule-maintenance',
                         recovery_running)
    except Exception as error:
        # ExecCondition interprets 1 through 254 as clean skips.
        print('Archive window check failed:', type(error).__name__, file=sys.stderr)
        return 255


if __name__ == '__main__':
    result = main()
    # Reserve a distinct code so interpreter errors cannot look like skips.
    sys.exit(42 if result == 1 else result)
