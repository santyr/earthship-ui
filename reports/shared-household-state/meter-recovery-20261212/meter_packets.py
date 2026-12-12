"""Private, bounded late observations for fixed retained target times."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from time import monotonic
import os

from household.codec import canonical, loads
from household.state_fields import clock
from household.state_storage import read_private_file, _write_new, require_private_directory
from household_ac_load_window import capture_hour, account_hour, MAX_BYTES
from household_battery_source import fetch_endpoint
from household.battery_outcomes import build_endpoint_source

LIMIT = MAX_BYTES + 32768
HOUR = timedelta(hours=1)
GRACE = timedelta(minutes=5)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def now():
    return datetime.now(timezone.utc)


def missing_targets(coverage, historical):
    check(historical['coverage'] == sha256(coverage).hexdigest()
          and historical['execution_authorized'] is False
          and historical['counts']['inspected'] == 3707 and historical['hits'] == [],
          'dated negative search required')
    original = loads(coverage)
    check(original['measurements_acquired'] is False and original['automatic_actuation'] is False
          and original['operational_selection_changed'] is False, 'non-operational report required')
    targets = sorted(clock(k) for k,v in original['targets'].items() if v == [None, None])
    check(len(targets) == len(set(targets)) == 33 and all(
        t.minute == 0 and t.second == 15 and t.microsecond == 0 and
        t.date().isoformat() in ('2026-12-10','2026-12-11') and t+GRACE <= clock(original['at'])
        for t in targets), 'exact dated missing clocks required')
    return targets


def validate(pair, target, assessed):
    check(set(pair) == {'hour', 'endpoint'} and len(canonical(pair)) <= LIMIT, 'bounded packet pair required')
    account = account_hour(pair['hour'], assessed_at=assessed, start=target-HOUR, end=target)
    p = pair['endpoint']
    expected = build_endpoint_source(rows=[(clock(at), raw) for at,raw in p['rows']],
        target_at=target, requested_at=clock(p['requested_at']), received_at=clock(p['received_at']),
        item_id=p['item_id'])
    check(canonical(p) == canonical(expected) and clock(p['received_at']) <= assessed,
          'wrong battery clock or endpoint')
    return account


def path_for(folder, target):
    return folder / (target.strftime('%Y%m%dT%H%M%SZ')+'.private.json')


def collect(target, *, connect, remaining, current=now):
    check(current() >= target+GRACE, 'immature meter query')
    hour = capture_hour(connect=connect,start=target-HOUR,end=target,clock=current,remaining=remaining)
    remaining()
    endpoint = fetch_endpoint(lambda:connect(remaining=remaining),target_at=target,remaining=remaining,clock=current)
    return dict(hour=hour, endpoint=endpoint)


def retain(folder, target, *, acquire, guard):
    require_private_directory(folder)
    guard()
    path = path_for(folder, target)
    try:
        raw = read_private_file(path,LIMIT)[0]
    except FileNotFoundError:
        pair = acquire(target)
        validate(pair, target, now())
        raw = canonical(pair)
        guard()
        _write_new(path, raw)
    guard()
    check(read_private_file(path,LIMIT)[0] == raw, 'meter packet changed')
    pair = loads(raw)
    result = validate(pair, target, now())
    return dict(target=target.isoformat(), digest=sha256(raw).hexdigest(),
                hour_rows=len(pair['hour']['rows']), endpoint_rows=len(pair['endpoint']['rows']),
                accounted=result['status']=='accounted', coverage=result['coverage'])


def main():
    from household_capture import _connection
    from household_cycle_pressure import PublicationHeadroom
    root=Path.cwd()
    owner=Path.home()/'.local/state/household-intel/calibrated-energy'
    check(os.statvfs(owner).f_flag & os.ST_RDONLY, 'read-only original owner required')
    folder=root/'meter-recovery'/'private'
    require_private_directory(folder)
    check(not (folder/'index.json').exists(),'already assessed')
    reused=loads(read_private_file(folder/'reused.json',1<<20)[0])['rows']
    guard=PublicationHeadroom().check
    coverage=read_private_file(root/'revision-audit/coverage-20261212T183704.private.json',1<<20)[0]
    historical=loads(read_private_file(root/'historical-packets/result.private.json',1<<20)[0])
    targets=missing_targets(coverage,historical)
    for row in reused:
        target=clock(row['target'])
        check(target in targets and sha256(read_private_file(path_for(folder,target),LIMIT)[0]).hexdigest()==row['digest'],'reused source changed')
    start=monotonic()
    def remaining():
        guard()
        left=30-(monotonic()-start)
        if left<1:
            raise TimeoutError('meter evidence window ended')
        return min(12.,left)
    connect=_connection(str(Path.home()/'.config/hex/energy-power-reader.jdbc'),'energy_power_reader')
    def acquire(target):
        if remaining()<6:
            raise TimeoutError('yield before next original clock')
        return collect(target,connect=connect,remaining=remaining)
    rows=[]
    for target in targets:
        rows.append(retain(folder,target,acquire=acquire,guard=guard))
    result=dict(rows=rows, coverage=historical['coverage'], checked_at=now().isoformat(),
                production_writes=False, automatic_actuation=False)
    guard()
    _write_new(folder/'index.json',canonical(result))
    print('paired',len(rows),'accounted',sum(row['accounted'] for row in rows),
          'nonempty endpoints',sum(bool(row['endpoint_rows']) for row in rows),
          'elapsed',round(monotonic()-start,3))


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('Stopped:',type(exc).__name__,flush=True)
        raise SystemExit(1) from None
