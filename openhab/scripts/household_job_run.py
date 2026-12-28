#!/usr/bin/env python3
"""Run local development/ML work within the shared kernel resource budget."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

# This outer process imports helpers from a closed immutable stage. Set both
# protections before those imports; child-only settings arrive too late.
sys.dont_write_bytecode=True
os.environ['PYTHONDONTWRITEBYTECODE']='1'

from household_job_budget import AdmissionDeferred, MiB
from household_job_pool import HostPressureDeferred, POOL_NAME
from household_job_launch import launch_job, start_scope


def _check_wait(command, wait_seconds, *, production=False, collection=False,
                child_minimum_bytes=0, seconds=0, **_):
    # Only the long-running native learner can wait through a complete
    # five-minute publication cycle. No budget is granted during this wait.
    learner = (production and child_minimum_bytes > 0 and seconds >= 1800
               and len(command) == 7 and command[1] == '-B'
               and Path(command[2]).name == 'run-native-cleanup-learner.py'
               and command[3] == '--serving-root' and command[5] == '--config')
    limit = 0 if collection else (420 if learner else 120)
    if type(wait_seconds) is not int or not 0 <= wait_seconds <= limit:
        raise ValueError(f'admission wait must be an integer from 0 to {limit} seconds')


def launch_with_admission_wait(command, *, wait_seconds=0, launch=None,
                               spawn=None, clock=None, sleep=None, **kwargs):
    """Wait unreserved before a first spawn; never retry executed work.

    Every attempt uses the normal serialized admission and fresh kernel
    counters. The caller's outer deadline continues to apply while waiting.
    """
    _check_wait(command, wait_seconds, **kwargs)
    launch = launch_job if launch is None else launch
    spawn = start_scope if spawn is None else spawn
    clock = time.monotonic if clock is None else clock
    sleep = time.sleep if sleep is None else sleep
    deadline = clock() + wait_seconds
    spawned = False

    def once(*args, **options):
        nonlocal spawned
        if wait_seconds and clock() >= deadline:
            raise AdmissionDeferred('admission wait expired before scope start')
        spawned = True  # Even a failed spawn must never be retried here.
        return spawn(*args, **options)

    while True:
        try:
            return launch(command, spawn=once, **kwargs)
        except AdmissionDeferred:
            remaining = deadline - clock()
            if spawned or remaining <= 0:
                raise
            # launch_job has released its admission lock before returning.
            sleep(min(2, remaining))
            if clock() >= deadline:
                raise


def _wait_for_native_score(command, second, *, clock=time.time, sleep=time.sleep):
    """Delay only UTC current/history slots, before requesting any pool resources."""
    if second != 40 or len(command) < 3 or command[2] != '--config' or (
            Path(command[1]) != Path(__file__).with_name('household_forecast_score.py')):
        raise ValueError('only the paired native scorer can delay launch')
    now = clock()
    minute = int(now // 60)
    if minute % 5 != 1:
        return
    target = minute * 60 + second
    if now < target:
        sleep(target - now)
        resumed = clock()
        if not target <= resumed < (minute + 1) * 60:
            raise ValueError('native score slot changed while waiting')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minimum-mib',type=int,default=256)
    parser.add_argument('--preferred-mib',type=int,default=1024)
    parser.add_argument('--child-minimum-mib',type=int,default=0,help='leave conservative headroom for a later child request; not a lease')
    parser.add_argument('--production',action='store_true')
    parser.add_argument('--collection',action='store_true',help='strict compatible acquisition leaf profile')
    parser.add_argument('--tasks',type=int,default=96)
    parser.add_argument('--seconds',type=int,default=600)
    parser.add_argument('--native-score-launch-second',type=int,choices=(40,))
    parser.add_argument('--admission-wait-seconds',type=int,default=0,
        help='optional unreserved pre-spawn wait, 120 seconds maximum or 420 for the native learner; outer deadlines still apply')
    parser.add_argument('command',nargs=argparse.REMAINDER)
    args=parser.parse_args()
    command=args.command
    if command[:1]==['--']:command=command[1:]
    def interrupted(signum,frame):raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,interrupted)
    try:
        _check_wait(command, args.admission_wait_seconds, production=args.production,
                    collection=args.collection, child_minimum_bytes=args.child_minimum_mib * MiB,
                    seconds=args.seconds)
        if args.native_score_launch_second is not None:
            if not args.production or args.collection or args.admission_wait_seconds or args.child_minimum_mib:
                raise ValueError('expected standalone production scoring')
            _wait_for_native_score(command, args.native_score_launch_second)
        relative=subprocess.check_output(['systemctl','--user','show',POOL_NAME,
            '--value','-p','ControlGroup'],text=True,timeout=5).strip()
        prefix=f'/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/'
        if relative!=prefix+'earthship.slice/'+POOL_NAME:
            raise ValueError('active owned work slice required')
        runner = launch_job if not args.admission_wait_seconds else launch_with_admission_wait
        wait = {} if not args.admission_wait_seconds else {'wait_seconds':args.admission_wait_seconds}
        return runner(command,**wait,pool_path=Path('/sys/fs/cgroup')/relative.lstrip('/'),
            lock_path=Path('/run/user')/str(os.getuid())/'earthship-job-admission.lock',
            minimum_bytes=args.minimum_mib*MiB,preferred_bytes=args.preferred_mib*MiB,
            production=args.production,tasks=args.tasks,seconds=args.seconds,collection=args.collection,
            child_minimum_bytes=args.child_minimum_mib*MiB)
    except AdmissionDeferred as error:
        reasons = {
            'admission wait expired before scope start': 'admission_wait_expired',
            'another job is being admitted': 'admission_lock',
            'insufficient shared RAM headroom': 'memory_budget',
            'sustained host memory pressure': 'host_memory_pressure',
            'emergency host RAM reserve reached': 'host_memory_reserve',
        }
        reason = reasons.get(str(error), 'unclassified')
        scope = getattr(error, 'authorized_scope', None)
        phase = 'running' if scope else ('admission' if reason != 'unclassified' else 'unknown')
        try:
            report = dict(event='household_job_deferred', phase=phase, reason=reason, scope=scope)
            if isinstance(error, HostPressureDeferred):
                report['measurement'] = error.measurement
            print(json.dumps(report), file=sys.stderr, flush=True)
            print('Job deferred: shared resource headroom is currently reserved.', file=sys.stderr)
        except OSError:
            pass
        return 75
    except KeyboardInterrupt:
        return 130
    except (OSError,ValueError,TimeoutError,subprocess.SubprocessError):
        print('Job refused: shared resource admission could not be verified.',file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
