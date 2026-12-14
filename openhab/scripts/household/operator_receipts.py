"""Bounded, private first captures of the server's operator-only journal."""
from base64 import b64decode, b64encode
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from shutil import disk_usage

from .action_history import _prepare_operator_journal, import_operator_journal
from .codec import canonical, identity, loads
from .state_fields import clock
from .state_history import HISTORY_DISK_RESERVE_BYTES, _ledger_lock
from .state_history_catalog import _replace
from .state_storage import entries, read_private_file, require_private_directory


SCHEMA = 'earthship-operator-journal-capture/v1'
MAX_SOURCE = 262144  # The advice server's readOptional bound.
MAX_RECEIPT = 4 * ((MAX_SOURCE + 2) // 3) + 1024
MAX_ROWS = 128


def _extend(raw, at, previous, clocks, guard):
    if not 0 < len(raw) <= MAX_SOURCE or len(at) > 64:
        raise ValueError('bounded journal and capture timestamp required')
    journal = loads(raw)
    rows = journal.get('events')
    if not isinstance(rows, list) or len(rows) > MAX_ROWS or rows[:len(previous)] != previous:
        raise ValueError('journal lost or changed a retained response')
    candidate = clocks.copy()
    for row in rows[len(previous):]:
        if not isinstance(row, dict) or not isinstance(row.get('event_id'), str):
            raise ValueError('operator response ID required')
        candidate.setdefault(row['event_id'], at)
    _prepare_operator_journal(journal, identity(journal), candidate, guard)
    return journal, candidate


def _chain(root, expected, guard):
    guard()
    previous, clocks, head, last_time, journal = [], {}, None, None, None
    files = sorted(p for p in entries(root, maximum=MAX_ROWS+1) if p.name != 'ledger.lock')
    if len(files) > MAX_ROWS:
        raise ValueError('too many journal receipts')
    for number, file in enumerate(files, 1):
        guard()
        raw, _ = read_private_file(file, MAX_RECEIPT)
        digest = sha256(raw).hexdigest()
        receipt = loads(raw)
        if (file.name != f'{number:03d}-{digest}.json' or canonical(receipt) != raw
                or set(receipt) != {'schema','previous','captured_at','body'}
                or receipt['schema'] != SCHEMA or receipt['previous'] != head
                or not isinstance(receipt['body'], str)):
            raise ValueError('operator capture chain differs')
        at = receipt['captured_at']
        instant = clock(at)
        if last_time is not None and instant < last_time:
            raise ValueError('operator capture time regressed')
        journal, clocks = _extend(b64decode(receipt['body'],validate=True), at, previous, clocks, guard)
        if len(journal['events']) <= len(previous):
            raise ValueError('capture must include a new operator response')
        previous, last_time, head = journal['events'], instant, digest
    if head != expected:
        raise ValueError('operator capture head changed')
    return journal, clocks, len(files), last_time


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def capture(owner, receipts, *, expected, guard, now=_utc_now):
    """Capture one stable private file. The owner must pin the returned digest."""
    owner, receipts = Path(owner), Path(receipts)
    require_private_directory(owner)
    require_private_directory(receipts)
    if owner.resolve() == receipts.resolve():
        raise ValueError('distinct receipt directory required')
    guard()
    with _ledger_lock(receipts, exclusive=True, writable=True):
        prior, clocks, count, last = _chain(receipts, expected, guard)
        previous = prior['events'] if prior is not None else []
        raw, _ = read_private_file(owner/'advice-feedback.json', MAX_SOURCE)
        at = now()
        instant = clock(at)
        if last is not None and instant < last:
            raise ValueError('operator capture time regressed')
        journal, _ = _extend(raw, at, previous, clocks, guard)
        if len(journal['events']) == len(previous):
            return expected
        data = canonical(dict(schema=SCHEMA, previous=expected, captured_at=at,
                              body=b64encode(raw).decode('ascii')))
        if len(data) > MAX_RECEIPT or disk_usage(receipts).free < HISTORY_DISK_RESERVE_BYTES + len(data):
            raise ValueError('insufficient private receipt capacity')
        digest = sha256(data).hexdigest()
        path = receipts/f'{count+1:03d}-{digest}.json'

        def before_publish():
            guard()
            if path.exists() or path.is_symlink():
                raise ValueError('receipt already exists')

        _replace(path, data, before_publish)
        return digest


def audit(receipts, *, expected, guard):
    """Verify a pinned head offline without exposing operator responses."""
    root = Path(receipts)
    require_private_directory(root)
    with _ledger_lock(root, exclusive=False, writable=False):
        _, clocks, count, _ = _chain(root, expected, guard)
        return dict(head=expected, events=len(clocks), captures=count)


def replay(receipts, *, expected, writer, guard):
    """Import from immutable captures only, through a leased history writer."""
    root = Path(receipts)
    require_private_directory(root)
    with _ledger_lock(root, exclusive=False, writable=False):
        journal, clocks, _, _ = _chain(root, expected, guard)
        if journal is None:
            return ()
        return import_operator_journal(journal, source_ref=identity(journal),
                                       first_captures=clocks, writer=writer, guard=guard)
