"""Read-only thermal consumer roots and external raw-query dependencies.

All retained score revisions count, including unindexed revisions. This proves
this consumer's inventory only; it never authorizes collection or model claims.
"""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import gzip,os,re
from datetime import timedelta
from .codec import canonical,loads,identity
from .state_fields import clock
from .state_storage import read_private_file,require_private_directory
from .state_archive_catalog import signature,revalidate as revalidate_catalog,MAX_TOTAL
from .shared_thermal_schedule import _index,SUFFIX,INDEX_MAX,read_score
from .shared_thermal_origin import read_shared_thermal_origin,POPULATION,HORIZONS
from .shared_thermal_outcomes import MAX_BYTES,SCHEMA as SCORE_SCHEMA,_queries
from .state_archive_exclusion import inventory_owner_lock
from .state_outcome_checkpoint import reference_from_score

SCHEMA='earthship-shared-thermal-retention-roots/v1'


def capture(config_path,*,catalog,now,guard=lambda:None,owner_exclusion=None):
    config=Path(config_path);guard();config_signature=signature(config)
    raw=read_private_file(config,8192)[0];settings=loads(raw)
    if settings.get('schema')!='earthship-weathernext-thermal-live-config/v2':
        raise ValueError('explicit native serving owner required for thermal inventory')
    owner=Path(settings['evidence_directory']);folder=owner/'shared-thermal-outcomes';lock_path=Path(settings['shared_lock'])
    require_private_directory(owner);require_private_directory(folder);shared=Path(catalog['store'])
    revalidate_catalog(catalog,guard=guard)
    by_path={r['path']:r for r in catalog['objects']};files={};queries={};total=0
    roots={'score':set(),'pending_outcome':set()};origins={}
    with inventory_owner_lock(lock_path,exclusion=owner_exclusion,shared_store=shared) as lock:
        folder_signature=signature(folder);lock_signature=signature(lock_path)
        def read(path,maximum):
            nonlocal total
            guard();before=signature(path);body=read_private_file(path,maximum)[0]
            if signature(path)!=before:raise ValueError('thermal consumer original changed during inventory')
            total+=len(body)
            if total>MAX_TOTAL:raise ValueError('thermal consumer inventory byte bound exceeded')
            files[path.name]=dict(bytes_sha256=sha256(body).hexdigest(),signature=before)
            return body
        index_path=folder/'index.json';index_raw=None
        if index_path.exists() or index_path.is_symlink():index_raw=read(index_path,INDEX_MAX)
        index=_index(index_path,shared,clock(now))
        if index_raw is not None and canonical(index)!=index_raw:raise ValueError('canonical thermal index required')
        def protect(state_id,kind,source=None):
            if state_id not in origins:origins[state_id]=read_shared_thermal_origin(shared,state_id,guard=guard)
            if source is not None and source!=origins[state_id]:raise ValueError('thermal score and original forecast differ')
            for name in ('objects/'+state_id+'.json','state-emissions/'+state_id+'.json'):
                if name not in by_path:raise ValueError('thermal reference missing from archive catalog')
                roots[kind].add(by_path[name]['id'])
        retained={}
        with os.scandir(folder) as entries:
            for n,entry in enumerate(entries):
                guard()
                if n>=10000:raise ValueError('bounded thermal scorer namespace required')
                if not entry.name.endswith(SUFFIX):continue
                if not re.fullmatch('[a-f0-9]{64}'+re.escape(SUFFIX),entry.name):raise ValueError('original thermal score filename required')
                body=read(Path(entry.path),MAX_BYTES+65536);pin=sha256(body).hexdigest()
                if entry.name!=pin+SUFFIX:raise ValueError('retained thermal score bytes differ')
                with gzip.GzipFile(fileobj=BytesIO(body)) as stream:expanded=stream.read(MAX_BYTES+1)
                if len(expanded)>MAX_BYTES:raise ValueError('bounded expanded thermal score required')
                score=loads(expanded)
                if (set(score)!={'schema','inputs','query_binding','runtime_manifest','output','receipt_sha256'} or
                        score['schema']!=SCORE_SCHEMA or score['receipt_sha256']!=identity({k:v for k,v in score.items() if k!='receipt_sha256'})):
                    raise ValueError('original thermal score receipt required')
                inputs=score['inputs'];source=inputs['forecast_origin'];h=inputs['horizon_hours']
                if type(h) is not int or h not in HORIZONS or clock(inputs['assessed_at'])>clock(now):
                    raise ValueError('original mature thermal score horizon required')
                if clock(inputs['assessed_at'])<clock(source['origin']['by_horizon'][str(h)]['target_at'])+timedelta(minutes=5):
                    raise ValueError('thermal score precedes its target')
                protect(source['state_id'],'score',source)
                row={k:source[k] for k in ('origin_id','state_id')}
                row.update(cohort_id=source['origin']['cohort_id'],issued_at=source['origin']['issued_at'],
                    horizons={str(h):dict(score_file_sha256=pin,retry_after=None)})
                if read_score(folder,row,h)!=score:raise ValueError('retained thermal score binding differs')
                files[entry.name]['outcome_reference_id']=identity(reference_from_score('shared_thermal',score,pin,horizon_hours=h))
                refs=inputs['query_sources']
                query_signatures={r['path']:signature(Path(r['path'])) for r in refs}
                if _queries([r['path'] for r in refs],guard)!=refs:raise ValueError('retained thermal query bytes differ')
                for ref in refs:
                    path=Path(ref['path']);record=dict(bytes_sha256=ref['sha256'],signature=signature(path))
                    if record['signature']!=query_signatures[str(path)]:raise ValueError('thermal query changed during inventory')
                    if str(path) not in queries:
                        total+=record['signature'][5]
                        if len(queries)>=10000 or total>MAX_TOTAL:raise ValueError('thermal query inventory bound exceeded')
                    if str(path) in queries and queries[str(path)]!=record:raise ValueError('thermal query dependency changed')
                    queries[str(path)]=record
                retained[pin]=(row,h)
        for row in index['origins'].values():
            guard();protect(row['state_id'],'pending_outcome' if any(j['retry_after'] is not None for j in row['horizons'].values()) else 'score')
            source=origins[row['state_id']]
            if (row['origin_id']!=source['origin_id'] or row['cohort_id']!=source['origin']['cohort_id'] or row['issued_at']!=source['origin']['issued_at']):
                raise ValueError('thermal index and original forecast differ')
            for h,job in row['horizons'].items():
                pin=job['score_file_sha256']
                if pin is None:continue
                if pin not in retained:raise ValueError('indexed original thermal score missing')
                retained_row,retained_h=retained[pin]
                if retained_h!=int(h) or any(retained_row[k]!=row[k] for k in ('origin_id','state_id','cohort_id','issued_at')):
                    raise ValueError('indexed thermal score origin differs')
        lock.verify();revalidate_catalog(catalog,guard=guard)
        proof=dict(schema=SCHEMA,forecast_population=POPULATION,config_path=str(config),config_signature=config_signature,
            config_sha256=sha256(raw).hexdigest(),owner_store=str(owner),shared_lock=str(lock_path),lock_signature=lock_signature,
            shared_store=str(shared),catalog_id=catalog['catalog_id'],assessed_at=now,index_present=index_raw is not None,
            directory_signature=folder_signature,files=files,external_query_files=queries,
            roots={k:sorted(v) for k,v in roots.items()},referenced_state_ids=sorted(origins),
            retained_score_revisions=len(retained),indexed_origins=len(index['origins']),
            consumer_inventory_complete=True,global_consumer_roots_qualified=False,numerical_replay_performed=False,
            external_query_collection_authorized=False,execution_authorized=False,automatic_actuation=False)
        proof['proof_id']=identity(proof);revalidate(proof,catalog=catalog,guard=guard)
        return proof


