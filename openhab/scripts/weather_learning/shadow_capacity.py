"""Bounded read-only census for the WeatherNext shadow write quota."""
from datetime import datetime, timezone
from pathlib import Path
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
    observed_at = datetime.now(timezone.utc).isoformat()
    deadline = time.monotonic() + CENSUS_SECONDS
    paths = [root / bucket for bucket in BUCKETS]
    summary = dict(observed_at=observed_at, quota_files=MAX_FILES,
                   quota_bytes=MAX_BYTES, minimum_free_bytes=MIN_FREE_BYTES)
    visited = 0

    def check():
        guard()
        if visited > 2 * MAX_FILES or time.monotonic() >= deadline:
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
                remaining_files=MAX_FILES - files, remaining_bytes=MAX_BYTES - size,
                filesystem_free_bytes=free, filesystem_above_reserve_bytes=free - MIN_FREE_BYTES)
