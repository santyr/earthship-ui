"""Dated read-only weather scoring references; no collection/session authority.

A retained registration remains a dependency even when targets expire or an old
scoring scope is inactive. Removing those references needs its own owner policy.
This is literal custody, not numerical score or full weather-lineage replay.
"""
from pathlib import Path
from hashlib import sha256
import sqlite3
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import read_private_file,require_private_directory
from .state_archive_catalog import snapshot_catalog,revalidate,signature,catalog_rows,MAX_FILE
from .shared_weather_emissions import COMMON,DECLARED
from .weather_score_targets import POLICY_ID

CENSUS='earthship-shared-weather-database-census/v1'
PROOF='earthship-shared-weather-retention-roots/v1'
MAX_ROWS=10000
MAX_DATABASE_BYTES=256*1024**2
TABLES={
 'shared_weather_emissions':('id','issue'),
 'shared_weather_targets':('id','emission','row','target','start','kind'),
 'shared_weather_scores':('scope','id','body'),
 'shared_weather_attempts':('scope','id','retry','reason'),
 'shared_weather_recovery':('id','after_name'),
}


def _pin(value):return isinstance(value,str) and DIGEST.fullmatch(value) is not None


def capture_database(database,*,now,guard=lambda:None):
    clock(now);path=Path(database)
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('literal existing weather database required')
    require_private_directory(path.parent);before=signature(path)
    if before[4]!=1 or before[5]>MAX_DATABASE_BYTES:raise ValueError('bounded single-link weather database required')
    # Reuse existing private-file qualification without reading a 256-MiB file.
    import os,stat
    if not stat.S_ISREG(before[2]) or before[3]!=os.getuid() or stat.S_IMODE(before[2])!=0o600:
        raise ValueError('private existing weather database required')
    guard();tables={};total=0;interrupt=[]
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2)
    def progress():
        try:guard();return 0
        except BaseException as error:interrupt.append(error);return 1
    try:
        db.execute('PRAGMA query_only=ON');db.execute('PRAGMA cache_size=-2048');db.set_progress_handler(progress,1000)
        db.execute('BEGIN')
        names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'shared_weather_%'")}
        if names!=set(TABLES):raise ValueError('complete registered weather tables required')
        for name,columns in TABLES.items():
            if tuple(r[1] for r in db.execute('PRAGMA table_info('+name+')'))!=columns:
                raise ValueError('registered weather table columns required')
            rows=[]
            for row in db.execute('SELECT '+','.join(columns)+' FROM '+name+' ORDER BY '+','.join(columns[:2])):
                guard()
                if len(rows)>=MAX_ROWS:raise ValueError('bounded weather consumer rows required')
                value=dict(zip(columns,row));total+=len(canonical(value))
                if total>MAX_FILE:raise ValueError('bounded weather consumer metadata required')
                rows.append(value)
            tables[name]=rows
        if signature(path)!=before:raise ValueError('weather database changed during dated census')
        result=dict(schema=CENSUS,database=str(path),database_signature=before,captured_at=now,tables=tables,
            read_only=True,consistent_snapshot_complete=True,live_session_qualified=False,execution_authorized=False,automatic_actuation=False)
        result['census_id']=identity(result)
        if len(canonical(result))>MAX_FILE:raise ValueError('bounded weather census required')
        return result
    except sqlite3.DatabaseError:
        if interrupt:raise interrupt[0]
        raise
    finally:
        db.set_progress_handler(None,0);db.rollback();db.close()


def _snapshot(census):
    raw=canonical(census)
    if len(raw)>MAX_FILE:raise ValueError('bounded weather census required')
    value=loads(raw)
    if (not isinstance(value,dict) or set(value)!=set('schema database database_signature captured_at tables read_only consistent_snapshot_complete live_session_qualified execution_authorized automatic_actuation census_id'.split()) or
            value['schema']!=CENSUS or value['census_id']!=identity({k:v for k,v in value.items() if k!='census_id'}) or
            value['read_only'] is not True or value['consistent_snapshot_complete'] is not True or
            any(value[k] is not False for k in ('live_session_qualified','execution_authorized','automatic_actuation')) or
            not isinstance(value['tables'],dict) or set(value['tables'])!=set(TABLES)):
        raise ValueError('closed original weather census required')
    clock(value['captured_at'])
    for table,columns in TABLES.items():
        rows=value['tables'][table]
        if not isinstance(rows,list) or len(rows)>MAX_ROWS or any(not isinstance(row,dict) or set(row)!=set(columns) for row in rows):
            raise ValueError('closed bounded weather census rows required')
    return value


