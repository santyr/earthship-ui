"""Existing calibrated-archive admission with an explicit recovery selection.

This checks metadata and free disk only. It never removes originals, changes
models, increases compute budgets, acquires observations or publishes forecasts.
"""
from pathlib import Path
import os, stat, shutil

POLICY_ENV = 'EARTHSHIP_CALIBRATED_ARCHIVE_POLICY'
LEGACY_POLICY = 'legacy-v1'
RECOVERY_POLICY = 'expanded-4g-20k-20261107-v1'
NAMESPACE_RECOVERY_POLICY = 'expanded-8g-32k-forecast20k-20261114-v1'
FORECAST_READER_MAX_ENTRIES = 20000
_POLICIES = {LEGACY_POLICY: (10000, 2*1024**3), RECOVERY_POLICY: (20000, 4*1024**3),
             NAMESPACE_RECOVERY_POLICY: (32768, 8*1024**3)}


def archive_limits(policy=None):
    selected = os.environ.get(POLICY_ENV, LEGACY_POLICY) if policy is None else policy
    if type(selected) is not str or selected not in _POLICIES:
        raise ValueError('explicit known calibrated archive policy required')
    return _POLICIES[selected]


def capacity(state, additional, *, guard, policy=None):
    maximum_entries, maximum_bytes = archive_limits(policy)
    selected = os.environ.get(POLICY_ENV, LEGACY_POLICY) if policy is None else policy
    forecast_entries = FORECAST_READER_MAX_ENTRIES if selected == NAMESPACE_RECOVERY_POLICY else 10000
    count=0;used=0;pending=[(Path(state),0)]
    while pending:
        root,depth=pending.pop()
        bucket_count=0
        if root.resolve()!=root:raise ValueError('resolved original household namespace required')
        with os.scandir(root) as entries:
            for entry in entries:
                count+=1
                if count+4>maximum_entries:raise ValueError('original household capacity exhausted')
                bucket_count+=1
                # Wider forecast admission requires the coherently qualified
                # emission/confirmation/candidate readers. Other buckets stay10k.
                directory_entries = forecast_entries if root.name == 'forecasts' else 10000
                if depth and bucket_count+4>directory_entries:raise ValueError('original household capacity exhausted')
                if count%100==0:guard()
                info=entry.stat(follow_symlinks=False)
                if info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)&0o077:raise ValueError('private owned household namespace required')
                if stat.S_ISDIR(info.st_mode):
                    if depth!=0 or entry.name not in ('forecasts','packages','owners','outcomes'):raise ValueError('bounded household capacity directories required')
                    pending.append((Path(entry.path),depth+1))
                elif stat.S_ISREG(info.st_mode) and info.st_nlink==1:used+=info.st_size
                else:raise ValueError('regular original household capacity files required')
                if used+additional>maximum_bytes:raise ValueError('original household capacity exhausted')
    if shutil.disk_usage(state).free<additional+32*1024**2:raise ValueError('household publication disk reserve exhausted')
    guard()
