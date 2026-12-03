"""Bounded read-only census for the WeatherNext shadow write quota."""
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple
import os
import shutil
import stat
import time


BUCKETS = (
    'issues', 'models', 'weather-outcomes', 'capability-issues', 'refresh-issues',
    'marginal-models', 'marginal-issues', 'marginal-emissions', 'scenario-reports',
    'rain-issues', 'rain-emissions', 'rain-producers', 'rain-acquisitions',
    'production-models', 'production-admissions', 'production-issues',
    'production-emissions', 'production-views',
)
MAX_FILES = 10_000
MAX_BYTES = 2 * 1024**3
MIN_FREE_BYTES = 32 * 1024**2
CENSUS_SECONDS = 1.0
CAPACITY_PROFILE = 'EARTHSHIP_SHADOW_CAPACITY_PROFILE'
CAPACITY_ROOT = 'EARTHSHIP_SHADOW_CAPACITY_ROOT'
EXPANDED_PROFILE = 'weather-replay-28d-v1'
PRIORITY_PROFILE = 'weather-replay-28d-v2'


class ArchiveCapacity(NamedTuple):
    files: int
    bytes: int
    optional_bytes: int
    priority_files: int
    priority_bytes: int


EXPANDED_CAPACITY = ArchiveCapacity(
    files=65_536, bytes=5 * 1024**3, optional_bytes=2 * 1024**3,
    priority_files=6_144, priority_bytes=1024**3,
)
PRIORITY_CAPACITY = EXPANDED_CAPACITY._replace(priority_files=8_192)


def expanded_capacity(root):
    """Select the planned bounds only for the explicitly named archive owner."""
    profile = os.environ.get(CAPACITY_PROFILE)
    selected = os.environ.get(CAPACITY_ROOT)
    if profile is None and selected is None:
        return None
    capacity = {EXPANDED_PROFILE: EXPANDED_CAPACITY, PRIORITY_PROFILE: PRIORITY_CAPACITY}.get(profile)
    if capacity is None or not selected:
        raise ValueError('explicit known shadow capacity profile and owner required')
    owner = Path(selected)
    if not owner.is_absolute() or str(owner) != selected or owner.resolve() != owner:
        raise ValueError('literal shadow capacity owner required')
    return capacity if Path(root) == owner else None


class ShadowCapacityRefusal(ValueError):
    """Evidence from the writer's admission check, including partial scans."""

    def __init__(self, message, resource, **evidence):
        super().__init__(message)
        self.diagnostic = dict(resource=resource, **evidence)


def _signature(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError('shadow archive directory required')
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_ctime_ns


class _ScanLimit(Exception):
    pass


def observe_shadow_capacity(root, *, guard):
    """Count committed quota objects and reject a changing or partial sample."""
    root = Path(root)
    profile = expanded_capacity(root)
    max_files, max_bytes = (MAX_FILES, MAX_BYTES) if profile is None else (profile.files, profile.bytes)
    observed_at = datetime.now(timezone.utc).isoformat()
    deadline = time.monotonic() + CENSUS_SECONDS
    paths = [root / bucket for bucket in BUCKETS]
    summary = dict(observed_at=observed_at, quota_files=max_files,
                   quota_bytes=max_bytes, minimum_free_bytes=MIN_FREE_BYTES)
    visited = 0

    def check():
        guard()
        if visited > 2 * max_files or time.monotonic() >= deadline:
            raise _ScanLimit()

    try:
        check()
        root_signature = _signature(root)
        if root_signature is None:
            raise ValueError('shadow archive root missing')
        before = [_signature(path) for path in paths]
        buckets = {}
        for path, signature in zip(paths, before):
            files = size = 0
            if signature is not None:
                with os.scandir(path) as entries:
                    for entry in entries:
                        visited += 1
                        check()
                        if entry.name.endswith('.json'):
                            info = entry.stat(follow_symlinks=False)
                            if not stat.S_ISREG(info.st_mode):
                                raise ValueError('regular shadow archive object required')
                            files += 1
                            size += info.st_size
            buckets[path.name] = dict(files=files, bytes=size)
        free = shutil.disk_usage(root).free
        check()
        if _signature(root) != root_signature or [_signature(path) for path in paths] != before:
            return dict(summary, status='busy', reason='archive_membership_changed')
    except _ScanLimit:
        return dict(summary, status='unavailable', reason='census_budget')
    except TimeoutError:
        raise
    except FileNotFoundError:
        return dict(summary, status='busy', reason='archive_membership_changed')
    except (OSError, ValueError):
        return dict(summary, status='unavailable', reason='archive_unreadable')
    files = sum(bucket['files'] for bucket in buckets.values())
    size = sum(bucket['bytes'] for bucket in buckets.values())
    return dict(summary, status='available', files=files, bytes=size, buckets=buckets,
                remaining_files=max_files - files, remaining_bytes=max_bytes - size,
                filesystem_free_bytes=free, filesystem_above_reserve_bytes=free - MIN_FREE_BYTES)
