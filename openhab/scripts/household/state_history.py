"""App-owned immutable originals and a disposable SQLite index. Never sensor DB writes."""
import os, sqlite3,secrets,re,fcntl,stat,shutil
from hashlib import sha256
from math import isfinite
from contextlib import ExitStack, contextmanager
from pathlib import Path
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST,KEY,UNITS
from .state_storage import recover_pending_links, entries, iter_entries, require_private_file, MAX_OBJECTS
from household_observation import _directory, _private_file

MAX_FACT=32768
MAX_ACTION_ORIGINAL = 8192
THERMAL_REPORT_MAPPING = 'thermal_journal_report/v1'
DEFAULT_HISTORY_BYTES = 16 * 1024**2
MAX_HISTORY_PROFILE_BYTES = 32 * 1024**2
MAX_HISTORY_PROFILE_OBJECTS = 32768
HISTORY_CAPACITY_FILE = 'capacity.json'
HISTORY_DISK_RESERVE_BYTES = 32 * 1024**2
FACT_KEYS={'schema','key','event_at','available_at','source_ref','value','reason','supersedes_id','fact_id','kind','epoch','unit','valid_until'}
NATIVE_FACT_SCHEMA='earthship-household-history-fact/v2'
ACTION_KEYS={'event_id','schema','event_kind','episode_id','entity_id','event_at','received_at','available_at','source_ref',
 'source_sequence','recommendation_id','request_id','owner_id','scenario_id','requested_value','confirmed_value',
 'evidence_class','reason_code','supersedes_event_id','mapping_epoch'}
KINDS={'recommendation_issued','acknowledged','request_observed','transport_accepted','feedback_observed','operator_reported','failed','cancelled','expired','manual_change_observed'}

def _digest(value):return isinstance(value,str) and DIGEST.fullmatch(value)
def _text(value,maximum):return isinstance(value,str) and 1<=len(value)<=maximum
def native_observation_id(value):
    """Stable semantic event identity, independent of its query wrapper.

    This grants no physical qualification: derived receiver context remains
    derived. A correction gets a separate identity and retains its predecessor.
    """
    return identity(['native-source-observation/v1',value['key'],value['epoch'],
        clock(value['event_at']).isoformat(),value['kind'],value['unit'],value.get('supersedes_id')])
def _source_key(value,kind):
    if kind=='action':return identity([value['owner_id'],value['mapping_epoch'],value['source_sequence']])
    if value['schema']==NATIVE_FACT_SCHEMA:return identity(['fact/v2',value['native_observation_id']])
    if not {'kind','epoch','unit','valid_until'}<=set(value):return None  # Retain minimal legacy facts without guessing metadata.
    return identity(['fact',value['key'],value['epoch'],value['event_at'],value['source_ref'],value['kind'],value['unit'],value.get('supersedes_id')])
def _same_fact_version(a,b):
    ignored={'fact_id','available_at'}
    if a['schema']==b['schema']==NATIVE_FACT_SCHEMA:ignored.add('source_ref')
    return {k:v for k,v in a.items() if k not in ignored}=={k:v for k,v in b.items() if k not in ignored}
def _validated(value):
    v=loads(canonical(value))
    if not isinstance(v,dict):raise ValueError('history object required')
    if 'fact_id' in v:
        required={'schema','key','event_at','available_at','source_ref','value','reason','fact_id'}
        native=v.get('schema')==NATIVE_FACT_SCHEMA
        allowed=FACT_KEYS|({'native_observation_id'} if native else set())
        if native:required|={'native_observation_id','kind','epoch','unit','valid_until'}
        if set(v)-allowed or not required<=set(v) or v['schema'] not in ('earthship-household-history-fact/v1',NATIVE_FACT_SCHEMA):raise ValueError('closed identified fact required')
        identifier=v['fact_id']
        if not isinstance(v['key'],str) or not KEY.fullmatch(v['key']):raise ValueError('semantic fact key required')
        if v.get('kind') is not None and v['kind'] not in ('measurement','operator_report','derived_estimate'):raise ValueError('facts cannot be prediction or action labels')
        if v['value'] is None:
            if not _text(v['reason'],96):raise ValueError('unknown fact requires a reason')
        elif v['reason'] is not None:raise ValueError('available fact cannot have an unavailable reason')
        elif type(v['value']) in (float,int):
            if not isfinite(v['value']):raise ValueError('finite fact required')
        elif type(v['value']) is not bool and not _text(v['value'],256):raise ValueError('typed scalar fact required')
        if 'unit' in v and (not isinstance(v['unit'],str) or v['unit'] not in set.union(*UNITS.values())):raise ValueError('canonical fact unit required')
        if v['value'] is not None and 'unit' in v:
            expected='number' if v['unit'] in UNITS['number'] else 'boolean' if v['unit']=='boolean' else 'enum'
            if expected=='number' and type(v['value']) not in (float,int) or expected=='boolean' and type(v['value']) is not bool or expected=='enum' and not isinstance(v['value'],str):raise ValueError('fact value and physical unit differ')
        if v.get('epoch') is not None and not _text(v['epoch'],128):raise ValueError('explicit or unknown fact epoch required')
        if v.get('valid_until') is not None and clock(v['valid_until'])<=clock(v['event_at']):raise ValueError('fact validity must follow event')
        if v.get('supersedes_id') is not None and not _digest(v['supersedes_id']):raise ValueError('original correction reference required')
        if native and (v['kind'] not in ('measurement','derived_estimate') or v['epoch'] is None or
                v['valid_until'] is None or not _digest(v['native_observation_id']) or
                v['native_observation_id']!=native_observation_id(v)):
            raise ValueError('explicit native observation identity and source epoch required')
        kind='fact';key=v['key'];id_key='fact_id'
    else:
        if set(v)!=ACTION_KEYS or v.get('schema')!='earthship-household-action-event/v1' or v.get('event_kind') not in KINDS:raise ValueError('closed action event required')
        identifier=v['event_id'];kind='action';key=v['entity_id'];id_key='event_id'
        if not clock(v['event_at'])<=clock(v['received_at'])<=clock(v['available_at']):raise ValueError('action event/receipt/availability clocks differ')
        for name,limit in [('entity_id',128),('owner_id',128),('source_sequence',256),('evidence_class',64),('reason_code',96)]:
            if not _text(v[name],limit):raise ValueError('bounded action source identity required')
        for name in ('episode_id','recommendation_id','request_id','scenario_id','mapping_epoch','supersedes_event_id'):
            if v[name] is not None and not _text(v[name],256):raise ValueError('bounded optional action reference required')
        if v['confirmed_value'] is not None and (v['event_kind'] not in ('feedback_observed','manual_change_observed') or v['evidence_class']!='physical_feedback' or v['mapping_epoch'] is None):raise ValueError('physical action cannot be inferred')
    if not _digest(identifier) or not _digest(v.get('source_ref')) or identity({k:x for k,x in v.items() if k!=id_key})!=identifier:raise ValueError('original history identity differs')
    if clock(v['event_at'])>clock(v['available_at']):raise ValueError('fact availability precedes event')
    if len(canonical(v))>MAX_FACT:raise ValueError('bounded history original required')
    return v,identifier,key,kind

