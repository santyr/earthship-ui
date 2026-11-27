"""Dated read-only weather scoring references; no collection/session authority.

A retained registration remains a dependency even when targets expire or an old
scoring scope is inactive. Removing those references needs its own owner policy.
This is literal custody, not numerical score or full weather-lineage replay.
"""
from pathlib import Path
from hashlib import sha256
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
MAX_RECEIPT_CACHE_BYTES=MAX_FILE
TABLES={
 'shared_weather_emissions':('id','issue'),
 'shared_weather_targets':('id','emission','row','target','start','kind'),
 'shared_weather_scores':('scope','id','body'),
 'shared_weather_attempts':('scope','id','retry','reason'),
 'shared_weather_recovery':('id','after_name'),
}


def _pin(value):return isinstance(value,str) and DIGEST.fullmatch(value) is not None


def capture_database(database,*,now,guard=lambda:None):
    clock(now);tables={};total=0
    from .state_sqlite_readonly import readonly_snapshot
    with readonly_snapshot(database,maximum_bytes=MAX_DATABASE_BYTES,guard=guard) as snapshot:
        path=snapshot.database;before=list(snapshot.signature);db=snapshot.connection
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
        result=dict(schema=CENSUS,database=str(path),database_signature=before,captured_at=now,tables=tables,
            read_only=True,consistent_snapshot_complete=True,live_session_qualified=False,execution_authorized=False,automatic_actuation=False)
        result['census_id']=identity(result)
        if len(canonical(result))>MAX_FILE:raise ValueError('bounded weather census required')
    return result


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
    rows={r['path']:r for r in catalog_rows(catalog,guard=guard)}
    return _bind_rows(census,rows=rows,store=catalog['store'],basis_id=catalog['catalog_id'],guard=guard,
        recheck=lambda:revalidate(catalog,guard=guard))


def _bind_rows(census,*,rows,store,basis_id,guard,recheck):
    tables=census['tables']
    registrations={};targets={};roots={'score':set(),'cross_store_dependency':set()};receipts={};validation=[];receipt_bytes=0
    for registration in tables['shared_weather_emissions']:
        guard();pin=registration['id'];issue=registration['issue']
        if not _pin(pin) or not _pin(issue) or pin in registrations:raise ValueError('unique original weather registration required')
        registrations[pin]=issue;name='weather-emissions/'+pin+'.json';row=rows.get(name)
        if row is None:raise ValueError('weather consumer reference missing from archive catalog')
        path=Path(store)/name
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
        retained={k:v for k,v in receipt.items() if k!='published_rows'}
        receipt_bytes+=len(canonical(retained))
        if receipt_bytes>MAX_RECEIPT_CACHE_BYTES:raise ValueError('weather receipt metadata cache bound exceeded')
        receipts[pin]=retained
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
    recheck()
    result=dict(schema=PROOF,census_id=census['census_id'],catalog_id=basis_id,captured_at=census['captured_at'],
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



def _check_inventory(inventory,guard):
    from .state_archive_catalog_pages import CaptureInventoryPages,_binding
    from .state_archive_scan import _verify
    if not isinstance(inventory,CaptureInventoryPages) or not inventory._validated:
        raise ValueError('fully validated retained inventory required for consumer binding')
    object.__setattr__(inventory,'_validated',False)
    m,index,_,_,_=inventory._inputs()
    index,parser_root=_binding(index,m['capture_binding'],guard)
    _verify(index,guard,parser_root=parser_root);inventory._metadata()
    object.__setattr__(inventory,'_validated',True)
    return m,index


def bind_inventory_census(census,*,inventory,guard=lambda:None):
    """Same literal weather rules on a complete typed inventory; no closure upgrade.

    Discovery is complete only for the provided dated capture. New archive files,
    later consumer writes, delivery and global lifecycle authority stay separate.
    """
    census=_snapshot(census);module=Path(__file__);module_signature=signature(module)
    if module_signature[5]>MAX_FILE:raise ValueError('bounded consumer source required')
    module_pin=sha256(module.read_bytes()).hexdigest()
    m,index=_check_inventory(inventory,guard);summary=inventory.summary();store=index['store'];index_id=index['index_id'];del index
    # Consume the complete stream; keep only the emission lookup this consumer
    # uses. No original or required reference is removed from the inventory.
    rows={r['path']:r for r in inventory.iter_rows(guard=guard) if Path(r['path']).parent.as_posix()=='weather-emissions'}
    proof=_bind_rows(census,rows=rows,store=store,basis_id=summary['inventory_id'],guard=guard,
        recheck=lambda:_check_inventory(inventory,guard))
    if signature(module)!=module_signature:raise ValueError('consumer source changed during binding')
    proof.pop('proof_id');proof.pop('catalog_id')
    proof.update(schema='earthship-shared-weather-inventory-roots/v1',inventory_id=summary['inventory_id'],
        inventory_manifest_sha256=sha256(inventory.content).hexdigest(),capture_index_id=index_id,
        consumer_module_sha256=module_pin,receipt_metadata_limit_bytes=MAX_RECEIPT_CACHE_BYTES,internal_paths_closed=summary['internal_paths_closed'],unresolved_originals=summary['unresolved_objects'],
        discovery_inventory_scope='provided_dated_capture',current_archive_namespace_qualified=False)
    proof['proof_id']=identity(proof)
    if len(canonical(proof))>MAX_FILE:raise ValueError('bounded typed weather consumer proof required')
    return proof
