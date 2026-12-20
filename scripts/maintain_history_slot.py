"""Optional, one-generation history maintenance through the household launcher."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def checked(path, digest):
    with path.open('rb') as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576 or sha256(raw).hexdigest() != digest:
        raise ValueError('maintenance input changed')
    return raw


def package(root, digest):
    manifest = json.loads(checked(root/'inputs.json', digest))
    for name, pin in manifest.items():
        checked(root/name, pin)
    return json.loads(checked(root/'binding.json', manifest['binding.json']))


def launch(root, digest, *, apply, wait):
    binding = package(root, digest)
    sys.path.insert(0, str(root))
    from maintain_multiday_schedule import headroom, quiet
    stop = time.monotonic() + wait
    while True:
        if not headroom():
            return 'deferred for learner or pressure'
        if quiet():
            break
        if time.monotonic() >= stop:
            return 'deferred for production'
        time.sleep(5)
    package(root, digest)
    python = binding['python']
    sources = Path(binding['sources'])
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1',
               PYTHONPATH=os.pathsep.join([str(root), str(sources), binding['analytics']]))
    command = [python, '-B', '-P', str(sources/'household_job_run.py'), '--minimum-mib', '256',
               '--preferred-mib', '384', '--tasks', '32', '--seconds', '75', '--',
               '/usr/bin/bwrap', '--ro-bind', '/', '/']
    if apply:
        for name in ('catalog', 'journal'):
            path = binding[name]
            command.extend(['--bind', path, path])
    command.extend(['--dev', '/dev', '--proc', '/proc', '--unshare-net', '--die-with-parent',
                    '--chdir', str(root), python, '-B', '-P', str(root/'maintain_history_slot.py'),
                    digest, '--worker'])
    if apply:
        command.append('--apply')
    result = subprocess.run(command, env=env, timeout=105)
    if result.returncode == 75:
        return 'deferred by household admission'
    result.check_returncode()
    return 'checked'


def run(root, digest, *, apply):
    binding = package(root, digest)
    from household_history_maintenance import installed_check
    from household_cycle_pressure import PublicationHeadroom
    from maintain_multiday_schedule import headroom, quiet
    if not os.statvfs(root).f_flag & os.ST_RDONLY:
        raise ValueError('isolated operator required')
    return installed_check(binding, guard=PublicationHeadroom().check,
                           quiet=lambda: quiet() and headroom(), apply=apply)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('digest')
    p.add_argument('--worker', action='store_true')
    p.add_argument('--apply', action='store_true')
    p.add_argument('--wait', type=int, choices=range(0, 361), default=0, metavar='SECONDS')
    args = p.parse_args()
    os.umask(0o077)
    base = Path(__file__).resolve().parent
    if args.worker:
        print(json.dumps(run(base, args.digest, apply=args.apply)))
    else:
        print(launch(base, args.digest, apply=args.apply, wait=args.wait))
