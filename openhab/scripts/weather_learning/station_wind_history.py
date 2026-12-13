"""Bounded read-only JDBC acquisition of original station-quality history."""
import gzip
import hashlib
import io
import json
import os
from contextlib import contextmanager
from datetime import timedelta
from time import monotonic

from .evidence import utc
from .station_wind import CARRY, ITEM


@contextmanager
def station_snapshot_rows(connection_factory, *, start, seconds=10):
    """Own a short, repeatable-read snapshot and release it even on partial consumption."""
    start = utc(start)
    if start != start.replace(minute=0, second=0, microsecond=0) or not 0 < seconds <= 10:
        raise ValueError('complete UTC station hour and bounded read time required')
    deadline = monotonic() + seconds

    def check():
        if monotonic() >= deadline:
            raise TimeoutError('station history read deadline reached')

    db = connection_factory()
    try:
        db.set_session(readonly=True, autocommit=False, isolation_level='REPEATABLE READ')
        with db.cursor() as setup:
            setup.execute("SET LOCAL TIME ZONE 'UTC'")
            setup.execute("SET LOCAL lock_timeout='500ms'")
            setup.execute("SET LOCAL statement_timeout='2000ms'")
            setup.execute("SET LOCAL idle_in_transaction_session_timeout='5000ms'")
            setup.execute('SELECT itemid FROM public.items WHERE itemname=%s LIMIT 2', (ITEM,))
            matches = setup.fetchall()
        if len(matches) != 1 or type(matches[0][0]) is not int or not 0 <= matches[0][0] <= 2147483647:
            raise ValueError('unique station JDBC Item required')
        table = f'public.item{matches[0][0]:04d}'
        with db.cursor(name='station_wind_rows') as source:
            source.itersize = 32
            check()
            source.execute(f'SELECT time, CASE WHEN octet_length(value)<=65536 THEN value END FROM {table} '
                           'WHERE time >= %s AND time < %s ORDER BY time LIMIT 8193',
                           (start - CARRY, start + timedelta(hours=1)))

            def bounded_rows():
                size = 0
                for count, (stored, raw) in enumerate(source, 1):
                    check()
                    if count > 8192 or not isinstance(raw, str):
                        raise ValueError('station source row bound or value differs')
                    size += len(raw.encode())
                    if size > 64 * 1024**2:
                        raise ValueError('station source byte bound exceeded')
                    yield utc(stored).isoformat(), raw
                check()

            yield bounded_rows()
    finally:
        db.close()


def archived_station_hour(folder, entry):
    """Recompute the versioned observation from an acquired, pinned private archive."""
    from household_observation import _private_file
    from .contracts import instant
    from .station_wind import station_wind_hour

    start = instant(entry['start'])
    acquired = instant(entry['acquired_until'])
    name = start.strftime('%Y%m%dT%HZ') + '.jsonl.gz'
    if (entry['file'] != name or entry['original_item'] != ITEM or entry['unit'] != 'mph'
            or not start + timedelta(hours=1) <= instant(entry['acquired_from']) <= acquired):
        raise ValueError('station archive source or acquisition clocks differ')
    packed, _ = _private_file(folder / name, 4 * 1024**2)
    pin = hashlib.sha256(packed).hexdigest()
    if pin != entry['compressed_sha256'] or len(packed) != entry['compressed_bytes']:
        raise ValueError('station archive differs')

    with gzip.GzipFile(fileobj=io.BytesIO(packed)) as source:
        def rows():
            expanded = 0
            while line := source.readline(131073):
                expanded += len(line)
                if len(line) > 131072 or expanded > 64 * 1024**2:
                    raise ValueError('station archive expanded byte bound exceeded')
                yield json.loads(line)
            if expanded != entry['expanded_bytes']:
                raise ValueError('station archive expanded size differs')

        result = station_wind_hour(rows(), start=start, acquired_at=acquired)
    if result['source_rows_sha256'] != entry['original_rows_sha256'] or result['source_rows'] != entry['rows']['jdbc_rows']:
        raise ValueError('station archive row inventory differs')
    return dict(result, source_archive_sha256=pin, acquisition_started_at=entry['acquired_from'])


def acquire_station_hour(folder, start, *, connection_factory, clock):
    """Write one eligible original to a fresh private staging directory and replay it."""
    from household.state_storage import require_private_directory

    require_private_directory(folder)
    start = utc(start)
    begun = utc(clock())
    end = start + timedelta(hours=1)
    if start != start.replace(minute=0, second=0, microsecond=0) or not end <= begun <= end + timedelta(days=7):
        raise ValueError('eligible complete UTC station wind hour required')
    archive = folder / (start.strftime('%Y%m%dT%HZ') + '.jsonl.gz')
    size = count = 0
    rows_hash = hashlib.sha256()
    with archive.open('xb') as file:
        os.fchmod(file.fileno(), 0o600)
        with gzip.GzipFile(filename='', fileobj=file, mode='wb', compresslevel=1, mtime=0) as packed:
            with station_snapshot_rows(connection_factory, start=start) as rows:
                for stamp, raw in rows:
                    line = json.dumps([stamp, raw], ensure_ascii=False, separators=(',', ':')).encode() + b'\n'
                    size += len(line)
                    if len(line) > 131072 or size > 64 * 1024**2 or file.tell() >= 4 * 1024**2:
                        raise ValueError('station archive byte bound exceeded')
                    packed.write(line)
                    count += 1
                    rows_hash.update(json.dumps([stamp, hashlib.sha256(raw.encode()).hexdigest()]).encode() + b'\n')
        file.flush()
        os.fsync(file.fileno())
    finished = utc(clock())
    if not begun <= finished <= end + timedelta(days=7) or archive.stat().st_size > 4 * 1024**2:
        raise ValueError('station acquisition clock or compressed size outside bounds')
    with archive.open('rb') as file:
        pin = hashlib.file_digest(file, 'sha256').hexdigest()
    entry = dict(start=start.isoformat(), file=archive.name, original_item=ITEM, unit='mph',
                 acquired_from=begun.isoformat(), acquired_until=finished.isoformat(), compressed_sha256=pin,
                 compressed_bytes=archive.stat().st_size, expanded_bytes=size, original_rows_sha256=rows_hash.hexdigest(),
                 rows=dict(jdbc_rows=count))
    return entry, archived_station_hour(folder, entry)
