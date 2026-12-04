"""Verify the optional retained execution bundle for native correction replay."""
import os
import stat
from hashlib import sha256
from pathlib import Path

from household.codec import loads
from weather_source_files import _read

from .contracts import digest

MAX_FILES = 4096
MAX_BYTES = 224 * 1024**2
MAX_FILE = 64 * 1024**2


def retained_replay_runtime(root, pin, *, deployment, runtime, guard):
    """Return the executable and import root only for an exact archived selection."""
    root = Path(root)
    descriptor = root / 'runtime.json'
    raw = _read(descriptor, 1024**2, source=True)
    if sha256(raw).hexdigest() != digest(pin):
        raise ValueError('retained correction runtime manifest changed')
    manifest = loads(raw)
    if (not isinstance(manifest, dict)
            or set(manifest) != {'schema', 'deployments', 'runtime_sha256', 'files'}
            or manifest['schema'] != 'earthship-correction-replay-runtime/v1'):
        raise ValueError('closed retained correction runtime manifest required')
    digest(manifest['runtime_sha256'])
    deployments = manifest['deployments']
    if (not isinstance(deployments, list) or not 1 <= len(deployments) <= 16
            or deployments != sorted({digest(value) for value in deployments})):
        raise ValueError('bounded retained correction deployments required')
    if runtime != manifest['runtime_sha256'] or deployment not in deployments:
        return None

    files = manifest['files']
    if not isinstance(files, dict) or not 2 <= len(files) <= MAX_FILES:
        raise ValueError('bounded retained correction runtime files required')
    expected = {'runtime.json': (len(raw), pin)}
    for name, entry in files.items():
        path = Path(name)
        if ((name != 'python' and (path.parts[:1] != ('site',) or len(path.parts) < 2))
                or path.as_posix() != name or '..' in path.parts or len(name) > 240
                or not isinstance(entry, dict) or set(entry) != {'bytes', 'sha256'}
                or type(entry['bytes']) is not int or not 0 <= entry['bytes'] <= MAX_FILE):
            raise ValueError('invalid retained correction runtime file')
        expected[name] = entry['bytes'], digest(entry['sha256'])
    if 'python' not in files or sum(size for size, _ in expected.values()) > MAX_BYTES:
        raise ValueError('retained correction runtime byte limit exceeded')

    directories = {parent.as_posix() for name in expected for parent in Path(name).parents}
    pending = [root]
    signatures = {}
    while pending:
        guard()
        folder = pending.pop()
        info = folder.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o277):
            raise ValueError('retained correction runtime directory is writable or foreign')
        signatures[folder] = signature(info)
        with os.scandir(folder) as contents:
            for item in contents:
                guard()
                path = Path(item.path)
                name = path.relative_to(root).as_posix()
                info = item.stat(follow_symlinks=False)
                if name in directories and stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                    continue
                if (name not in expected or not stat.S_ISREG(info.st_mode)
                        or info.st_uid != os.getuid() or info.st_nlink != 1
                        or info.st_mode & 0o277 or (name == 'python' and not info.st_mode & 0o100)):
                    raise ValueError('unexpected retained correction runtime file')
                size, checksum = expected.pop(name)
                if info.st_size != size or sha256(_read(path, size, source=True)).hexdigest() != checksum:
                    raise ValueError('retained correction runtime file changed')
                signatures[path] = signature(info)
    if expected:
        raise ValueError('missing retained correction runtime file')

    def verify_unchanged():
        for path, expected_signature in signatures.items():
            guard()
            if signature(path.lstat()) != expected_signature:
                raise ValueError('retained correction runtime changed during replay')

    verify_unchanged()
    return root / 'python', root / 'site', verify_unchanged


def signature(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns
