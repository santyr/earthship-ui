"""App-owned immutable originals and a disposable SQLite index. Never sensor DB writes."""
import os, sqlite3,secrets,re
from contextlib import contextmanager
from pathlib import Path
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST
from .state_storage import recover_pending_links,entries
from household_observation import _directory, _private_file

MAX_FACT=32768
FACT_KEYS={'schema','key','event_at','available_at','source_ref','value','reason','supersedes_id','fact_id','kind','epoch','unit','valid_until'}
ACTION_KEYS={'event_id','schema','event_kind','episode_id','entity_id','event_at','received_at','available_at','source_ref',
 'source_sequence','recommendation_id','request_id','owner_id','scenario_id','requested_value','confirmed_value',
 'evidence_class','reason_code','supersedes_event_id','mapping_epoch'}
KINDS={'recommendation_issued','acknowledged','request_observed','transport_accepted','feedback_observed','operator_reported','failed','cancelled','expired','manual_change_observed'}
class HistoryStore:
    def __init__(self,directory,*,max_bytes=16*1024*1024):
        self.directory=Path(directory);self.directory.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(self.directory)
        self.originals=self.directory/'originals';self.originals.mkdir(mode=0o700,exist_ok=True);_directory(self.originals)
        self.index=self.directory/'index.sqlite';self.max_bytes=max_bytes
        missing_index=not self.index.exists()
        if missing_index:
            fd=os.open(self.index,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.close(fd)
        self._connect().close()
        originals={p.stem for p in entries(self.originals) if re.fullmatch(r'[a-f0-9]{64}\.json',p.name)}
        with self._connection() as db:indexed={r[0] for r in db.execute('SELECT id FROM facts')}
        if originals!=indexed or any(self.originals.glob('.pending-*')):self.rebuild_index()
    def _connect(self):
        _private_file(self.index,self.max_bytes)
        db=sqlite3.connect(self.index,timeout=1)
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables-{'facts','source_keys'}:
            db.close();raise ValueError('history index belongs to another owner')
        db.execute('CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY, key TEXT, event_at TEXT, available_at TEXT, kind TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS source_keys(source_key TEXT PRIMARY KEY, event_id TEXT)')
        db.commit();return db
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
        with self._connection() as db:
            # Serialize quota and insertion, retaining originals before the rebuildable index.
            db.execute('BEGIN IMMEDIATE')
            recover_pending_links(self.originals,maximum=MAX_FACT)
            guard()
            source_key=None
            if kind=='action':
                source_key=identity([value['owner_id'],value['mapping_epoch'],value['source_sequence']])
                prior=db.execute('SELECT event_id FROM source_keys WHERE source_key=?',(source_key,)).fetchone()
                if prior is not None and prior[0]!=identifier:raise ValueError('original source sequence changed bytes')
            if path.exists():
                if _private_file(path,MAX_FACT)[0]!=encoded:raise ValueError('immutable history differs')
            else:
                if sum(p.stat().st_size for p in entries(self.originals,reserve=1))+len(encoded)>self.max_bytes:raise ValueError('history budget exhausted; retain originals')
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
        return identifier
    def append_fact(self,fact,*,guard=lambda:None):
        v=loads(canonical(fact));identifier=v.get('fact_id');body={k:x for k,x in v.items() if k!='fact_id'}
        if set(v)-FACT_KEYS or v.get('schema')!='earthship-household-history-fact/v1' or identity(body)!=identifier:raise ValueError('closed identified fact required')
        if not isinstance(v.get('key'),str) or not DIGEST.fullmatch(v.get('source_ref','')):raise ValueError('source identity required')
        if clock(v['event_at'])>clock(v['available_at']):raise ValueError('fact availability precedes event')
        return self._append(v,identifier,v['key'],'fact',guard)
    def append_action_event(self,event,*,guard=lambda:None):
        v=loads(canonical(event));identifier=v.get('event_id')
        if set(v)!=ACTION_KEYS or v.get('schema')!='earthship-household-action-event/v1' or v.get('event_kind') not in KINDS:raise ValueError('closed action event required')
        if identity({k:x for k,x in v.items() if k!='event_id'})!=identifier or not DIGEST.fullmatch(v.get('source_ref','')):raise ValueError('original action identity required')
        for key in ('event_at','received_at','available_at'):clock(v[key])
        if clock(v['available_at'])<clock(v['received_at']):raise ValueError('availability precedes receipt')
        if v.get('confirmed_value') is not None and (v['event_kind'] not in ('feedback_observed','manual_change_observed') or v.get('evidence_class')!='physical_feedback'):raise ValueError('physical action cannot be inferred')
        if not isinstance(v.get('entity_id'),str):raise ValueError('explicit entity required')
        return self._append(v,identifier,v['entity_id'],'action',guard)
    def read_as_known(self,*,keys,as_of,known_at,policy=None):
        if not isinstance(keys,list) or not 1<=len(keys)<=256:raise ValueError('bounded history keys required')
        limit=(policy or {}).get('limit',512)
        if type(limit) is not int or not 1<=limit<=4096:raise ValueError('bounded history read required')
        with self._connection() as db:
            rows=db.execute('SELECT id FROM facts WHERE key IN ('+','.join('?' for _ in keys)+') AND event_at<=? AND available_at<=? ORDER BY event_at,available_at,id LIMIT ?',(*keys,clock(as_of).isoformat(),clock(known_at).isoformat(),limit+1)).fetchall()
        if len(rows)>limit:raise ValueError('history coverage exceeds requested bound')
        return [loads(_private_file(self.originals/(row[0]+'.json'),MAX_FACT)[0]) for row in rows]
    def count(self):
        with self._connection() as db:return db.execute('SELECT COUNT(*) FROM facts').fetchone()[0]
    def rebuild_index(self):
        with self._connection() as db:
            db.execute('BEGIN IMMEDIATE')
            recover_pending_links(self.originals,maximum=MAX_FACT)
            db.execute('DELETE FROM facts')
            db.execute('DELETE FROM source_keys')
        for path in sorted(self.originals.glob('*.json')):
            v=loads(_private_file(path,MAX_FACT)[0])
            if 'fact_id' in v:self.append_fact(v)
            else:self.append_action_event(v)

def append_fact(fact,*,store,guard):return store.append_fact(fact,guard=guard)
def read_as_known(*,store,keys,as_of,known_at,policy):return store.read_as_known(keys=keys,as_of=as_of,known_at=known_at,policy=policy)
