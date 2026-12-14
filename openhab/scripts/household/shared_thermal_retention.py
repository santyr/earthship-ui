"""Read-only thermal consumer roots and external raw-query dependencies.

All retained score revisions count, including unindexed revisions. This proves
this consumer's inventory only; it never authorizes collection or model claims.
"""
from pathlib import Path
from contextlib import closing,contextmanager,ExitStack
from tempfile import TemporaryDirectory
import sqlite3
import json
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
PAGED_SCHEMA='earthship-shared-thermal-retention-roots/v2'
ROWS = 256
MAX_PAGES = 512
PAGE_BYTES = 2 * 1024**2
QUERY_SCHEMA = 'earthship-shared-thermal-query-pages/v1'


class QueryPages:
    """Bound the Python working set to one page. Preserve exact lexical path order."""
    def __init__(self, db):
        self.db = db
        db.execute('pragma page_size=4096')
        db.execute('pragma cache_size=-2048')
        db.execute('pragma max_page_count=65536')
        db.execute('create table queries(path text primary key, record blob not null) without rowid')
        self.count = 0

    def add(self, name, record):
        if len(name.encode()) > 4096:
            raise ValueError('thermal query path exceeds page contract')
        body = canonical(record)
        row = self.db.execute('select record from queries where path=?', (name,)).fetchone()
        if row is not None:
            if row[0] != body:
                raise ValueError('thermal query dependency changed')
            return False
        if self.count >= ROWS * MAX_PAGES:
            raise ValueError('thermal query page inventory bound exceeded')
        self.db.execute('insert into queries values(?,?)', (name, body))
        self.count += 1
        return True

    def items(self):
        for name, raw in self.db.execute('select path,record from queries order by path'):
            yield name, json.loads(raw)

    def manifest(self, guard):
        pages, rows = [], []
        for name, record in self.items():
            guard()
            rows.append([name, record])
            if len(rows) == ROWS:
                pages.append(_page(rows))
                rows = []
        if rows:
            pages.append(_page(rows))
        return dict(schema=QUERY_SCHEMA, query_count=self.count, pages=pages)


def _page(rows):
    raw = canonical(rows)
    if len(raw) > PAGE_BYTES:
        raise ValueError('thermal query page byte bound exceeded')
    return dict(sha256=sha256(raw).hexdigest(), count=len(rows), bytes=len(raw))


@contextmanager
def _scratch():
    with TemporaryDirectory(prefix='thermal-audit-') as root:
        with closing(sqlite3.connect(Path(root)/'queries.sqlite')) as db:
            yield QueryPages(db)


def query_count(proof):
    if proof['schema']==SCHEMA:
        return len(proof['external_query_files'])
    if proof['schema']==PAGED_SCHEMA:
        return proof['external_query_pages']['query_count']
    raise ValueError('unknown thermal query proof')


def _record_queries(queries, refs, guard):
    if not isinstance(refs,list) or not 1<=len(refs)<=64:
        raise ValueError('bounded thermal query references required')
    before={r['path']:signature(Path(r['path'])) for r in refs}
    if _queries([r['path'] for r in refs],guard)!=refs:
        raise ValueError('retained thermal query bytes differ')
    added=0
    for ref in refs:
        name=ref['path']
        record=dict(bytes_sha256=ref['sha256'],signature=signature(Path(name)))
        if record['signature']!=before[name]:
            raise ValueError('thermal query changed during inventory')
        if queries.add(name,record):
            added+=record['signature'][5]
    return added


def _rebuild(queries, folder, proof, guard):
    # The score originals retain the complete membership. Rebuild from those
    # exact bytes rather than trusting mutable scratch or scanning a new index.
    total=0
    for name,record in proof['files'].items():
        guard()
        if name=='index.json':
            continue
        if Path(name).name!=name or not name.endswith(SUFFIX):
            raise ValueError('original thermal score filename required')
        raw=read_private_file(folder/name,MAX_BYTES+65536)[0]
        digest=sha256(raw).hexdigest()
        if digest+SUFFIX!=name or record['bytes_sha256']!=digest:
            raise ValueError('thermal score changed during query replay')
        with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
            expanded=stream.read(MAX_BYTES+1)
        if len(expanded)>MAX_BYTES:
            raise ValueError('bounded expanded thermal score required')
        total+=len(raw)+_record_queries(queries,loads(expanded)['inputs']['query_sources'],guard)
        if total>MAX_TOTAL:
            raise ValueError('thermal query inventory bound exceeded')
    if queries.manifest(guard)!=proof['external_query_pages']:
        raise ValueError('thermal query inventory changed after capture')


