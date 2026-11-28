"""App-owned immutable originals and a disposable SQLite index. Never sensor DB writes."""
import os, sqlite3,secrets,re,fcntl,stat,shutil
from hashlib import sha256
from math import isfinite
from contextlib import contextmanager
from pathlib import Path
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST,KEY,UNITS
from .state_storage import recover_pending_links,entries,MAX_OBJECTS
from household_observation import _directory, _private_file

MAX_FACT=32768
DEFAULT_HISTORY_BYTES = 16 * 1024**2
MAX_HISTORY_PROFILE_BYTES = 32 * 1024**2
MAX_HISTORY_PROFILE_OBJECTS = 32768
HISTORY_CAPACITY_FILE = 'capacity.json'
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

def _history_capacity(directory):
    """Read explicitly provisioned local bounds without adopting another ledger."""
    path = directory / HISTORY_CAPACITY_FILE
    try:
        raw, _ = _private_file(path, 4096)
    except FileNotFoundError:
        return None, None
    value = loads(raw)
    if (not isinstance(value, dict)
            or set(value) != {'schema', 'max_originals', 'max_original_bytes', 'max_index_bytes'}
            or value['schema'] != 'earthship-household-history-capacity/v1'):
        raise ValueError('closed household history capacity profile required')
    if (type(value['max_originals']) is not int
            or not MAX_OBJECTS <= value['max_originals'] <= MAX_HISTORY_PROFILE_OBJECTS
            or any(type(value[key]) is not int or not DEFAULT_HISTORY_BYTES <= value[key] <= MAX_HISTORY_PROFILE_BYTES
                   for key in ('max_original_bytes', 'max_index_bytes'))):
        raise ValueError('household history capacity exceeds bounded profile')
    return raw, value


