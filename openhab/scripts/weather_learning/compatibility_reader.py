"""Run the pinned shared forecast reader inside the existing publisher job."""
from contextlib import contextmanager
from hashlib import sha256
import io
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile
from tempfile import TemporaryDirectory

from household_job_budget import AdmissionDeferred
from thermal_model.training_pressure_guard import run_training_worker
from weather_source_files import _read
from .compatibility_wire import MAX_BYTES
from .contracts import digest

MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_FILES = 2048


def unpack_reader(raw, destination):
    names = set()
    files = set()
    total = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as archive:
        members = []
        for member in archive:
            path = PurePosixPath(member.name)
            allowed = (path == PurePosixPath('openhab') or path.parts[:2] == ('openhab', 'scripts')
                       or path in (PurePosixPath('analytics'), PurePosixPath('analytics/src'))
                       or path.parts[:3] == ('analytics', 'src', 'earthship_energy'))
            if (len(members) >= MAX_FILES or not member.name or path.is_absolute()
                    or '..' in path.parts or path.as_posix() != member.name
                    or path in names
                    or not allowed
                    or not (member.isreg() or member.isdir())):
                raise ValueError('bounded shared reader source archive required')
            names.add(path)
            if member.isreg():
                files.add(path)
            total += member.size
            if total > MAX_ARCHIVE_BYTES:
                raise ValueError('bounded shared reader source archive required')
            members.append(member)
        entry = PurePosixPath('openhab/scripts/household_state_audit.py')
        analytics = PurePosixPath('analytics/src/earthship_energy/power_evidence.py')
        if entry not in files or analytics not in files:
            raise ValueError('exact shared reader entry point required')
        archive.extractall(destination, members=members, filter='data')
    return destination / entry


@contextmanager
def prepared_reader_offer(archive_path, *, archive_pin, store, journal, intent_sha256, guard):
    """Extract one pinned source package and produce a private one-use offer."""
    guard()
    archive_path = Path(archive_path)
    if not archive_path.is_absolute():
        raise ValueError('absolute shared reader package path required')
    raw = _read(archive_path, MAX_ARCHIVE_BYTES)
    if sha256(raw).hexdigest() != digest(archive_pin):
        raise ValueError('shared reader package identity differs')
    with TemporaryDirectory(prefix='earthship-shared-weather-') as directory:
        root = Path(directory)
        entry = unpack_reader(raw, root)
        del raw
        output = root/'offer.json'
        command = [sys.executable, '-B', '-P', str(entry), '--forecast-compatibility-wire',
            '--forecast-compatibility-output', str(output), '--forecast-compatibility-store', str(store),
            '--forecast-archive-journal', str(journal), '--forecast-archive-intent-sha256', digest(intent_sha256)]
        environment = {'PATH': '/usr/bin:/bin', 'PYTHONPATH': ':'.join(map(str, (entry.parent, root/'analytics/src'))),
                       'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}
        status, report = run_training_worker(command, check=guard, seconds=45, env=environment)
        if status == 75:
            raise AdmissionDeferred('shared compatibility reader resource admission deferred')
        if status:
            raise ValueError('shared compatibility reader refused')
        raw_offer = _read(output, MAX_BYTES)
        pin = sha256(raw_offer).hexdigest()
        if json.loads(report) != {'sha256': pin, 'bytes': len(raw_offer)}:
            raise ValueError('shared compatibility reader output changed')
        yield output, pin