def revalidate(proof,*,catalog,guard=lambda:None):
    if (proof.get('schema')!=SCHEMA or proof.get('proof_id')!=identity({k:v for k,v in proof.items() if k!='proof_id'}) or
            proof['catalog_id']!=catalog['catalog_id'] or proof['shared_store']!=catalog['store']):
        raise ValueError('same original thermal consumer proof required')
    owner=Path(proof['owner_store']);folder=owner/'shared-thermal-outcomes'
    require_private_directory(owner);require_private_directory(folder)
    guard()
    for key,expected in ((proof['config_path'],proof['config_signature']),(proof['shared_lock'],proof['lock_signature'])):
        if signature(Path(key))!=expected:raise ValueError('thermal owner selection changed after inventory')
    if signature(folder)!=proof['directory_signature']:raise ValueError('thermal scorer directory changed after inventory')
    for name,record in proof['files'].items():
        guard()
        if Path(name).name!=name or signature(folder/name)!=record['signature']:raise ValueError('thermal scorer original changed after inventory')
    for name,record in proof['external_query_files'].items():
        guard()
        if signature(Path(name))!=record['signature']:raise ValueError('thermal query original changed after inventory')
    if not proof['index_present'] and ((folder/'index.json').exists() or (folder/'index.json').is_symlink()):
        raise ValueError('thermal index appeared after inventory')
    revalidate_catalog(catalog,guard=guard)
    if signature(folder)!=proof['directory_signature']:raise ValueError('thermal scorer directory changed during revalidation')
    return True
