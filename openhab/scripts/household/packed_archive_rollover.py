"""Durable weather bucket exchange under the existing archive owner exclusion."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import os
import stat

from .codec import canonical, loads
from .state_archive_exclusion import OwnerExclusion
from .state_fields import DIGEST
from .state_reader_lease import PACKED_HANDOFF_LOCK, packed_handoff_reader, publication_reader
from .state_storage import MAX_DIRECTORY_OBJECTS, read_private_file, require_private_directory as _directory, signature
from .weather_blob_storage import MAX_BYTES as MAX_FILE


BUCKETS = ('weather-blobs', 'standby-weather-blobs')
SCHEMA = 'earthship-packed-weather-rollover/v1'
PACKED_SCHEMA = 'earthship-packed-weather-rollover/v2'
PAIRED_SCHEMA = 'earthship-packed-weather-rollover/v3'
MAX_RECORD = 8192


def _locations(store, journal, lease):
    store, journal = Path(store), Path(journal)
    if (not store.is_absolute() or not journal.is_absolute() or
            journal.is_relative_to(store) or store.is_relative_to(journal)):
        raise ValueError('separate literal archive rollover journal required')
    if type(lease) is not OwnerExclusion:
        raise ValueError('existing archive owner exclusion required')
    lease.require(store/'publication.lock')
    store_id, journal_id = list(_directory(store)), list(_directory(journal))
    if store_id[0] != journal_id[0]:
        raise ValueError('same-filesystem archive rollover journal required')
    _handoff_lock(store,lease)
    return store, journal, store_id, journal_id


def _handoff_lock(store,lease=None):
    path=store/PACKED_HANDOFF_LOCK
    try:info=path.lstat()
    except FileNotFoundError:return None
    if (info.st_mode!=(stat.S_IFREG|0o600) or info.st_nlink!=1 or info.st_uid!=os.getuid()):
        raise ValueError('existing owned private packed handoff lock required')
    if lease is not None:lease.require(path)
    return [info.st_dev,info.st_ino]


def _require_member(name, *, expected_device, expected_owner, device, mode, owner, links, size):
    if not name.endswith('.json') or not DIGEST.fullmatch(name[:-5]):
        raise ValueError('unsettled or unknown weather bucket member')
    if (device != expected_device or mode != (stat.S_IFREG | 0o600)
            or owner != expected_owner or links != 1 or not 0 < size <= MAX_FILE):
        raise ValueError('bounded private weather bucket original required')


def _standby_charge(path, guard, visit):
    directory = list(_directory(path))
    before = signature(path)
    owner = os.getuid()
    entries = [] if visit is not None else None
    count = 0
    size = 0
    with os.scandir(path) as scan:
        for entry in scan:
            guard()
            if count >= MAX_DIRECTORY_OBJECTS:
                raise ValueError('bounded weather rollover bucket required')
            member = entry.stat(follow_symlinks=False)
            _require_member(entry.name, expected_device=directory[0], expected_owner=owner,
                            device=member.st_dev, mode=member.st_mode, owner=member.st_uid,
                            links=member.st_nlink, size=member.st_size)
            if entries is not None:
                entries.append((entry.name, member.st_size))
            count += 1
            size += member.st_size
    if entries is not None:
        for name, length in sorted(entries):
            guard()
            visit(path / name, length)
    if signature(path) != before or list(_directory(path)) != directory:
        raise ValueError('weather rollover bucket moved during inventory')
    guard()
    return dict(directory=directory, objects=count, bytes=size, members_sha256=None)


def _bucket(path, guard, *, visit=None, include_member_digest=True):
    if not include_member_digest:
        return _standby_charge(path, guard, visit)
    directory = list(_directory(path))
    before = signature(path)
    owner = os.getuid()
    names = []
    with os.scandir(path) as entries:
        for entry in entries:
            guard()
            if len(names) >= MAX_DIRECTORY_OBJECTS:
                raise ValueError('bounded weather rollover bucket required')
            names.append(entry.name)
    digest = sha256()
    size = 0
    for name in sorted(names):
        guard()
        item = signature(path/name)
        _require_member(name, expected_device=directory[0], expected_owner=owner,
                        device=item[0], mode=item[2], owner=item[3], links=item[4], size=item[5])
        digest.update(canonical([name,item]))
        size += item[5]
        if visit is not None:
            visit(path/name,item[5])
    if signature(path) != before or list(_directory(path)) != directory:
        raise ValueError('weather rollover bucket moved during inventory')
    return dict(directory=directory, objects=len(names), bytes=size, members_sha256=digest.hexdigest())


def _buckets(store, guard):
    return [_bucket(store/name,guard) for name in BUCKETS]


def _record(journal, name, value):
    from household_ac_load_store import _immutable
    raw = canonical(value)
    if len(raw) > MAX_RECORD:
        raise ValueError('bounded archive rollover record required')
    _immutable(journal/name,raw)
    return sha256(raw).hexdigest()


def _read(journal, name, *, optional=False):
    try:
        raw,_ = read_private_file(journal/name,MAX_RECORD)
    except FileNotFoundError:
        if optional:
            return None
        raise
    value = loads(raw)
    if not isinstance(value,dict) or canonical(value) != raw:
        raise ValueError('canonical archive rollover record required')
    return value,sha256(raw).hexdigest()


def _authorize(intent, selection, *, swapped):
    if selection(intent,swapped=swapped) != intent['selection_sha256']:
        raise ValueError('fresh owner, reader and quota rollover qualification required')


def _open_index(store, reference):
    from .weather_blob_pack import PackedWeatherBlobIndex
    if (not isinstance(reference,dict) or set(reference)!={'path','sha256'}
            or not isinstance(reference['path'],str) or not isinstance(reference['sha256'],str)
            or not DIGEST.fullmatch(reference['sha256'])):
        raise ValueError('exact packed archive index required')
    path=Path(reference['path'])
    if not path.is_absolute() or path.is_relative_to(store):
        raise ValueError('separate literal packed archive index required')
    index=PackedWeatherBlobIndex(path,index_sha256=reference['sha256'])
    index.covers(store,'0'*64)
    return index


def verify_retiring_bucket(store, index, *, expected_objects, guard):
    """Prove the bucket leaving the active name has exact packed routes."""
    retiring, remaining = (store/name for name in BUCKETS)
    before = [signature(retiring), _optional_signature(remaining)]
    matched = 0
    for _, blob_id, original, _, _ in index.member_inventory(store,guard=guard):
        name = f'{blob_id}.json'
        for bucket in (retiring, remaining):
            try:
                observed = signature(bucket/name)
            except FileNotFoundError:
                continue
            if observed != original:
                raise ValueError('packed route differs from retained weather original')
            if bucket == retiring:
                matched += 1
    if [signature(retiring), _optional_signature(remaining)] != before:
        raise ValueError('weather bucket changed during packed route verification')
    if matched != expected_objects:
        raise ValueError('packed routes do not cover the retiring weather bucket')


def _optional_signature(path):
    try:
        return signature(path)
    except FileNotFoundError:
        return None


def prepare(store, journal, *, selection_sha256, owner_exclusion, verify_selection,
            packed_index=None, guard=lambda: None):
    """Record a fully qualified pair of immutable directory preimages."""
    from .state_archive_collection import _fsync
    if not isinstance(selection_sha256,str) or not DIGEST.fullmatch(selection_sha256):
        raise ValueError('exact externally qualified rollover selection required')
    store,journal,store_id,journal_id = _locations(store,journal,owner_exclusion)
    if next(journal.iterdir(),None) is not None:
        raise ValueError('new private rollover journal required')
    buckets = _buckets(store,guard)
    if any(bucket['directory'][0] != store_id[0] for bucket in buckets):
        raise ValueError('same-filesystem weather rollover buckets required')
    if buckets[0]['directory'] == buckets[1]['directory']:
        raise ValueError('distinct weather rollover buckets required')
    intent = dict(schema=SCHEMA, store=str(store), store_identity=store_id,
                  journal_identity=journal_id, buckets=buckets, selection_sha256=selection_sha256)
    handoff=_handoff_lock(store,owner_exclusion)
    if packed_index is not None:
        index = _open_index(store,packed_index)
        intent.update(schema=PACKED_SCHEMA,packed_index=dict(packed_index))
        if handoff is not None:
            verify_retiring_bucket(store,index,expected_objects=buckets[0]['objects'],guard=guard)
            intent.update(schema=PAIRED_SCHEMA,handoff_identity=handoff)
    elif handoff is not None:
        raise ValueError('managed packed rollover requires a pinned archive index')
    _authorize(loads(canonical(intent)),verify_selection,swapped=False)
    _require_layout(store,intent,swapped=False,guard=guard)
    owner_exclusion.require(store/'publication.lock')
    _fsync(store/BUCKETS[0]);_fsync(store/BUCKETS[1]);_fsync(store)
    return _record(journal,'intent.json',intent)


def _intent(store, journal, pin, lease):
    store,journal,store_id,journal_id = _locations(store,journal,lease)
    intent,actual = _read(journal,'intent.json')
    schema=intent.get('schema')
    if (actual!=pin or schema not in (SCHEMA,PACKED_SCHEMA,PAIRED_SCHEMA)
            or ('packed_index' in intent)!=(schema in (PACKED_SCHEMA,PAIRED_SCHEMA))
            or ('handoff_identity' in intent)!=(schema==PAIRED_SCHEMA)
            or intent.get('handoff_identity')!=_handoff_lock(store,lease)
            or intent.get('store')!=str(store) or intent.get('store_identity')!=store_id
            or intent.get('journal_identity')!=journal_id):
        raise ValueError('same pinned archive rollover intent required')
    return store,journal,intent


def _require_layout(store, intent, *, swapped, guard):
    if _buckets(store,guard) != intent['buckets'][::(-1 if swapped else 1)]:
        raise ValueError('weather rollover buckets changed; preserve both originals')


def _exchange(store, intent, lease):
    from household_cycle_deploy import _exchange_overrides
    lease.require(store/'publication.lock')
    fd = os.open(store,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        if [opened.st_dev,opened.st_ino,opened.st_mode] != intent['store_identity']:
            raise ValueError('weather archive owner directory changed')
        _exchange_overrides(fd,*BUCKETS)
    finally:
        os.close(fd)


def activate(store, journal, *, intent_sha256, owner_exclusion, verify_selection,
             guard=lambda: None, hook=lambda phase: None):
    """Exchange both names once and durably record the qualified decision."""
    from .state_archive_collection import _fsync
    store,journal,intent = _intent(store,journal,intent_sha256,owner_exclusion)
    if any(_read(journal,name,optional=True) is not None for name in ('commit.json','result.json')):
        raise ValueError('established rollover decision requires recovery readback')
    index=None if 'packed_index' not in intent else _open_index(store,intent['packed_index'])
    _authorize(loads(canonical(intent)),verify_selection,swapped=False)
    _require_layout(store,intent,swapped=False,guard=guard)
    if intent['schema']==PAIRED_SCHEMA:
        verify_retiring_bucket(store,index,expected_objects=intent['buckets'][0]['objects'],guard=guard)
    _exchange(store,intent,owner_exclusion)
    hook('exchanged')
    _fsync(store)
    hook('exchange_durable')
    _authorize(loads(canonical(intent)),verify_selection,swapped=True)
    _require_layout(store,intent,swapped=True,guard=guard)
    owner_exclusion.require(store/'publication.lock')
    if index is not None:index.covers(store,'0'*64)
    _record(journal,'commit.json',dict(intent_sha256=intent_sha256))
    hook('committed')
    return recover(store,journal,intent_sha256=intent_sha256,owner_exclusion=owner_exclusion,
                   verify_selection=verify_selection,guard=guard)


def recover(store, journal, *, intent_sha256, owner_exclusion, verify_selection, guard=lambda: None):
    """Keep a committed exchange, or restore the exact uncommitted preimages."""
    from .state_archive_collection import _fsync
    store,journal,intent = _intent(store,journal,intent_sha256,owner_exclusion)
    decision = _read(journal,'commit.json',optional=True)
    committed = decision is not None
    if committed and decision[0] != dict(intent_sha256=intent_sha256):
        raise ValueError('archive rollover decision does not belong to intent')
    if committed and intent['schema'] in (PACKED_SCHEMA,PAIRED_SCHEMA):
        _open_index(store,intent['packed_index'])
    result = dict(intent_sha256=intent_sha256,status='committed' if committed else 'restored',
                  originals_preserved=True)
    terminal = _read(journal,'result.json',optional=True)
    if terminal is not None and terminal[0] != result:
        raise ValueError('archive rollover result does not match decision')
    observed = _buckets(store,guard)
    swapped = observed == intent['buckets'][::-1]
    if not swapped and (committed or observed != intent['buckets']):
        raise ValueError('weather rollover buckets changed; preserve both originals')
    if terminal is not None and swapped != committed:
        raise ValueError('archive rollover terminal layout changed')
    _authorize(loads(canonical(intent)),verify_selection,swapped=swapped)
    _require_layout(store,intent,swapped=swapped,guard=guard)
    if swapped and not committed:
        _exchange(store,intent,owner_exclusion)
        _fsync(store)
        _authorize(loads(canonical(intent)),verify_selection,swapped=False)
        _require_layout(store,intent,swapped=False,guard=guard)
    owner_exclusion.require(store/'publication.lock')
    _record(journal,'result.json',result)
    return result


@contextmanager
def _committed_index(store,journal,*,intent_sha256,lease,require_handoff):
    store,journal=Path(store),Path(journal)
    if (not isinstance(intent_sha256,str) or not DIGEST.fullmatch(intent_sha256) or
            not store.is_absolute() or not journal.is_absolute() or
            journal.is_relative_to(store) or store.is_relative_to(journal)):
        raise ValueError('exact external packed rollover journal required')
    intent,pin=_read(journal,'intent.json')
    schema=intent.get('schema')
    if (pin!=intent_sha256 or schema not in (PACKED_SCHEMA,PAIRED_SCHEMA)
            or require_handoff and schema!=PAIRED_SCHEMA or intent.get('store')!=str(store)
            or intent.get('store_identity')!=list(_directory(store))
            or intent.get('journal_identity')!=list(_directory(journal))
            or intent.get('handoff_identity')!=_handoff_lock(store)):
        raise ValueError('same pinned packed rollover intent required')
    index=_open_index(store,intent.get('packed_index'))
    expected_result=dict(intent_sha256=pin,status='committed',originals_preserved=True)
    decision=_read(journal,'commit.json',optional=True)
    terminal=_read(journal,'result.json',optional=True)
    if (decision is None or terminal is None or decision[0]!=dict(intent_sha256=pin)
            or terminal[0]!=expected_result):
        raise ValueError('completed packed rollover required')
    active=True

    def verify():
        if not active:
            raise ValueError('packed archive reader lease has ended')
        lease()
        if (list(_directory(journal))!=intent['journal_identity']
                or intent.get('handoff_identity')!=_handoff_lock(store)
                or _read(journal,'intent.json')[1]!=pin
                or _read(journal,'commit.json',optional=True)!=decision
                or _read(journal,'result.json',optional=True)!=terminal):
            raise ValueError('completed packed rollover journal changed')
        # Ordinary appends may change member counts, never the directory pair.
        identities=[list(_directory(store/name)) for name in BUCKETS]
        if identities!=[bucket['directory'] for bucket in reversed(intent['buckets'])]:
            raise ValueError('committed packed archive directory identities changed')
        index.covers(store,'0'*64)

    verify()
    try:
        try:
            yield index,verify
        finally:
            verify()
    finally:
        active=False


@contextmanager
def committed_packed_access(store,journal,*,intent_sha256,guard=lambda:None):
    """Keep the selected packed and loose inventory stable under the normal reader lease."""
    from .weather_originals import retained_blob_custody
    with publication_reader(store,guard=guard) as lease:
        with _committed_index(store,journal,intent_sha256=intent_sha256,lease=lease,require_handoff=False) as (index,verify):
            with retained_blob_custody(index):
                yield index,verify


@contextmanager
def committed_packed_reader(store,journal,*,intent_sha256,guard=lambda:None):
    """Resolve packed custody through a committed handoff and the normal read lease."""
    with committed_packed_access(store,journal,intent_sha256=intent_sha256,guard=guard) as (_,verify):
        yield verify


def add_publication_selection_arguments(parser):
    parser.add_argument('--shared-archive-journal',type=Path)
    parser.add_argument('--shared-archive-intent-sha256')


def packed_selection_requested(store,journal,intent_sha256):
    if journal is None and intent_sha256 is None:
        return False
    if (store is None or journal is None or not isinstance(intent_sha256,str)
            or not DIGEST.fullmatch(intent_sha256)):
        raise ValueError('packed archive selection requires the original store and pinned journal')
    return True


@contextmanager
def _paired_index(store,journal,*,intent_sha256,guard):
    with packed_handoff_reader(store,guard=guard) as lease:
        with _committed_index(store,journal,intent_sha256=intent_sha256,lease=lease,require_handoff=True) as selected:
            yield selected


@contextmanager
def selected_packed_publication(store,journal,*,intent_sha256,guard=lambda:None):
    """Keep one committed selection across the existing writer and dispatch paths."""
    if not packed_selection_requested(store,journal,intent_sha256):
        yield
        return
    from .weather_originals import packed_archive_publication
    with _paired_index(store,journal,intent_sha256=intent_sha256,guard=guard) as (index,verify):
        with packed_archive_publication(store,index,guard=guard,verify_selection=verify):
            yield


@contextmanager
def paired_packed_access(store,journal,*,intent_sha256,guard=lambda:None):
    from .weather_originals import retained_blob_custody
    with _paired_index(store,journal,intent_sha256=intent_sha256,guard=guard) as (index,verify):
        with retained_blob_custody(index):
            yield index,verify


@contextmanager
def selected_packed_read(store,journal,*,intent_sha256,guard=lambda:None):
    """Keep one committed generation without holding publication.lock during scoring."""
    if not packed_selection_requested(store,journal,intent_sha256):
        yield
        return
    with paired_packed_access(store,journal,intent_sha256=intent_sha256,guard=guard):
        yield
