from hashlib import sha256

import pytest

from weather_learning.contracts import canonical
from weather_learning.correction_replay_runtime import retained_replay_runtime

DEPLOYMENT = 'a' * 64
RUNTIME = 'b' * 64


@pytest.fixture
def bundle(tmp_path):
    # Test mutations leave the pytest-owned parent writable for cleanup.
    site = tmp_path / 'site'
    site.mkdir()
    files = {'python': b'archived interpreter', 'site/numerics.py': b'x = 1'}
    for name, value in files.items():
        path = tmp_path / name
        path.write_bytes(value)
        path.chmod(0o500 if name == 'python' else 0o400)
    raw = canonical(dict(schema='earthship-correction-replay-runtime/v1',
        deployments=[DEPLOYMENT], runtime_sha256=RUNTIME,
        files={name: dict(bytes=len(value), sha256=sha256(value).hexdigest())
               for name, value in files.items()}))
    manifest = tmp_path / 'runtime.json'
    manifest.write_bytes(raw)
    manifest.chmod(0o400)
    site.chmod(0o500)
    tmp_path.chmod(0o500)
    yield tmp_path, sha256(raw).hexdigest()
    tmp_path.chmod(0o700)
    site.chmod(0o700)


def select(bundle, *, deployment=DEPLOYMENT, runtime=RUNTIME):
    return retained_replay_runtime(*bundle, deployment=deployment, runtime=runtime, guard=lambda: None)


def test_exact_identity_dispatch_and_post_read_custody(bundle):
    root, _ = bundle
    binary, site, verify = select(bundle)
    assert (binary, site) == (root / 'python', root / 'site')
    assert select(bundle, deployment='c' * 64) is None
    assert select(bundle, runtime='c' * 64) is None
    verify()
    path = site / 'numerics.py'
    path.chmod(0o600)
    with pytest.raises(ValueError, match='changed during replay'):
        verify()


def test_reject_changed_or_unlisted_dependency(bundle):
    root, _ = bundle
    site = root / 'site'
    path = site / 'numerics.py'
    path.chmod(0o600)
    path.write_bytes(b'x = 2')
    path.chmod(0o400)
    with pytest.raises(ValueError, match='runtime file changed'):
        select(bundle)
    path.chmod(0o600)
    path.write_bytes(b'x = 1')
    path.chmod(0o400)
    site.chmod(0o700)
    (site / 'numerics.so').symlink_to(path)
    site.chmod(0o500)
    with pytest.raises(ValueError, match='unexpected retained'):
        select(bundle)


def test_reject_unpinned_manifest(bundle):
    root, _ = bundle
    with pytest.raises(ValueError, match='manifest changed'):
        select((root, 'c' * 64))