class HistoryStore:
    def __init__(self,directory,*,max_bytes=None,read_only=False):
        if type(read_only) is not bool:raise ValueError('explicit history access mode required')
        self.read_only=read_only
        self.directory=Path(directory)
        if not read_only:self.directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        _directory(self.directory)
        self.originals=self.directory/'originals'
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
        flags=os.O_RDONLY if self.read_only else os.O_RDWR|os.O_CREAT
        fd=os.open(self.directory/'ledger.lock',flags|os.O_NOFOLLOW,0o600)
        try:
            info=os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o777!=0o600 or info.st_nlink!=1:raise ValueError('private ledger lock required')
            try:fcntl.flock(fd,(fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)|fcntl.LOCK_NB)
            except BlockingIOError:raise ValueError('ledger busy; retry without changing originals') from None
            if _history_capacity(self.directory)[0] != self.capacity_raw:
                raise ValueError('household history capacity changed; reopen the ledger')
            yield
        finally:os.close(fd)
    def _index_state(self,db):
        # Stream exactly the canonical v2 document used by previous readers.
        # Keep row order and punctuation independent of SQLite fetch sizes.
        digest = sha256(b'{"facts":[')
        def digest_rows(cursor):
            count = 0
            while (rows := cursor.fetchmany(256)):
                if count + len(rows) > self.max_objects:
                    raise ValueError('bounded history index required')
                if count:
                    digest.update(b',')
                digest.update(canonical(rows)[1:-1])
                count += len(rows)
            return count

        size = digest_rows(db.execute('SELECT id,key,event_at,available_at,kind FROM facts ORDER BY id LIMIT ?',
                                      (self.max_objects+1,)))
        digest.update(b'],"source_keys":[')
        digest_rows(db.execute('SELECT source_key,event_id FROM source_keys ORDER BY source_key LIMIT ?',
                               (self.max_objects+1,)))
        digest.update(b']}')
        return dict(schema='earthship-household-history-index/v2', index_digest=digest.hexdigest(), record_count=size)
    def _verify_index(self,db):
        expected=loads(_private_file(self.binding,4096)[0]);actual=self._index_state(db)
        originals={p.stem for p in entries(self.originals,maximum=self.max_objects) if re.fullmatch(r'[a-f0-9]{64}\.json',p.name)}
        indexed={r[0] for r in db.execute('SELECT id FROM facts')}
        if expected!=actual or originals!=indexed:raise ValueError('history index differs from retained binding; reopen to rebuild')
        return actual
    def _write_binding(self,value):
        temporary=self.directory/('.index-'+secrets.token_hex(16))
        try:
            fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'wb') as f:f.write(canonical(value));f.flush();os.fsync(f.fileno())
            os.replace(temporary,self.binding)
            fd=os.open(self.directory,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        finally:temporary.unlink(missing_ok=True)
    def _read_original(self,identifier):
        if not _digest(identifier):raise ValueError('history original identifier required')
        raw=_private_file(self.originals/(identifier+'.json'),MAX_FACT)[0];v,actual,key,kind=_validated(loads(raw))
        if actual!=identifier or canonical(v)!=raw:raise ValueError('retained original history bytes differ')
        return v,key,kind
    def _connect(self):
        _private_file(self.index,self.max_index_bytes)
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
        temporary = self.originals / ('.pending-' + secrets.token_hex(16))
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        fd = os.open(self.originals, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _append_many(self, records, guard):
        _directory(self.originals)
        identifiers = []
        usage = None
        binding = None
        updated = False
        with self._lock(exclusive=True):
            with self._connection() as db:
                # Link immutable originals before exposing the disposable index.
                db.execute('BEGIN IMMEDIATE')
                recover_pending_links(self.originals, maximum=MAX_FACT, maximum_entries=self.max_objects)
                self._verify_index(db)
                for value, identifier, key, kind in records:
                    guard()
                    path = self.originals / (identifier + '.json')
                    if kind == 'fact' and value.get('supersedes_id') is not None:
                        original, original_key, original_kind = self._read_original(value['supersedes_id'])
                        if (original_kind != 'fact' or original_key != key
                                or clock(value['available_at']) < clock(original['available_at'])):
                            raise ValueError('correction must retain its original field and knowledge ordering')
                        if (original.get('epoch') is not None and value.get('epoch') is not None
                                and original['epoch'] != value['epoch']):
                            raise ValueError('hardware epoch change is not a correction of an old observation')
                    source_key = _source_key(value, kind)
                    if source_key is not None:
                        prior = db.execute('SELECT event_id FROM source_keys WHERE source_key=?', (source_key,)).fetchone()
                        if prior is not None and prior[0] != identifier:
                            original, _, _ = self._read_original(prior[0])
                            if (kind == 'fact' and _same_fact_version(original, value)
                                    and clock(value['available_at']) >= clock(original['available_at'])):
                                identifiers.append(prior[0])
                                continue
                            raise ValueError('original source sequence changed bytes or backdated availability')
                    encoded = canonical(value)
                    existing = path.exists()
                    if existing:
                        if _private_file(path, MAX_FACT)[0] != encoded:
                            raise ValueError('immutable history differs')
                    else:
                        if usage is None:
                            paths = entries(self.originals, reserve=1, maximum=self.max_objects)
                            usage = len(paths), sum(item.stat().st_size for item in paths)
                        count, used = usage
                        if count >= self.max_objects:
                            raise ValueError('state archive object-count budget exhausted')
                        if used + len(encoded) > self.max_bytes:
                            raise ValueError('history budget exhausted; retain originals')
                        if shutil.disk_usage(self.directory).free < len(encoded) + 32*1024**2:
                            raise ValueError('history disk reserve exhausted')
                    if source_key is not None:
                        db.execute('INSERT OR IGNORE INTO source_keys VALUES(?,?)', (source_key, identifier))
                    db.execute('INSERT OR IGNORE INTO facts VALUES(?,?,?,?,?)',
                               (identifier, key, clock(value['event_at']).isoformat(),
                                clock(value['available_at']).isoformat(), kind))
                    if not existing:
                        self._retain_original(path, encoded)
                        usage = count + 1, used + len(encoded)
                    guard()
                    identifiers.append(identifier)
                    updated = True
                if updated:
                    binding = self._index_state(db)
            if binding is not None:
                self._write_binding(binding)
        return identifiers

    def append_facts(self, facts, *, guard=lambda: None):
        """Append one bounded snapshot with one index verification and write."""
        if not isinstance(facts, list) or len(facts) > 256:
            raise ValueError('bounded history fact batch required')
        records = [_validated(fact) for fact in facts]
        if any(kind != 'fact' for _, _, _, kind in records):
            raise ValueError('fact entry point required')
        return self._append_many(records, guard) if records else []

    def append_fact(self, fact, *, guard=lambda: None):
        return self.append_facts([fact], guard=guard)[0]

    def append_action_event(self, event, *, guard=lambda: None):
        value, identifier, key, kind = _validated(event)
        if kind != 'action':
            raise ValueError('action entry point required')
        return self._append_many([(value, identifier, key, kind)], guard)[0]

    def read_as_known(self,*,keys,as_of,known_at,policy=None):
        if not isinstance(keys,list) or not 1<=len(keys)<=256:raise ValueError('bounded history keys required')
        limit=(policy or {}).get('limit',512)
        if type(limit) is not int or not 1<=limit<=4096:raise ValueError('bounded history read required')
        event_from=(policy or {}).get('event_from')
        lower=clock(event_from) if event_from is not None else None
        if lower is not None and lower>clock(as_of):raise ValueError('history window starts after cutoff')
        result=[]
        with self._lock(exclusive=False),self._connection() as db:
            db.execute('BEGIN');self._verify_index(db)
            clause=' AND event_at>=?' if lower is not None else ''
            bounds=(lower.isoformat(),) if lower is not None else ()
            rows=db.execute('SELECT id,key,event_at,available_at,kind FROM facts WHERE key IN ('+','.join('?' for _ in keys)+') AND event_at<=? AND available_at<=?'+clause+' ORDER BY event_at,available_at,id LIMIT ?',(*keys,clock(as_of).isoformat(),clock(known_at).isoformat(),*bounds,limit+1)).fetchall()
            if len(rows)>limit:raise ValueError('history coverage exceeds requested bound')
            for identifier,key,event,available,kind in rows:
                value,original_key,original_kind=self._read_original(identifier)
                if (key,event,available,kind)!=(original_key,clock(value['event_at']).isoformat(),clock(value['available_at']).isoformat(),original_kind):raise ValueError('history index metadata differs from original')
                if key not in keys or clock(value['event_at'])>clock(as_of) or clock(value['available_at'])>clock(known_at) or (lower is not None and clock(value['event_at'])<lower):raise ValueError('original history is outside information cutoff')
                result.append(value)
        return result
    def count(self):
        with self._lock(exclusive=False),self._connection() as db:return self._verify_index(db)['record_count']
    def references(self):
        with self._lock(exclusive=False),self._connection() as db:
            binding=self._verify_index(db)
            return dict(event_count=binding['record_count'],outcome_count=0,event_watermark=binding['index_digest'],outcome_watermark=None)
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

def append_fact(fact,*,store,guard):return store.append_fact(fact,guard=guard)
def read_as_known(*,store,keys,as_of,known_at,policy):return store.read_as_known(keys=keys,as_of=as_of,known_at=known_at,policy=policy)