def bind_census(census,*,catalog,guard=lambda:None):
    census=_snapshot(census);catalog=snapshot_catalog(catalog);revalidate(catalog,guard=guard)
    tables=census['tables'];rows={r['path']:r for r in catalog_rows(catalog,guard=guard)}
    registrations={};targets={};roots={'score':set(),'cross_store_dependency':set()};receipts={};validation=[]
    for registration in tables['shared_weather_emissions']:
        guard();pin=registration['id'];issue=registration['issue']
        if not _pin(pin) or not _pin(issue) or pin in registrations:raise ValueError('unique original weather registration required')
        registrations[pin]=issue;name='weather-emissions/'+pin+'.json';row=rows.get(name)
        if row is None:raise ValueError('weather consumer reference missing from archive catalog')
        path=Path(catalog['store'])/name
        if signature(path)!=row['signature']:raise ValueError('weather consumer original changed')
        raw=read_private_file(path,MAX_FILE)[0];receipt=loads(raw)
        version=receipt.get('schema');fields=COMMON if version=='earthship-confirmed-shared-weather-emission/v1' else COMMON|DECLARED
        if (signature(path)!=row['signature'] or sha256(raw).hexdigest()!=row['bytes_sha256'] or canonical(receipt)!=raw or
                version not in ('earthship-confirmed-shared-weather-emission/v1','earthship-confirmed-shared-weather-emission/v2') or
                set(receipt)!=fields or receipt['emission_id']!=pin or identity({k:v for k,v in receipt.items() if k!='emission_id'})!=pin or
                receipt['production_issue_id']!=issue or receipt['issued'] is not True or receipt['publication_target']!='household_shared_state' or
                any(receipt[k] is not False for k in ('automatic_actuation','probability_claim','local_coverage_qualified'))):
            raise ValueError('original registered weather receipt differs')
        required=sorted(['objects/'+receipt['state_id']+'.json','weather-originals/'+receipt['weather_id']+'.json'])
        if row['required_paths']!=required:raise ValueError('exact weather consumer dependencies required')
        # Published hourly rows were byte/identity checked above. Only declared
        # scoring rows and the common lineage fields are needed from here on;
        # retain no second full copy of every public forecast in this census.
        receipts[pin]={k:v for k,v in receipt.items() if k!='published_rows'}
        roots['cross_store_dependency'].add(row['id']);validation.append(row['id'])
    # Recovery discovers every not-yet-registered receipt in this namespace.
    # A cursor is an optimization, not evidence that earlier files are unused.
    discovery=[]
    for name,row in rows.items():
        if (Path(name).parent.as_posix()=='weather-emissions' and
                row['schema'] in ('earthship-confirmed-shared-weather-emission/v1','earthship-confirmed-shared-weather-emission/v2') and
                Path(name).stem not in registrations):
            guard();discovery.append(Path(name).stem);roots['cross_store_dependency'].add(row['id'])
    for target in tables['shared_weather_targets']:
        guard();key=target['id'];pin=target['emission'];receipt=receipts.get(pin)
        if not _pin(key) or key in targets or receipt is None or not receipt['schema'].endswith('/v2'):
            raise ValueError('unique declared original weather target required')
        if (key!=identity(dict(issue=registrations[pin],row=target['row'],policy=POLICY_ID)) or
                receipt['score_policy_id']!=POLICY_ID or not any(r['row_sha256']==target['row'] and r['kind']==target['kind'] and r['at']==target['target'] for r in receipt['score_rows']) or
                clock(target['start'])>clock(target['target'])):
            raise ValueError('original predeclared weather target differs')
        targets[key]=target
    seen=set()
    for attempt in tables['shared_weather_attempts']:
        guard();key=(attempt['scope'],attempt['id'])
        if not _pin(attempt['scope']) or key in seen or attempt['id'] not in targets or not isinstance(attempt['reason'],str):
            raise ValueError('original weather attempt target required')
        clock(attempt['retry']);seen.add(key)
    seen=set();external=[]
    for score in tables['shared_weather_scores']:
        guard();key=(score['scope'],score['id']);target=targets.get(score['id'])
        if not _pin(score['scope']) or key in seen or target is None or not isinstance(score['body'],str):
            raise ValueError('original retained weather score target required')
        value=loads(score['body']);receipt=receipts[target['emission']]
        if (canonical(value).decode()!=score['body'] or value.get('schema')!='earthship-confirmed-shared-weather-score/v1' or
                value.get('score_sha256')!=identity({k:v for k,v in value.items() if k!='score_sha256'}) or
                any(value.get(k)!=receipt[k] for k in ('emission_id','state_id','weather_id','evidence_id','score_policy_id')) or
                value.get('row_sha256')!=target['row'] or value.get('issue_sha256')!=receipt['production_issue_id'] or
                value.get('automatic_actuation') is not False or clock(value['assessed_at'])>clock(census['captured_at'])):
            raise ValueError('retained weather score and original receipt differ')
        roots['score'].add(rows['weather-emissions/'+target['emission']+'.json']['id'])
        external.append(dict(score_sha256=value['score_sha256'],observation=value['observation']))
        seen.add(key)
    revalidate(catalog,guard=guard)
    result=dict(schema=PROOF,census_id=census['census_id'],catalog_id=catalog['catalog_id'],captured_at=census['captured_at'],
        roots={k:sorted(v) for k,v in roots.items()},referenced_emission_ids=sorted(registrations),
        recovery_discovery_emission_ids=sorted(discovery),dated_discovery_namespace_complete=True,
        registered_emissions=len(registrations),targets=len(targets),retained_score_revisions=len(seen),
        external_observation_references=external,validation_object_ids=sorted(validation),
        dated_snapshot_only=True,database_shared_archive_references_complete=True,live_consumer_inventory_qualified=False,
        external_observation_custody_qualified=False,domain_original_replay_qualified=False,
        global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['proof_id']=identity(result)
    if len(canonical(result))>MAX_FILE:raise ValueError('bounded weather consumer proof required')
    return result