def _validate_history_capacity(value):
    if (not isinstance(value, dict)
            or set(value) != {'schema', 'max_originals', 'max_original_bytes', 'max_index_bytes'}
            or value['schema'] != 'earthship-household-history-capacity/v1'):
        raise ValueError('closed household history capacity profile required')
    if (type(value['max_originals']) is not int
            or not MAX_OBJECTS <= value['max_originals'] <= MAX_HISTORY_PROFILE_OBJECTS
            or any(type(value[key]) is not int or not DEFAULT_HISTORY_BYTES <= value[key] <= MAX_HISTORY_PROFILE_BYTES
                   for key in ('max_original_bytes', 'max_index_bytes'))):
        raise ValueError('household history capacity exceeds bounded profile')
    return value


def _history_capacity(directory):
    """Read explicitly provisioned local bounds without adopting another ledger."""
    path = directory / HISTORY_CAPACITY_FILE
    try:
        raw, _ = _private_file(path, 4096)
    except FileNotFoundError:
        return None, None
    value = _validate_history_capacity(loads(raw))
    return raw, value


@contextmanager
def _ledger_lock(directory, *, exclusive, writable):
    flags = (os.O_RDWR | os.O_CREAT) if writable else os.O_RDONLY
    fd = os.open(directory / 'ledger.lock', flags | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o777 != 0o600 or info.st_nlink != 1):
            raise ValueError('private ledger lock required')
        try:
            fcntl.flock(fd, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('ledger busy; retry without changing originals') from None
        yield
    finally:
        os.close(fd)


def _sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class HistoryStore:
    def __init__(self,directory,*,max_bytes=None,read_only=False):
        if type(read_only) is not bool:raise ValueError('explicit history access mode required')
        self.read_only=read_only
        self.directory=Path(directory)
        if not read_only:self.directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        _directory(self.directory)
        self.originals=self.directory/'originals'
        self.action_sources=self.directory/'action-originals'
        if not read_only:self.originals.mkdir(mode=0o700,exist_ok=True)
        _directory(self.originals)
        self.capacity_raw, capacity = _history_capacity(self.directory)
        if max_bytes is not None and (type(max_bytes) is not int or not 1 <= max_bytes <= 2 * 1024**3):
            raise ValueError('bounded history retention required')
        if capacity is not None and max_bytes is not None:
            raise ValueError('one household history capacity authority required')
        if capacity is None:
            self.max_objects = MAX_OBJECTS
            self.max_bytes = DEFAULT_HISTORY_BYTES if max_bytes is None else max_bytes
            self.max_index_bytes = self.max_bytes
        else:
            self.max_objects = capacity['max_originals']
            self.max_bytes = capacity['max_original_bytes']
            self.max_index_bytes = capacity['max_index_bytes']
        self.index=self.directory/'index.sqlite'
        self.binding=self.directory/'index-digest.json'
        if read_only:
            with self._lock(exclusive=False),self._connection() as db:
                db.execute('BEGIN')
                if any(self.originals.glob('.pending-*')):raise ValueError('interrupted ledger write; read-only history cannot repair')
                self._verify_index(db)
            return
        with self._lock(exclusive=True):
            if not self.index.exists():
                fd=os.open(self.index,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.close(fd)
            try:self._connect().close()
            except sqlite3.DatabaseError:
                self._quarantine_index();self._connect().close()
            try:
                if any(self.originals.glob('.pending-*')):raise ValueError('interrupted ledger write')
                with self._connection() as db:self._verify_index(db)
            except (FileNotFoundError,ValueError):self._rebuild_locked()
    @contextmanager
    def _lock(self,*,exclusive):
        if self.read_only and exclusive:raise ValueError('read-only history cannot mutate or rebuild')
        with _ledger_lock(self.directory, exclusive=exclusive, writable=not self.read_only):
            if _history_capacity(self.directory)[0] != self.capacity_raw:
                raise ValueError('household history capacity changed; reopen the ledger')
            yield
    def _index_state(self,db,*,member_ids=None,guard=lambda:None):
        # Stream exactly the canonical v2 document used by previous readers.
        # Keep row order and punctuation independent of SQLite fetch sizes.
        digest = sha256(b'{"facts":[')
        def digest_rows(cursor, id_column):
            count = 0
            scanned = 0
            while (rows := cursor.fetchmany(256)):
                guard()
                scanned += len(rows)
                if scanned > self.max_objects:
                    raise ValueError('bounded history index required')
                if member_ids is not None:
                    rows = [row for row in rows if row[id_column] in member_ids]
                if rows:
                    if count:
                        digest.update(b',')
                    digest.update(canonical(rows)[1:-1])
                    count += len(rows)
            return count

        size = digest_rows(db.execute('SELECT id,key,event_at,available_at,kind FROM facts ORDER BY id LIMIT ?',
                                      (self.max_objects+1,)), 0)
        digest.update(b'],"source_keys":[')
        digest_rows(db.execute('SELECT source_key,event_id FROM source_keys ORDER BY source_key LIMIT ?',
                               (self.max_objects+1,)), 1)
        digest.update(b']}')
        return dict(schema='earthship-household-history-index/v2', index_digest=digest.hexdigest(), record_count=size)
    def _verify_index(self,db):
        expected = loads(_private_file(self.binding, 4096)[0])
        actual = self._index_state(db)
        unmatched = {row[0] for row in db.execute('SELECT id FROM facts')}
        unexpected_original = False
        for path in iter_entries(self.originals, maximum=self.max_objects):
            if re.fullmatch(r'[a-f0-9]{64}\.json', path.name):
                identifier = path.stem
                if identifier in unmatched:
                    unmatched.remove(identifier)
                else:
                    unexpected_original = True
        if expected != actual or unmatched or unexpected_original:
            raise ValueError('history index differs from retained binding; reopen to rebuild')
        return actual
    def _write_binding(self,value):
        self._write_metadata(self.binding, value)

    def _write_metadata(self, path, value, *, before_publish=lambda: None):
        prefix = '.index-' if path == self.binding else '.capacity-'
        temporary = self.directory / (prefix + secrets.token_hex(16))
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(canonical(value))
                stream.flush()
                os.fsync(stream.fileno())
            before_publish()
            os.replace(temporary, path)
            _sync_directory(self.directory)
        finally:
            temporary.unlink(missing_ok=True)
    def _read_original(self,identifier):
        if not _digest(identifier):raise ValueError('history original identifier required')
        raw=_private_file(self.originals/(identifier+'.json'),MAX_FACT)[0];v,actual,key,kind=_validated(loads(raw))
        if actual!=identifier or canonical(v)!=raw:raise ValueError('retained original history bytes differ')
        if kind == 'action' and _requires_action_source(v):
            self._read_action_source(v)
        return v,key,kind

    def _read_action_source(self, event):
        _directory(self.action_sources)
        path = self.action_sources / (event['source_ref'] + '.json')
        raw = _private_file(path, MAX_ACTION_ORIGINAL)[0]
        _validate_action_source(event, raw)
        return raw
    def _connect(self):
        require_private_file(self.index, self.max_index_bytes)
        db=(sqlite3.connect(self.index.absolute().as_uri()+'?mode=ro',uri=True,timeout=1)
            if self.read_only else sqlite3.connect(self.index,timeout=1))
        try:
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables-{'facts','source_keys'}:raise ValueError('history index belongs to another owner')
            if self.read_only:
                if tables!={'facts','source_keys'}:raise ValueError('complete original history index required for read-only access')
                return db
            if self.capacity_raw is not None:
                page_size = db.execute('PRAGMA page_size').fetchone()[0]
                maximum_pages = self.max_index_bytes // page_size
                if db.execute(f'PRAGMA max_page_count={maximum_pages}').fetchone()[0] != maximum_pages:
                    raise ValueError('household history index exceeds its page budget')
            db.execute('CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY, key TEXT, event_at TEXT, available_at TEXT, kind TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS source_keys(source_key TEXT PRIMARY KEY, event_id TEXT)')
            db.commit();return db
        except BaseException:db.close();raise
    def _quarantine_index(self):
        try:marker=loads(_private_file(self.binding,4096)[0])
        except FileNotFoundError:raise ValueError('owned index marker required before corrupt-index recovery') from None
        if not isinstance(marker,dict) or marker.get('schema') not in ('earthship-household-history-index/v1','earthship-household-history-index/v2') or not _digest(marker.get('index_digest')):raise ValueError('owned index marker required before corrupt-index recovery')
        retained=[p for p in entries(self.directory) if p.name.startswith('.corrupt-index-')]
        used=sum(p.stat().st_size for p in retained)
        for name in ('index.sqlite','index.sqlite-journal','index.sqlite-wal','index.sqlite-shm'):
            path=self.directory/name
            if not path.exists():continue
            raw=_private_file(path,self.max_index_bytes)[0]
            target=self.directory/('.corrupt-index-'+sha256(raw).hexdigest()+'-'+name)
            if target.exists():
                if _private_file(target,self.max_index_bytes)[0]!=raw:raise ValueError('retained corrupt index differs')
            else:
                if used+len(raw)>self.max_index_bytes:raise ValueError('corrupt-index evidence budget exhausted')
                os.link(path,target);used+=len(raw)
            path.unlink()  # The quarantined peer retains every byte of derived-index evidence.
        fd=os.open(self.index,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.close(fd)
        fd=os.open(self.directory,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    @contextmanager
    def _connection(self):
        db=self._connect()
        try:
            with db:yield db
        except sqlite3.DatabaseError as error:
            if self.capacity_raw is not None and getattr(error, 'sqlite_errorcode', None) == sqlite3.SQLITE_FULL:
                raise ValueError('household history index page budget exhausted') from error
            raise
        finally:db.close()
    def _retain_original(self, path, encoded):
        temporary = path.parent / ('.pending-' + secrets.token_hex(16))
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        _sync_directory(path.parent)

    def _original_usage(self, *, reserve=0, guard=lambda: None):
        count = used = 0
        for path in iter_entries(self.originals, reserve=reserve, maximum=self.max_objects):
            if count % 256 == 0:
                guard()
            count += 1
            used += path.stat().st_size
        if self.action_sources.exists():
            _directory(self.action_sources)
            for number, path in enumerate(iter_entries(self.action_sources, maximum=self.max_objects)):
                if number % 256 == 0:
                    guard()
                used += path.lstat().st_size
        return count, used

    def _append_many(self, records, guard, *, inherited_ids=None, inherited_sources=None, action_source=None):
        _directory(self.originals)
        identifiers = []
        usage = None
        pending = {}
        pending_bytes = 0
        binding = None
        updated = False
        inherited_ids = {} if inherited_ids is None else inherited_ids
        inherited_sources = {} if inherited_sources is None else inherited_sources

        def read_original(identifier, db):
            staged = pending.get(identifier)
            if staged is not None:
                return staged[:3]
            if identifier in inherited_ids:
                if (self.originals / (identifier + '.json')).exists():
                    raise ValueError('duplicate original across active and retained histories')
                value, _, key, kind = _validated(inherited_ids[identifier])
                source = _source_key(value, kind)
                if source is not None and db.execute(
                        'SELECT 1 FROM source_keys WHERE source_key=?', (source,)).fetchone() is not None:
                    raise ValueError('duplicate source identity across active and retained histories')
                return value, key, kind
            return self._read_original(identifier)

        with self._lock(exclusive=True):
            with self._connection() as db:
                # Validate the whole batch before linking any immutable originals.
                # Publish the disposable index only after the original links exist.
                db.execute('BEGIN IMMEDIATE')
                recover_pending_links(self.originals, maximum=MAX_FACT, maximum_entries=self.max_objects)
                if self.action_sources.exists():
                    _directory(self.action_sources)
                    recover_pending_links(self.action_sources, maximum=MAX_ACTION_ORIGINAL,
                                          maximum_entries=self.max_objects)
                self._verify_index(db)
                for value, identifier, key, kind in records:
                    guard()
                    path = self.originals / (identifier + '.json')
                    if kind == 'fact' and value.get('supersedes_id') is not None:
                        original, original_key, original_kind = read_original(value['supersedes_id'], db)
                        if (original_kind != 'fact' or original_key != key
                                or clock(value['available_at']) < clock(original['available_at'])):
                            raise ValueError('correction must retain its original field and knowledge ordering')
                        if (original.get('epoch') is not None and value.get('epoch') is not None
                                and original['epoch'] != value['epoch']):
                            raise ValueError('hardware epoch change is not a correction of an old observation')
                    if (kind == 'action' and value['supersedes_event_id'] is not None
                            and identifier not in inherited_ids and not path.exists()):
                        original, original_key, original_kind = read_original(value['supersedes_event_id'], db)
                        if (original_kind != 'action' or original_key != key
                                or original['owner_id'] != value['owner_id']
                                or original['mapping_epoch'] != value['mapping_epoch']
                                or clock(value['available_at']) < clock(original['available_at'])):
                            raise ValueError('action correction must preserve entity, owner, mapping epoch and knowledge order')
                        if action_source is not None:
                            from .action_history import OPERATOR_MAPPING
                            field='corrects' if value['mapping_epoch']==OPERATOR_MAPPING else 'supersedes'
                            if loads(action_source)['record'][field] != original['source_sequence']:
                                raise ValueError('action original correction source differs')
                    source_key = _source_key(value, kind)
                    if source_key is not None:
                        prior = db.execute('SELECT event_id FROM source_keys WHERE source_key=?', (source_key,)).fetchone()
                        if source_key in inherited_sources:
                            if prior is not None or identifier in pending or path.exists():
                                raise ValueError('duplicate source identity across active and retained histories')
                            original = inherited_sources[source_key]
                            original_id = original.get('fact_id') or original['event_id']
                            if ((original_id == identifier and original == value)
                                    or (kind == 'fact' and _same_fact_version(original, value)
                                        and clock(value['available_at']) >= clock(original['available_at']))):
                                identifiers.append(original_id)
                                continue
                            raise ValueError('original source sequence changed bytes or backdated availability')
                        if prior is not None and prior[0] != identifier:
                            original, _, _ = read_original(prior[0], db)
                            if (kind == 'fact' and _same_fact_version(original, value)
                                    and clock(value['available_at']) >= clock(original['available_at'])):
                                identifiers.append(prior[0])
                                continue
                            raise ValueError('original source sequence changed bytes or backdated availability')
                    if identifier in inherited_ids:
                        if path.exists() or identifier in pending:
                            raise ValueError('duplicate original across active and retained histories')
                        if inherited_ids[identifier] != value:
                            raise ValueError('immutable history differs')
                        identifiers.append(identifier)
                        continue
                    encoded = canonical(value)
                    if identifier in pending:
                        if pending[identifier][3] != encoded:
                            raise ValueError('immutable history differs')
                    elif path.exists():
                        if _private_file(path, MAX_FACT)[0] != encoded:
                            raise ValueError('immutable history differs')
                        if action_source is not None:
                            self._read_action_source(value)
                    else:
                        if usage is None:
                            usage = self._original_usage(reserve=1, guard=guard)
                        count, used = usage
                        if count >= self.max_objects:
                            raise ValueError('state archive object-count budget exhausted')
                        if used + len(encoded) > self.max_bytes:
                            raise ValueError('history budget exhausted; retain originals')
                        pending[identifier] = value, key, kind, encoded
                        pending_bytes += len(encoded)
                        usage = count + 1, used + len(encoded)
                    if source_key is not None:
                        db.execute('INSERT OR IGNORE INTO source_keys VALUES(?,?)', (source_key, identifier))
                    db.execute('INSERT OR IGNORE INTO facts VALUES(?,?,?,?,?)',
                               (identifier, key, clock(value['event_at']).isoformat(),
                                clock(value['available_at']).isoformat(), kind))
                    guard()
                    identifiers.append(identifier)
                    updated = True
                if updated:
                    binding = self._index_state(db)
                if pending and action_source is not None:
                    event = records[0][0]
                    path = self.action_sources / (event['source_ref'] + '.json')
                    if path.exists():
                        self._read_action_source(event)
                    else:
                        if usage[1] + len(action_source) > self.max_bytes:
                            raise ValueError('history budget exhausted; retain originals')
                        if shutil.disk_usage(self.directory).free < (
                                pending_bytes + len(action_source) + HISTORY_DISK_RESERVE_BYTES):
                            raise ValueError('history disk reserve exhausted')
                        guard()
                        self.action_sources.mkdir(mode=0o700, exist_ok=True)
                        _directory(self.action_sources)
                        entries(self.action_sources, reserve=1, maximum=self.max_objects)
                        _sync_directory(self.directory)
                        self._retain_original(path, action_source)
                        self._read_action_source(event)
                if pending and shutil.disk_usage(self.directory).free < pending_bytes + HISTORY_DISK_RESERVE_BYTES:
                    raise ValueError('history disk reserve exhausted')
                for identifier, (_, _, _, encoded) in pending.items():
                    guard()
                    if shutil.disk_usage(self.directory).free < len(encoded) + HISTORY_DISK_RESERVE_BYTES:
                        raise ValueError('history disk reserve exhausted')
                    self._retain_original(self.originals / (identifier + '.json'), encoded)
                    guard()
            if binding is not None:
                self._write_binding(binding)
        return identifiers

    def append_facts(self, facts, *, guard=lambda: None):
        """Append one bounded snapshot with one index verification and write."""
        records = _fact_records(facts)
        return self._append_many(records, guard) if records else []

    def append_fact(self, fact, *, guard=lambda: None):
        return self.append_facts([fact], guard=guard)[0]

    def append_action_event(self, event, *, guard=lambda: None, source_original=None):
        record, raw = _action_record(event, source_original)
        return self._append_many([record], guard, action_source=raw)[0]

    def action_original_references(self, *, expected_history, guard):
        """Reopen action originals under the same ledger as their history records."""
        with self._lock(exclusive=False), self._connection() as db:
            db.execute('BEGIN')
            if self._references(db) != expected_history:
                raise ValueError('history changed during action original inventory')
            refs = []
            for number, (identifier,) in enumerate(db.execute(
                    "SELECT id FROM facts WHERE kind='action' ORDER BY id LIMIT ?", (self.max_objects + 1,))):
                guard()
                if number >= self.max_objects:
                    raise ValueError('bounded history action originals required')
                event, _, kind = self._read_original(identifier)
                if kind != 'action':
                    raise ValueError('history index action type differs from original')
                if _requires_action_source(event):
                    refs.append(dict(ledger=str(self.directory), event_id=identifier,
                                     source_ref=event['source_ref']))
            return refs

    def read_as_known(self,*,keys,as_of,known_at,policy=None,expected_history=None,
                      member_ids=None,guard=lambda:None):
        if not isinstance(keys,list) or not 1<=len(keys)<=256:raise ValueError('bounded history keys required')
        limit=(policy or {}).get('limit',512)
        if type(limit) is not int or not 1<=limit<=4096:raise ValueError('bounded history read required')
        if member_ids is not None and (expected_history is None or not isinstance(member_ids, frozenset)
                or len(member_ids)>self.max_objects or any(not _digest(identifier) for identifier in member_ids)):
            raise ValueError('bounded exact history checkpoint membership required')
        event_from=(policy or {}).get('event_from')
        lower=clock(event_from) if event_from is not None else None
        event_cutoff,knowledge_cutoff=clock(as_of),clock(known_at)
        if lower is not None and lower>event_cutoff:raise ValueError('history window starts after cutoff')
        result=[]
        with self._lock(exclusive=False),self._connection() as db:
            db.execute('BEGIN')
            guard()
            history = self._references(db)
            if member_ids is not None:
                binding = self._index_state(db,member_ids=member_ids,guard=guard)
                if binding['record_count']!=len(member_ids):
                    raise ValueError('history checkpoint members missing from ledger')
                history = self._binding_references(binding)
            if expected_history is not None and history != expected_history:
                raise ValueError('history segment differs from its bound references')
            clause=' AND event_at>=?' if lower is not None else ''
            bounds=(lower.isoformat(),) if lower is not None else ()
            query_limit=limit+1 if member_ids is None else self.max_objects
            rows=db.execute('SELECT id,key,event_at,available_at,kind FROM facts WHERE key IN ('+','.join('?' for _ in keys)+') AND event_at<=? AND available_at<=?'+clause+' ORDER BY event_at,available_at,id LIMIT ?',(*keys,event_cutoff.isoformat(),knowledge_cutoff.isoformat(),*bounds,query_limit))
            for index,(identifier,key,event,available,kind) in enumerate(rows):
                if index%256==0:guard()
                if member_ids is not None and identifier not in member_ids:
                    continue
                if len(result)==limit:raise ValueError('history coverage exceeds requested bound')
                value,original_key,original_kind=self._read_original(identifier)
                if (key,event,available,kind)!=(original_key,clock(value['event_at']).isoformat(),clock(value['available_at']).isoformat(),original_kind):raise ValueError('history index metadata differs from original')
                if key not in keys or clock(value['event_at'])>event_cutoff or clock(value['available_at'])>knowledge_cutoff or (lower is not None and clock(value['event_at'])<lower):raise ValueError('original history is outside information cutoff')
                result.append(value)
            guard()
        return result

    def checkpoint_membership(self, *, guard):
        """Capture the verified index watermark and membership in one read transaction."""
        with self._lock(exclusive=False), self._connection() as db:
            db.execute('BEGIN')
            guard()
            history = self._references(db)
            identifiers = []
            cursor = db.execute('SELECT id FROM facts ORDER BY id')
            while (rows := cursor.fetchmany(256)):
                guard()
                identifiers.extend(identifier for (identifier,) in rows)
            if len(identifiers) != history['event_count']:
                raise ValueError('history checkpoint membership differs from its watermark')
            guard()
            return history, identifiers

    def count(self):
        with self._lock(exclusive=False),self._connection() as db:return self._verify_index(db)['record_count']
    def references(self):
        with self._lock(exclusive=False),self._connection() as db:
            return self._references(db)
    def capacity_status(self, *, guard):
        """Read ledger usage from one shared lease without rebuilding or writing."""
        with self._lock(exclusive=False), self._connection() as db:
            db.execute('BEGIN')
            guard()
            history = self._references(db)
            count, used = self._original_usage(guard=guard)
            index_bytes = self.index.stat().st_size
            free = shutil.disk_usage(self.directory).free
            guard()
        return dict(schema='earthship-household-history-capacity-status/v1', history=history,
                    originals=dict(count=count, max_count=self.max_objects, bytes=used, max_bytes=self.max_bytes),
                    index=dict(bytes=index_bytes, max_bytes=self.max_index_bytes),
                    disk=dict(free_bytes=free, reserve_bytes=HISTORY_DISK_RESERVE_BYTES),
                    profile_sha256=None if self.capacity_raw is None else sha256(self.capacity_raw).hexdigest())
    def _references(self, db):
        return self._binding_references(self._verify_index(db))

    @staticmethod
    def _binding_references(binding):
        return dict(event_count=binding['record_count'], outcome_count=0,
                    event_watermark=binding['index_digest'], outcome_watermark=None)
    def rebuild_index(self):
        with self._lock(exclusive=True):self._rebuild_locked()
    def _rebuild_locked(self):
        with self._connection() as db:
            db.execute('BEGIN IMMEDIATE')
            recover_pending_links(self.originals,maximum=MAX_FACT,maximum_entries=self.max_objects)
            db.execute('DELETE FROM facts')
            db.execute('DELETE FROM source_keys')
            for path in sorted(entries(self.originals,maximum=self.max_objects)):
                if not re.fullmatch(r'[a-f0-9]{64}\.json',path.name):continue
                value,key,kind=self._read_original(path.stem)
                db.execute('INSERT INTO facts VALUES(?,?,?,?,?)',
                           (path.stem,key,clock(value['event_at']).isoformat(),clock(value['available_at']).isoformat(),kind))
                source_key=_source_key(value,kind)
                if source_key is not None:
                    try:
                        db.execute('INSERT INTO source_keys VALUES(?,?)', (source_key, path.stem))
                    except sqlite3.IntegrityError as error:
                        raise ValueError('conflicting retained original source sequence') from error
            binding=self._index_state(db)
        self._write_binding(binding)


def install_history_capacity(directory, profile, *, expected, guard):
    """Install an approved profile under the existing ledger lock without repair."""
    profile = _validate_history_capacity(loads(canonical(profile)))
    encoded = canonical(profile)
    guard()
    ledger = HistoryStore(directory, read_only=True)
    with _ledger_lock(ledger.directory, exclusive=True, writable=False), ledger._connection() as db:
        db.execute('BEGIN')
        if any(ledger.originals.glob('.pending-*')):
            raise ValueError('interrupted ledger write requires the original owner')
        before, _ = _history_capacity(ledger.directory)
        if before != ledger.capacity_raw:
            raise ValueError('history capacity changed before installation')
        if before is not None and before != encoded:
            raise ValueError('another history capacity profile is installed')
        history = ledger._references(db)
        if history != expected:
            raise ValueError('history changed before capacity installation')
        if before is not None:
            guard()
            _sync_directory(ledger.directory)
            return dict(status='already_installed', history=history)

        def before_publish():
            guard()
            if _history_capacity(ledger.directory)[0] is not None:
                raise ValueError('another history capacity profile is installed')

        ledger._write_metadata(ledger.directory / HISTORY_CAPACITY_FILE, profile, before_publish=before_publish)
        return dict(status='installed', history=history)


def _bound_history_segments(segments, max_segments, guard):
    if (type(max_segments) is not int or not isinstance(segments, (list, tuple))
            or not 1 <= len(segments) <= max_segments):
        raise ValueError('bounded history segment selection required')
    directories = set()
    for segment in segments:
        guard()
        if not isinstance(segment, dict) or set(segment) != {'directory', 'history'}:
            raise ValueError('exact history segment reference required')
        directory = Path(segment['directory'])
        if not directory.is_absolute() or directory.resolve(strict=True) != directory or directory in directories:
            raise ValueError('distinct owned history segment directories required')
        directories.add(directory)
        expected = segment['history']
        if not isinstance(expected, dict):
            raise ValueError('bound history references required')
        yield HistoryStore(directory, read_only=True), expected


def read_segmented_as_known(segments, *, max_segments, keys, as_of, known_at, policy=None, guard,
                            last_membership=None):
    """Read exact ledger watermarks with one result limit across the selected segments."""
    options = dict(policy or {})
    limit = options.get('limit', 512)
    if type(limit) is not int or not 1 <= limit <= 4096:
        raise ValueError('bounded history read required')

    result = []
    seen_ids = set()
    seen_sources = set()
    for index, (reader, expected) in enumerate(_bound_history_segments(segments, max_segments, guard)):
        remaining = limit - len(result)
        membership = last_membership if index == len(segments) - 1 else None
        rows = reader.read_as_known(keys=keys, as_of=as_of, known_at=known_at,
                                    policy={**options, 'limit': max(1, remaining)}, expected_history=expected,
                                    member_ids=membership, guard=guard)
        if len(rows) > remaining:
            raise ValueError('history coverage exceeds requested bound')
        for row in rows:
            identifier = row.get('fact_id') or row['event_id']
            if identifier in seen_ids:
                raise ValueError('duplicate original in selected history segments')
            source = _source_key(row, 'fact' if 'fact_id' in row else 'action')
            if source is not None:
                if source in seen_sources:
                    raise ValueError('duplicate source identity in selected history segments')
                seen_sources.add(source)
            seen_ids.add(identifier)
            result.append(row)
    guard()
    result.sort(key=lambda row: (clock(row['event_at']), clock(row['available_at']),
                                 row.get('fact_id') or row['event_id']))
    return result


def _collect_segment_originals(reader, db, event_ids, source_keys, by_id, by_source, guard):
    if event_ids:
        placeholders = ','.join('?' for _ in event_ids)
        for (identifier,) in db.execute(f'SELECT id FROM facts WHERE id IN ({placeholders})', event_ids):
            guard()
            if identifier in by_id:
                raise ValueError('duplicate original in selected history segments')
            by_id[identifier] = reader._read_original(identifier)[0]
    if source_keys:
        placeholders = ','.join('?' for _ in source_keys)
        for source, identifier in db.execute(
                f'SELECT source_key,event_id FROM source_keys WHERE source_key IN ({placeholders})', source_keys):
            guard()
            if source in by_source:
                raise ValueError('duplicate source identity in selected history segments')
            value, _, kind = reader._read_original(identifier)
            if _source_key(value, kind) != source:
                raise ValueError('history index source identity differs from original')
            by_source[source] = value


def lookup_segmented_originals(segments, *, max_segments, event_ids, source_keys, guard):
    """Resolve original correction parents and source identities across retained ledgers."""
    for identities in (event_ids, source_keys):
        if (not isinstance(identities, (list, tuple)) or len(identities) > 256
                or any(not _digest(identifier) for identifier in identities)):
            raise ValueError('bounded history identity lookup required')
    if not event_ids and not source_keys:
        raise ValueError('history identity lookup requires at least one identity')

    by_id = {}
    by_source = {}
    for reader, expected in _bound_history_segments(segments, max_segments, guard):
        with reader._lock(exclusive=False), reader._connection() as db:
            db.execute('BEGIN')
            if reader._references(db) != expected:
                raise ValueError('history segment differs from its bound references')
            guard()
            _collect_segment_originals(reader, db, event_ids, source_keys, by_id, by_source, guard)
    guard()
    return dict(event_ids=by_id, source_keys=by_source)


def _fact_records(facts):
    if not isinstance(facts, list) or len(facts) > 256:
        raise ValueError('bounded history fact batch required')
    records = [_validated(fact) for fact in facts]
    if any(kind != 'fact' for _, _, _, kind in records):
        raise ValueError('fact entry point required')
    return records


def _requires_action_source(event):
    from .action_history import OPERATOR_MAPPING
    from .feeder_action_history import OWNER as FEEDER_OWNER, MAPPING as FEEDER_MAPPING
    from .night_load_action_history import OWNER as NIGHT_LOAD_OWNER, MAPPING as NIGHT_LOAD_MAPPING

    return (event['mapping_epoch'] in (THERMAL_REPORT_MAPPING, NIGHT_LOAD_MAPPING, FEEDER_MAPPING, OPERATOR_MAPPING)
            or event['owner_id'] in ('thermal_journal', NIGHT_LOAD_OWNER, FEEDER_OWNER))


def _validate_action_source(event, raw):
    from .action_history import _thermal_journal_event, _operator_event, OPERATOR_MAPPING
    from .night_load_action_history import MAPPING as NIGHT_LOAD_MAPPING, replay_night_load_owner_receipt

    from .feeder_action_history import MAPPING as FEEDER_MAPPING, replay_feeder_owner_receipt

    mapping = event['mapping_epoch']
    label = {OPERATOR_MAPPING: 'operator', NIGHT_LOAD_MAPPING: 'Night Load', FEEDER_MAPPING: 'feeder'}.get(mapping, 'thermal')
    try:
        if not 0 < len(raw) <= MAX_ACTION_ORIGINAL or sha256(raw).hexdigest() != event['source_ref']:
            raise ValueError('source bounds or digest differ')
        source = loads(raw)
        if canonical(source) != raw:
            raise ValueError('private source must be canonical')
        if mapping == OPERATOR_MAPPING:
            candidates = (_operator_event(source),)
        elif mapping == NIGHT_LOAD_MAPPING:
            candidates = replay_night_load_owner_receipt(source)
        elif mapping == FEEDER_MAPPING:
            candidates = (replay_feeder_owner_receipt(source),)
        else:
            candidates = (_thermal_journal_event(source, event['supersedes_event_id']),)
        if event not in candidates:
            raise ValueError('source replay differs')
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f'retained {label} action original differs') from error


def _action_record(event, source_original):
    record = _validated(event)
    value, _, _, kind = record
    if kind != 'action':
        raise ValueError('action entry point required')
    if _requires_action_source(value):
        raw = canonical(source_original)
        _validate_action_source(value, raw)
        return record, raw
    if source_original is not None:
        raise ValueError('unsupported private action original')
    return record, None


def _append_segmented(records, *, active, retained, max_segments, guard, action_source=None):
    event_ids = set()
    source_keys = set()
    for value, identifier, _, kind in records:
        event_ids.add(identifier)
        parent = value.get('supersedes_id') if kind == 'fact' else value['supersedes_event_id']
        if parent is not None:
            event_ids.add(parent)
        source = _source_key(value, kind)
        if source is not None:
            source_keys.add(source)

    by_id = {}
    by_source = {}
    active_directory = active.directory.resolve(strict=True)
    with ExitStack() as predecessors:
        for reader, expected in _bound_history_segments(retained, max_segments, guard):
            if reader.directory == active_directory:
                raise ValueError('active ledger cannot also be a retained history segment')
            predecessors.enter_context(reader._lock(exclusive=False))
            db = predecessors.enter_context(reader._connection())
            db.execute('BEGIN')
            if reader._references(db) != expected:
                raise ValueError('history segment differs from its bound references')
            _collect_segment_originals(reader, db, sorted(event_ids), sorted(source_keys), by_id, by_source, guard)
        guard()
        return active._append_many(records, guard, inherited_ids=by_id, inherited_sources=by_source,
                                   action_source=action_source)


def append_segmented_facts(facts, *, active, retained, max_segments, guard):
    """Append a batch to the active ledger while holding exact retained ancestors read-only."""
    records = _fact_records(facts)
    return _append_segmented(records, active=active, retained=retained, max_segments=max_segments,
                             guard=guard) if records else []


def append_segmented_action_event(event, *, active, retained, max_segments, guard, source_original=None):
    record, raw = _action_record(event, source_original)
    return _append_segmented([record], active=active, retained=retained,
                             max_segments=max_segments, guard=guard, action_source=raw)[0]


def append_fact(fact,*,store,guard):return store.append_fact(fact,guard=guard)
def read_as_known(*,store,keys,as_of,known_at,policy):return store.read_as_known(keys=keys,as_of=as_of,known_at=known_at,policy=policy)
