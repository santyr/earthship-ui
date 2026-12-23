"""Final timing gate inside a resource-admitted, disposable HOME replay scope."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import time

PREP = 'thermal-native-geometry-prepare.timer'
CAPTURE = 'thermal-provisional-forecast.timer'
LEARNER = 'thermal-native-six-hourly.timer'
TIMERS = {PREP: 'thermal-native-geometry-prepare.service',
          CAPTURE: 'thermal-provisional-forecast.service',
          LEARNER: 'thermal-native-daily.service'}
SERVICES = (*TIMERS.values(), 'household-calibrated-energy.service',
            'household-calibrated-score.service', 'thermal-provisional-score.service')
FIELDS = ('Id,Unit,ActiveState,SubState,LoadState,MainPID,NextElapseUSecRealtime,'
          'LastTriggerUSec,NeedDaemonReload')


def snapshot():
    text = subprocess.check_output(
        ['systemctl', '--user', 'show', '--timestamp=unix', '-p', FIELDS,
         *TIMERS, *SERVICES], text=True, timeout=3)
    rows = {}
    for block in text.strip().split('\n\n'):
        row = dict(line.split('=', 1) for line in block.splitlines())
        if row['Id'] in rows:
            raise ValueError('duplicate unit')
        rows[row['Id']] = row
    return rows


def stamp(raw):
    if not re.fullmatch(r'@[0-9]{1,12}', raw):
        raise ValueError('missing timer clock')
    return int(raw[1:])


def ready(rows, now, seconds):
    if set(rows) != set(TIMERS).union(SERVICES):
        return False
    if any(row['LoadState'] != 'loaded' or row['NeedDaemonReload'] != 'no'
           for row in rows.values()):
        return False
    for name in SERVICES:
        row = rows[name]
        if (row['ActiveState'], row['SubState'], row['MainPID']) != ('inactive', 'dead', '0'):
            return False
    deadlines = {}
    for name, target in TIMERS.items():
        row = rows[name]
        if (row['ActiveState'], row['SubState'], row['Unit']) != ('active', 'waiting', target):
            return False
        prev = stamp(row['LastTriggerUSec'])
        due = stamp(row['NextElapseUSecRealtime'])
        if not 0 < prev <= now < due:
            return False
        if name == LEARNER:
            if now - prev <= 110*60 or due - now <= 15*60 + seconds + 10:
                return False
        elif due - now > 300:
            return False
        deadlines[name] = due
    # Between preparation and capture the next capture precedes the next
    # preparation. Keep that entire interval free, even for a short replay.
    return now + seconds + 10 < deadlines[PREP] < deadlines[CAPTURE]


def in_work_scope():
    uid = os.getuid()
    prefix = (f'0::/user.slice/user-{uid}.slice/user@{uid}.service/'
              'earthship.slice/earthship-work.slice/')
    return bool(re.fullmatch(re.escape(prefix) + r'earthship-job-[a-f0-9]{32}\.scope',
                             Path('/proc/self/cgroup').read_text().strip()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=int, required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if not 1 <= args.seconds <= 75 or len(args.command) < 2 or args.command[0] != '--':
        parser.error('expected 1 to 75 seconds and -- followed by an absolute command')
    if not Path(args.command[1]).is_absolute():
        parser.error('absolute replay command required')
    try:
        if not in_work_scope():
            return 75
        rows = snapshot()
        if not ready(rows, time.time(), args.seconds):
            return 75
    except (KeyError, OSError, ValueError, subprocess.SubprocessError):
        return 75
    # Enforce the requested runtime inside the existing kernel scope. No
    # automatic retry, writable host mount, network or production dispatch.
    cmd = ['/usr/bin/timeout', '--kill-after=2s', str(args.seconds),
           '/usr/bin/bwrap', '--ro-bind', '/', '/', '--dev', '/dev',
           '--proc', '/proc', '--tmpfs', '/run', '--tmpfs', '/tmp', '--unshare-net',
           '--unshare-pid', '--die-with-parent', '--', *args.command[1:]]
    os.execv(cmd[0], cmd)


if __name__ == '__main__':
    raise SystemExit(main())
