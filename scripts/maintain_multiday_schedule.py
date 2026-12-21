"""Schedule one qualified archive transaction through the installed HOME owner."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

HIGH_WATER = 448
BATCH = 64
OWNER = 'household-calibrated-score.service'


def properties(unit, *keys):
    lines = subprocess.check_output(
        ['systemctl', '--user', 'show', '--timestamp=unix', unit, *('-p'+k for k in keys)],
        text=True, timeout=5)
    return dict(line.split('=', 1) for line in lines.splitlines())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def eligible(count, pending):
    require(not pending, 'unverified archive attempt requires inspection')
    require(type(count) is int and 0 <= count <= 512, 'invalid active count')
    return count >= HIGH_WATER


def healthy(available_kib, pressure, until_fit, since_fit, active):
    return (not active and until_fit > 1200 and since_fit > 6600
            and available_kib >= 6*1024**2 and set(pressure) == {'some', 'full'}
            and all(0 <= v <= .5 for v in pressure.values()))


def headroom():
    timer = properties('thermal-native-six-hourly.timer', 'NextElapseUSecRealtime',
                       'LastTriggerUSec', 'ActiveState')
    require(timer['ActiveState'] == 'active', 'learner clock unavailable')
    now = time.time()
    available = next(int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()
                     if line.startswith('MemAvailable:'))
    pressure = {row.split()[0]: float(row.split()[1].split('=')[1])
                for row in Path('/proc/pressure/memory').read_text().splitlines()}
    return healthy(available, pressure, int(timer['NextElapseUSecRealtime'].removeprefix('@'))-now,
                   now-int(timer['LastTriggerUSec'].removeprefix('@')),
                   properties('thermal-native-daily.service','ActiveState')['ActiveState']!='inactive')


def quiet():
    for unit in (OWNER,'household-calibrated-energy.service','thermal-provisional-forecast.service'):
        if properties(unit,'ActiveState')['ActiveState'] != 'inactive':
            return False
    for name in ('household-calibrated-score.timer','thermal-provisional-forecast.timer'):
        due = properties(name,'NextElapseUSecRealtime')['NextElapseUSecRealtime']
        if not due.startswith('@') or int(due[1:])-time.time() < 110:
            return False
    return True


def verify_package(package):
    subprocess.run(['sha256sum','--quiet','-c','INPUTS.sha256'],cwd=package,check=True)
    root, python = (package/'SELECTION.path').read_text().splitlines()
    expected = json.loads((package/'binding.json').read_bytes())
    require(root == expected['scorer_root'] == properties(OWNER,'WorkingDirectory')['WorkingDirectory'],
            'selected scorer changed')
    subprocess.run([python,'-IB',package/'verify-selected.py',root],check=True)
    return Path(root), python, expected


def check_plan(doc, expected):
    require(doc['binding'] == expected, 'owner or archive policy changed')
    plan = doc['plan']
    require(eligible(plan['active_origins'],False) and len(plan['origins']) == BATCH,
            'completed batch unavailable')


def check_replay(intent, result, expected):
    """Bind the owner's replay receipt to the batch selected under lock."""
    check_plan(intent, expected)
    plan = intent['plan']
    require(intent['direction'] == 'forward'
            and result['before_active'] == plan['active_origins']
            and result['after_active'] == plan['active_origins'] - BATCH
            and result['after_archived'] - result['before_archived'] == BATCH
            and result.get('unchanged_existing_membership') is True
            and result.get('production_writes') is False
            and result.get('observation_queries') == 0,
            'archive verification incomplete')
    replay = result.get('report_replay')
    require(isinstance(replay, list) and len(replay) == 2,
            'two boundary reports required')
    entries = plan['origins']
    for row, original in zip(replay, (entries[0], entries[-1])):
        require(isinstance(row, dict) and type(row.get('packed')) is bool
                and row.get('origin') == original['origin']
                and row.get('report_id') == original['report_id'],
                'archive boundary replay differs from committed batch')


def new_attempt(state):
    # The owner's evidence contains absolute paths. Partition at creation so
    # old attempts never need renaming, walking or deletion to make progress.
    require(shutil.disk_usage(state).free >= 2**30, 'insufficient disk reserve')
    day = state / time.strftime('attempts-%Y-%m-%d', time.gmtime())
    day.mkdir(mode=0o700, exist_ok=True)
    require(not day.is_symlink() and day.stat().st_dev == state.stat().st_dev,
            'local evidence directory required')
    return Path(tempfile.mkdtemp(prefix='batch-', dir=day))


def maintain(package, state, apply):
    root, python, expected = verify_package(package)
    owner = Path(expected['owner_store'])
    index = owner/'outcomes/multiday-index.json'
    pending = state/'pending'
    require(index.stat().st_size <= 2**20,'schedule exceeds reader budget')
    count = len(json.loads(index.read_bytes())['origins'])
    if not eligible(count,pending.exists()):
        return f'below threshold ({count})'
    if not headroom():
        return 'deferred to host or learner'
    work = new_attempt(state)
    for name in ('SELECTION.path','rollover-multiday-schedule.py'):
        shutil.copyfile(package/name,work/name)
    plan = work/'plan-attempt-1'
    plan.mkdir()
    env = dict(os.environ, PYTHONPATH=f"{root}/openhab/scripts:{Path.home()}/Solar_PV/analytics/src",
               OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    def readonly(script,*args):
        subprocess.run(['bwrap','--ro-bind','/','/','--bind',work,work,'--dev','/dev',
                        '--proc','/proc','--unshare-net',python,'-B',package/script,*args],
                       cwd=work,env=env,check=True,timeout=78)
    readonly('rollover-multiday-schedule.py','plan',plan)
    check_plan(json.loads((plan/'plan.json').read_bytes()),expected)
    if not headroom():
        return 'deferred before rehearsal'
    readonly('check-forward-budget.py',work)
    readonly('verify-readiness.py',work)
    if not apply:
        return 'rehearsed without production writes'
    # Only the qualified owner may change the schedule. Its own second clock
    # check, index comparison, capacity reservation and both locks remain mandatory.
    stop = time.monotonic()+360
    while not quiet():
        if time.monotonic()>=stop or not headroom():
            return 'deferred to scheduled work'
        time.sleep(10)
    require(verify_package(package)[2]==expected,'release changed')
    readonly('verify-readiness.py',work)
    if not headroom() or not quiet():
        return 'deferred before transaction'
    with pending.open('x') as stream:
        stream.write(str(work))
        stream.flush()
        os.fsync(stream.fileno())
    subprocess.run(['bash',package/'run-owned-forward.sh',work],cwd=work,env=env,check=True)
    readonly('verify-forward.py',work)
    result=json.loads((work/'VERIFIED-FORWARD.private.json').read_bytes())
    intent=json.loads((plan/'forward-intent.json').read_bytes())
    check_replay(intent, result, expected)
    pending.rename(work/'verified')
    return 'archived and replayed 64 completed references'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package',type=Path)
    parser.add_argument('state',type=Path)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    with (args.state/'maintenance.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        print(maintain(args.package,args.state,args.apply))
