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
PAIRED_NAMESPACE_POLICY = 'paired-8g-48k-forecasts32k-outcomes16k-v1'
PAIRED_HEADROOM_POLICY = 'paired-16g-96k-forecasts64k-outcomes32k-v1'
FORECAST_READER_MAX_ENTRIES = 20000
_POLICIES = {LEGACY_POLICY: (10000, 2*1024**3), RECOVERY_POLICY: (20000, 4*1024**3),
             NAMESPACE_RECOVERY_POLICY: (32768, 8*1024**3),
             PAIRED_NAMESPACE_POLICY: (49152, 8*1024**3),
             PAIRED_HEADROOM_POLICY: (98304, 16*1024**3)}
# The two writers and all enumerating readers must select the same policy.
# The per-directory limits share one aggregate count, including directories.
_PAIRED_LIMITS = {PAIRED_NAMESPACE_POLICY: {'forecasts': 32768, 'outcomes': 16384},
                  PAIRED_HEADROOM_POLICY: {'forecasts': 65536, 'outcomes': 32768}}


def _selected_policy(policy):
    selected = os.environ.get(POLICY_ENV, LEGACY_POLICY) if policy is None else policy
    if type(selected) is not str or selected not in _POLICIES:
        raise ValueError('explicit known calibrated archive policy required')
    return selected


def archive_limits(policy=None):
    return _POLICIES[_selected_policy(policy)]


def forecast_entry_limit(policy=None):
    selected = _selected_policy(policy)
    if selected in _PAIRED_LIMITS:
        return _PAIRED_LIMITS[selected]['forecasts']
    return FORECAST_READER_MAX_ENTRIES if selected == NAMESPACE_RECOVERY_POLICY else 10000


def reader_entry_limit(bucket, policy=None):
    # Readers must still open existing 20k inventories during a writer rollback.
    selected = _selected_policy(policy)
    if bucket == 'forecasts':
        return max(FORECAST_READER_MAX_ENTRIES, forecast_entry_limit(selected))
    if bucket == 'outcomes' and selected in _PAIRED_LIMITS:
        return _PAIRED_LIMITS[selected]['outcomes']
    return 10000


def capacity(state, additional, *, guard, policy=None, write_buckets=None, reserve_entries=4):
    selected = _selected_policy(policy)
    maximum_entries, maximum_bytes = _POLICIES[selected]
    forecast_entries = forecast_entry_limit(selected)
    if type(reserve_entries) is not int or not 1 <= reserve_entries <= maximum_entries:
        raise ValueError('bounded household entry reservation required')
    # Default callers still reserve in every bucket. A caller with an exact
    # write set must not consume another reader namespace's reserved entries.
    # Existing entries in every namespace are still counted and validated.
    if write_buckets is not None and (type(write_buckets) is not tuple or not write_buckets
            or any(type(name) is not str or name not in ('forecasts','packages','owners','outcomes') for name in write_buckets)
            or len(set(write_buckets)) != len(write_buckets)):
        raise ValueError('explicit bounded household write buckets required')
    count=0;used=0;pending=[(Path(state),0)]
    while pending:
        root,depth=pending.pop()
        bucket_count=0
        directory_entries = forecast_entries if root.name == 'forecasts' else reader_entry_limit(root.name, selected)
        bucket_reserve = reserve_entries if write_buckets is None or root.name in write_buckets else 0
        if depth and bucket_reserve > directory_entries:
            raise ValueError('original household capacity exhausted')
        if root.resolve()!=root:raise ValueError('resolved original household namespace required')
        with os.scandir(root) as entries:
            for entry in entries:
                count+=1
                if count+reserve_entries>maximum_entries:raise ValueError('original household capacity exhausted')
                bucket_count+=1
                if depth and bucket_count+bucket_reserve>directory_entries:raise ValueError('original household capacity exhausted')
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
