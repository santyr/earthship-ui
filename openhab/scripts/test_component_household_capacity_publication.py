"""Forecast writes preserve namespace and aggregate archive limits."""
import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest


def namespace(monkeypatch, root, forecasts, others, total_bytes=0, second="outcomes"):
    import component_household_capacity as module

    class Entries:
        def __init__(self, path):
            self.path = Path(path)

        def __enter__(self):
            if self.path == root:
                names = ("forecasts", second)
                mode = stat.S_IFDIR | 0o700
            else:
                names = map(str, range(forecasts if self.path.name == "forecasts" else others))
                mode = stat.S_IFREG | 0o600
            for name in names:
                size = total_bytes if name == "0" and self.path.name == "forecasts" else 0
                info = SimpleNamespace(st_uid=os.getuid(), st_mode=mode, st_nlink=1, st_size=size)
                yield SimpleNamespace(name=name, path=str(self.path/name),
                                      stat=lambda follow_symlinks=False, info=info: info)

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(module.os, "scandir", Entries)
    monkeypatch.setattr(module.shutil, "disk_usage", lambda path: SimpleNamespace(free=10*1024**3))
    return module


@pytest.mark.parametrize("count", [9997, 10000])
def test_default_refuses_but_forecast_can_publish(tmp_path, monkeypatch, count):
    module = namespace(monkeypatch, tmp_path, 19996, count)
    options = dict(policy=module.NAMESPACE_RECOVERY_POLICY, guard=lambda: None)
    with pytest.raises(ValueError, match="capacity exhausted"):
        module.capacity(tmp_path, 1, **options)
    for buckets in [('forecasts',), ('forecasts', 'packages')]:
        module.capacity(tmp_path, 1, write_buckets=buckets, **options)


@pytest.mark.parametrize("bucket,count,forecasts,size", [
    ("outcomes", 10001, 1, 0),
    ("outcomes", 1, 19997, 0),
    ("packages", 9997, 1, 0),
    ("outcomes", 1, 1, 8*1024**3),
])
def test_archive_limits_still_apply(tmp_path, monkeypatch, bucket, count, forecasts, size):
    module = namespace(monkeypatch, tmp_path, forecasts, count, size, bucket)
    with pytest.raises(ValueError, match="capacity exhausted"):
        module.capacity(tmp_path, 1, write_buckets=('forecasts', 'packages'),
                        policy=module.NAMESPACE_RECOVERY_POLICY, guard=lambda: None)
