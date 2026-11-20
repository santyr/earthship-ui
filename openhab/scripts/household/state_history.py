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

class HistoryStore:
    def __init__(self,directory,*,max_bytes=16*1024*1024,read_only=False):
        if type(read_only) is not bool:raise ValueError('explicit history access mode required')
        self.read_only=read_only
        self.directory=Path(directory)
        if not read_only:self.directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        _directory(self.directory)
        self.originals=self.directory/'originals'
        if not read_only:self.originals.mkdir(mode=0o700,exist_ok=True)
        _directory(self.originals)
        if type(max_bytes) is not int or not 1<=max_bytes<=2*1024**3:raise ValueError('bounded history retention required')
        self.index=self.directory/'index.sqlite';self.max_bytes=max_bytes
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
            yield
        finally:os.close(fd)
    def _index_state(self,db):
        rows=db.execute('SELECT id,key,event_at,available_at,kind FROM facts ORDER BY id LIMIT ?', (MAX_OBJECTS+1,)).fetchall()
        sources=db.execute('SELECT source_key,event_id FROM source_keys ORDER BY source_key LIMIT ?', (MAX_OBJECTS+1,)).fetchall()
        if len(rows)>MAX_OBJECTS or len(sources)>MAX_OBJECTS:raise ValueError('bounded history index required')
        return dict(schema='earthship-household-history-index/v2',index_digest=identity({'facts':rows,'source_keys':sources}),record_count=len(rows))
    def _verify_index(self,db):
        expected=loads(_private_file(self.binding,4096)[0]);actual=self._index_state(db)
        originals={p.stem for p in entries(self.originals) if re.fullmatch(r'[a-f0-9]{64}\.json',p.name)}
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
        _private_file(self.index,self.max_bytes)
        db=(sqlite3.connect(self.index.absolute().as_uri()+'?mode=ro',uri=True,timeout=1)
            if self.read_only else sqlite3.connect(self.index,timeout=1))
        try:
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables-{'facts','source_keys'}:raise ValueError('history index belongs to another owner')
            if self.read_only:
                if tables!={'facts','source_keys'}:raise ValueError('complete original history index required for read-only access')
                return db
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
            raw=_private_file(path,self.max_bytes)[0]
            target=self.directory/('.corrupt-index-'+sha256(raw).hexdigest()+'-'+name)
            if target.exists():
                if _private_file(target,self.max_bytes)[0]!=raw:raise ValueError('retained corrupt index differs')
            else:
                if used+len(raw)>self.max_bytes:raise ValueError('corrupt-index evidence budget exhausted')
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
        finally:db.close()
    def _append(self,value,identifier,key,kind,guard):
        encoded=canonical(value)
        if len(encoded)>MAX_FACT:raise ValueError('bounded history original required')
        _directory(self.originals);path=self.originals/(identifier+'.json')
        with self._lock(exclusive=True):
          with self._connection() as db:
            # Serialize quota and insertion, retaining originals before the rebuildable index.
            db.execute('BEGIN IMMEDIATE')
            recover_pending_links(self.originals,maximum=MAX_FACT)
            self._verify_index(db)
            guard()
            if kind=='fact' and value.get('supersedes_id') is not None:
                original,original_key,original_kind=self._read_original(value['supersedes_id'])
                if original_kind!='fact' or original_key!=key or clock(value['available_at'])<clock(original['available_at']):raise ValueError('correction must retain its original field and knowledge ordering')
                if original.get('epoch') is not None and value.get('epoch') is not None and original['epoch']!=value['epoch']:raise ValueError('hardware epoch change is not a correction of an old observation')
            if kind == 'action' and value['supersedes_event_id'] is not None and not path.exists():
                original, original_key, original_kind = self._read_original(value['supersedes_event_id'])
                if (original_kind != 'action' or original_key != key
                        or original['owner_id'] != value['owner_id']
                        or original['mapping_epoch'] != value['mapping_epoch']
                        or clock(value['available_at']) < clock(original['available_at'])):
                    raise ValueError('action correction must preserve entity, owner, mapping epoch and knowledge order')
            source_key=_source_key(value,kind)
            if source_key is not None:
                prior=db.execute('SELECT event_id FROM source_keys WHERE source_key=?',(source_key,)).fetchone()
                if prior is not None and prior[0]!=identifier:
                    original,_,_=self._read_original(prior[0])
                    if kind=='fact' and _same_fact_version(original,value) and clock(value['available_at'])>=clock(original['available_at']):return prior[0]
                    raise ValueError('original source sequence changed bytes or backdated availability')
            if path.exists():
                if _private_file(path,MAX_FACT)[0]!=encoded:raise ValueError('immutable history differs')
            else:
                if sum(p.stat().st_size for p in entries(self.originals,reserve=1))+len(encoded)>self.max_bytes:raise ValueError('history budget exhausted; retain originals')
                if shutil.disk_usage(self.directory).free<len(encoded)+32*1024**2:raise ValueError('history disk reserve exhausted')
                temporary=self.originals/('.pending-'+secrets.token_hex(16))
                try:
                    fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                    with os.fdopen(fd,'wb') as stream:stream.write(encoded);stream.flush();os.fsync(stream.fileno())
                    os.link(temporary,path)
                finally:temporary.unlink(missing_ok=True)
                fd=os.open(self.originals,os.O_RDONLY|os.O_DIRECTORY)
                try:os.fsync(fd)
                finally:os.close(fd)
            guard()
            if source_key is not None:db.execute('INSERT OR IGNORE INTO source_keys VALUES(?,?)',(source_key,identifier))
            db.execute('INSERT OR IGNORE INTO facts VALUES(?,?,?,?,?)',(identifier,key,clock(value['event_at']).isoformat(),clock(value['available_at']).isoformat(),kind))
            binding=self._index_state(db)
          self._write_binding(binding)
        return identifier
    def append_fact(self,fact,*,guard=lambda:None):
        v,identifier,key,kind=_validated(fact)
        if kind!='fact':raise ValueError('fact entry point required')
        return self._append(v,identifier,v['key'],'fact',guard)
    def append_action_event(self,event,*,guard=lambda:None):
        v,identifier,key,kind=_validated(event)
        if kind!='action':raise ValueError('action entry point required')
        return self._append(v,identifier,v['entity_id'],'action',guard)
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
            recover_pending_links(self.originals,maximum=MAX_FACT)
            rows=[];sources={}
            for path in sorted(entries(self.originals)):
                if not re.fullmatch(r'[a-f0-9]{64}\.json',path.name):continue
                value,key,kind=self._read_original(path.stem)
                rows.append((path.stem,key,clock(value['event_at']).isoformat(),clock(value['available_at']).isoformat(),kind))
                source_key=_source_key(value,kind)
                if source_key is not None:
                    if source_key in sources and sources[source_key]!=path.stem:raise ValueError('conflicting retained original source sequence')
                    sources[source_key]=path.stem
            db.execute('DELETE FROM facts')
            db.execute('DELETE FROM source_keys')
            db.executemany('INSERT INTO facts VALUES(?,?,?,?,?)',rows)
            db.executemany('INSERT INTO source_keys VALUES(?,?)',sources.items())
            binding=self._index_state(db)
        self._write_binding(binding)

def append_fact(fact,*,store,guard):return store.append_fact(fact,guard=guard)
def read_as_known(*,store,keys,as_of,known_at,policy):return store.read_as_known(keys=keys,as_of=as_of,known_at=known_at,policy=policy)
