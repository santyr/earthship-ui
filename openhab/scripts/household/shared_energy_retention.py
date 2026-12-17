"""Actual shared scorer references for conservative archive retention planning.

Inventory includes every retained shared score revision, not just the current
hourly index. This qualifies this consumer only, never all consumer roots or
permission to delete files.
"""
from pathlib import Path
from component_household_capacity import reader_entry_limit
from hashlib import sha256
from io import BytesIO
import gzip,os,re
from .codec import canonical,loads,identity
from .state_fields import clock
from .state_storage import read_private_file,require_private_directory
from .state_archive_catalog import revalidate as revalidate_catalog,signature,MAX_TOTAL
from .state_confirmation import read_confirmed_state
from .shared_energy_schedule import _index,SUFFIX,INDEX_MAX
from .shared_energy_outcomes import validate_shared_score,MAX_BYTES
from .shared_energy_origin import POPULATION
from .state_archive_exclusion import inventory_owner_lock
from .state_outcome_checkpoint import reference_from_score

SCHEMA='earthship-shared-energy-retention-roots/v1'


def capture(owner_store,*,catalog,now,guard=lambda:None,owner_exclusion=None):
    shared=Path(catalog['store']);owner=Path(owner_store);outcomes=owner/'outcomes'
    require_private_directory(owner);require_private_directory(outcomes);revalidate_catalog(catalog,guard=guard)
    by_path={row['path']:row for row in catalog['objects']};files={};roots={'score':set(),'pending_outcome':set()};states=set();total=0
    with inventory_owner_lock(outcomes/'worker.lock',exclusion=owner_exclusion,shared_store=shared) as lock:
        directory_signature=signature(outcomes)
        def read(path,maximum):
            nonlocal total
            guard();before=signature(path);raw=read_private_file(path,maximum)[0]
            if signature(path)!=before:raise ValueError('shared scorer original changed while reading')
            total+=len(raw)
            if total>MAX_TOTAL:raise ValueError('shared scorer inventory byte bound exceeded')
            files[path.name]=dict(bytes_sha256=sha256(raw).hexdigest(),signature=before)
            return raw
        index_path=outcomes/'shared-index.json';index_raw=None
        if index_path.exists() or index_path.is_symlink():index_raw=read(index_path,INDEX_MAX)
        index=_index(index_path,shared,clock(now))
        if index_raw is not None and canonical(index)!=index_raw:raise ValueError('canonical original shared index required')
        confirmations={}
        def protect(state_id,kind,source=None):
            if state_id not in confirmations:
                confirmations[state_id]=read_confirmed_state(shared,state_id,guard=guard)
            marker,state=confirmations[state_id];states.add(state_id)
            if source is not None:
                bundle=state['forecast']
                if (bundle is None or source['bundle_id']!=bundle['bundle_id'] or source['snapshot_id']!=state['snapshot']['snapshot_id'] or
                        source['input_snapshot_id']!=bundle['input_snapshot_id'] or source['publication_confirmation_id']!=marker['confirmation_id'] or
                        source['publication_confirmed_at']!=marker['confirmed_at'] or source['published_at']!=state['published_at'] or
                        source['original_valid_until']!=bundle['valid_until'] or source['origin']['issued_at']!=bundle['origin']):
                    raise ValueError('shared score and confirmed forecast custody differ')
            for path in ('objects/'+state_id+'.json','state-emissions/'+state_id+'.json'):
                row=by_path.get(path)
                if row is None:raise ValueError('shared consumer reference missing from archive catalog')
                roots[kind].add(row['id'])
        retained={}
        entry_limit=reader_entry_limit('outcomes')
        with os.scandir(outcomes) as entries:
            for i,entry in enumerate(entries):
                guard()
                if i>=entry_limit:raise ValueError('bounded shared scorer namespace required')
                if not entry.name.endswith(SUFFIX):continue
                if not re.fullmatch('[a-f0-9]{64}'+re.escape(SUFFIX),entry.name):raise ValueError('original shared score filename required')
                raw=read(Path(entry.path),MAX_BYTES+65536);pin=sha256(raw).hexdigest()
                if entry.name!=pin+SUFFIX:raise ValueError('retained shared score file bytes differ')
                with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(MAX_BYTES+1)
                if len(expanded)>MAX_BYTES:raise ValueError('bounded expanded shared score required')
                score=validate_shared_score(loads(expanded));source=score['inputs']['forecast_origin']
                if clock(score['inputs']['assessed_at'])>clock(now):raise ValueError('future retained shared score supplied')
                protect(source['state_id'],'score',source)
                files[entry.name]['outcome_reference_id']=identity(reference_from_score('shared_energy',score,pin))
                retained[pin]={k:source[k] for k in ('origin_id','state_id')}
                retained[pin].update(cohort_id=source['origin']['cohort_id'],issued_at=source['origin']['issued_at'])
        for row in index['origins'].values():
            guard();pin=row['score_file_sha256']
            if pin is not None:
                if pin not in retained or any(retained[pin][k]!=row[k] for k in retained[pin]):raise ValueError('indexed original shared score missing or changed')
            if row['retry_after'] is not None or pin is None:protect(row['state_id'],'pending_outcome')
        lock.verify();revalidate_catalog(catalog,guard=guard)
        proof=dict(schema=SCHEMA,forecast_population=POPULATION,owner_store=str(owner),shared_store=str(shared),
            catalog_id=catalog['catalog_id'],assessed_at=now,index_present=index_raw is not None,
            directory_signature=directory_signature,files=files,roots={k:sorted(v) for k,v in roots.items()},
            referenced_state_ids=sorted(states),retained_score_revisions=len(retained),indexed_origins=len(index['origins']),
            consumer_inventory_complete=True,global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
        proof['proof_id']=identity(proof);revalidate(proof,catalog=catalog,guard=guard)
        return proof


def revalidate(proof,*,catalog,guard=lambda:None):
    if (proof.get('schema')!=SCHEMA or proof.get('proof_id')!=identity({k:v for k,v in proof.items() if k!='proof_id'}) or
            proof['catalog_id']!=catalog['catalog_id'] or proof['shared_store']!=catalog['store']):
        raise ValueError('same original shared consumer proof required')
    owner=Path(proof['owner_store']);outcomes=owner/'outcomes';guard()
    require_private_directory(owner);require_private_directory(outcomes)
    if signature(outcomes)!=proof['directory_signature']:raise ValueError('shared scorer directory changed after inventory')
    for name,record in proof['files'].items():
        guard()
        if Path(name).name!=name or signature(outcomes/name)!=record['signature']:raise ValueError('shared scorer original changed after inventory')
    if not proof['index_present'] and ((outcomes/'shared-index.json').exists() or (outcomes/'shared-index.json').is_symlink()):
        raise ValueError('shared scorer index appeared after inventory')
    revalidate_catalog(catalog,guard=guard)
    if signature(outcomes)!=proof['directory_signature']:raise ValueError('shared scorer directory changed during revalidation')
    return True