def _verify_queries(rows, guard, report):
    for name,record in rows:
        guard()
        path=Path(name)
        if signature(path)!=record['signature']:
            raise ValueError('thermal query original changed after inventory')
        if report is not None and (report==path.parent or path.parent in report.parents or report in path.parent.parents):
            raise ValueError('audit report must be isolated from thermal evidence')




def capture(config_path,*,catalog,now,guard=lambda:None,owner_exclusion=None):
    config=Path(config_path);guard();config_signature=signature(config)
    raw=read_private_file(config,8192)[0];settings=loads(raw)
    if settings.get('schema')!='earthship-weathernext-thermal-live-config/v2':
        raise ValueError('explicit native serving owner required for thermal inventory')
    owner=Path(settings['evidence_directory']);folder=owner/'shared-thermal-outcomes';lock_path=Path(settings['shared_lock'])
    require_private_directory(owner);require_private_directory(folder);shared=Path(catalog['store'])
    revalidate_catalog(catalog,guard=guard)
    by_path={r['path']:r for r in catalog['objects']};files={};total=0
    roots={'score':set(),'pending_outcome':set()};origins={}
    with _scratch() as queries, inventory_owner_lock(lock_path,exclusion=owner_exclusion,shared_store=shared) as lock:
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
                total+=_record_queries(queries,inputs["query_sources"],guard)
                if total>MAX_TOTAL:raise ValueError("thermal query inventory bound exceeded")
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
            directory_signature=folder_signature,files=files,
            roots={k:sorted(v) for k,v in roots.items()},referenced_state_ids=sorted(origins),
            retained_score_revisions=len(retained),indexed_origins=len(index['origins']),
            consumer_inventory_complete=True,global_consumer_roots_qualified=False,numerical_replay_performed=False,
            external_query_collection_authorized=False,execution_authorized=False,automatic_actuation=False)
        if queries.count<=ROWS:
            proof["external_query_files"]=dict(queries.items())
        else:
            proof.update(schema=PAGED_SCHEMA,external_query_pages=queries.manifest(guard))
        proof["proof_id"]=identity(proof)
        _validate(proof,catalog,guard,None,queries)
        return proof


def revalidate(proof,*,catalog,guard=lambda:None,report=None):
    return _validate(proof,catalog,guard,report,None)


def _validate(proof,catalog,guard,report,captured):
    if (proof.get("schema") not in (SCHEMA,PAGED_SCHEMA) or proof.get('proof_id')!=identity({k:v for k,v in proof.items() if k!='proof_id'}) or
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
    with ExitStack() as stack:
        if proof['schema']==SCHEMA:
            queries=proof['external_query_files']
        elif captured is not None:
            queries=captured
        else:
            queries=stack.enter_context(_scratch())
            _rebuild(queries,folder,proof,guard)
        _verify_queries(queries.items(),guard,report)
        revalidate_catalog(catalog,guard=guard)
        # A late catalog check or guard can change an earlier dependency.
        # Repeat the bounded signature sweep without callbacks before returning.
        guard()
        _verify_queries(queries.items(),lambda:None,None)
        for name,record in proof['files'].items():
            if signature(folder/name)!=record['signature']:
                raise ValueError('thermal scorer original changed during revalidation')
        for key in ('config','lock'):
            path=proof['config_path'] if key=='config' else proof['shared_lock']
            if signature(Path(path))!=proof[key+'_signature']:
                raise ValueError('thermal owner selection changed during revalidation')
        if not proof['index_present'] and ((folder/'index.json').exists() or (folder/'index.json').is_symlink()):
            raise ValueError('thermal index appeared after inventory')
        if signature(folder)!=proof['directory_signature']:
            raise ValueError('thermal scorer directory changed during revalidation')
    return True
