"""Read-only filesystem scope for existing immutable archive namespaces.

Recognition establishes neither expiry, complete consumers, reader leases nor
permission to unlink. Runtime/model/configuration paths remain protected.
"""
from pathlib import Path
from collections import Counter
import os,re,stat
from .codec import canonical,loads,identity
from .state_archive_catalog import BUCKETS,signature,MAX_FILE
from household_observation import _directory

HASH=r'[a-f0-9]{64}'
CALIBRATED={
    'forecasts':('.calibrated-energy-v1.json','.component-energy-v2.json','.component-emission-v1.json','.extended-pv-v1.json','.extended-pv-v2.json','.future-pv-backbone-v1.json','.independent-future-pv-v1.json','.multiday-energy-v1.json','.multiday-energy-v2.json','.multiday-retention-v1.json','.multiday-retention-v2.json'),
    'packages':('.source-package.json','.multiday-source-v1.json','.multiday-outcome-source-v1.json'),
    'owners':('.profile.json',),
    'outcomes':('.calibrated-score-v1.json.gz','.calibrated-sample-v1.json','.multiday-outcomes-v1.json.gz','.model-operation-failure-v1.json','.shared-energy-outcome-v1.json.gz'),
}


def classify_archive_ownership(composition,*,shared_store,calibrated_store,thermal_store=None,thermal_lock=None,guard=lambda:None):
    raw=canonical(composition)
    if len(raw)>MAX_FILE or composition.get('composition_id')!=identity({k:v for k,v in composition.items() if k!='composition_id'}):raise ValueError('bounded original custody composition required')
    composition=loads(raw);roots={'shared_state':Path(shared_store),'calibrated_energy':Path(calibrated_store)}
    if (thermal_store is None)!=(thermal_lock is None):raise ValueError('paired existing thermal owner and lock required')
    if thermal_store is not None:roots['thermal']=Path(thermal_store)
    for root in roots.values():
        if not root.is_absolute() or root.resolve()!=root:raise ValueError('resolved existing archive owner root required')
        _directory(root)
    if any(a!=b and (roots[a].is_relative_to(roots[b]) or roots[b].is_relative_to(roots[a])) for a in roots for b in roots):raise ValueError('disjoint archive owner roots required')
    directories={};locks={};observed={};result={};counts=Counter();physical_paths={}
    def directory(path):
        guard();_directory(path);sig=signature(path)[:4];name=str(path)
        if name in directories and directories[name]!=sig:raise ValueError('archive owner directory identity changed')
        directories[name]=sig
    for root in roots.values():directory(root)
    lock_paths={'shared_state':[roots['shared_state']/'publication.lock'],
        'calibrated_energy':[roots['calibrated_energy']/'outcomes/worker.lock',roots['calibrated_energy']/'worker.lock']}
    if thermal_store is not None:lock_paths['thermal']=[Path(thermal_lock)]
    for owner,paths in lock_paths.items():
        locks[owner]=[]
        for path in paths:
            directory(path.parent);sig=signature(path)
            if not stat.S_ISREG(sig[2]) or stat.S_IMODE(sig[2])!=0o600 or sig[3]!=os.getuid() or sig[4]!=1 or path.resolve()!=path:raise ValueError('existing private owner lock required')
            locks[owner].append(dict(path=str(path),signature=sig))
    for partition in composition['partitions']:
        for row in partition['nodes']:
            guard();node_id=row['id']
            if node_id in result:raise ValueError('one ownership classification per original required')
            if 'path' not in row:
                if row['bytes']!=0:raise ValueError('physical bytes require literal filesystem custody')
                result[node_id]=dict(classification='virtual_metadata',owner=None,relative_path=None,immutable_namespace=None);counts['virtual_metadata']+=1;continue
            path=Path(row['path'])
            if not path.is_absolute() or path.resolve()!=path or not isinstance(row.get('signature'),list) or len(row['signature'])!=8:raise ValueError('literal original physical path/signature required')
            sig=signature(path)
            if sig!=row['signature'] or not stat.S_ISREG(sig[2]) or sig[5]!=row['bytes']:raise ValueError('original physical custody changed')
            if str(path) in physical_paths and physical_paths[str(path)]!=node_id:raise ValueError('physical path requires explicit original identity binding')
            physical_paths[str(path)]=node_id;observed[str(path)]=sig
            matches=[owner for owner,root in roots.items() if path.is_relative_to(root)]
            classification='protected_external';owner=None;relative=None;bucket=None
            if matches:
                owner=matches[0];relative=path.relative_to(roots[owner]).as_posix();parts=Path(relative).parts
                classification='protected_owner_control_or_unknown'
                if len(parts)==2:
                    bucket,name=parts
                    if owner=='shared_state':allowed=bucket in BUCKETS and re.fullmatch(HASH+r'\.json',name)
                    elif owner=='thermal':allowed=bucket=='shared-thermal-outcomes' and re.fullmatch(HASH+r'\.shared-thermal-outcome-v1\.json\.gz',name)
                    else:allowed=bucket in CALIBRATED and any(re.fullmatch(HASH+re.escape(suffix),name) for suffix in CALIBRATED[bucket])
                    if allowed:
                        directory(path.parent)
                        if sig[3]!=os.getuid() or stat.S_IMODE(sig[2])!=0o600 or sig[4]!=1:raise ValueError('private single-link immutable owner file required')
                        classification='recognized_immutable_archive'
            result[node_id]=dict(classification=classification,owner=owner,relative_path=relative,immutable_namespace=bucket if classification=='recognized_immutable_archive' else None)
            counts[classification]+=1
    # Directory membership may advance through ordinary publication. Only the
    # owner-directory identity is asserted; this is not a namespace inventory.
    for path,sig in directories.items():
        guard()
        if signature(Path(path))[:4]!=sig or Path(path).resolve()!=Path(path):raise ValueError('archive owner directory identity changed')
    for path,sig in observed.items():
        guard()
        if signature(Path(path))!=sig:raise ValueError('physical custody changed after ownership check')
    for rows in locks.values():
        for row in rows:
            if signature(Path(row['path']))!=row['signature']:raise ValueError('archive owner lock changed')
    output=dict(schema='earthship-immutable-archive-ownership-scope/v1',composition_id=composition['composition_id'],owner_roots={k:str(v) for k,v in roots.items()},
        owner_directory_identities=directories,required_locks=locks,lock_order=sorted({r['path'] for values in locks.values() for r in values}),classifications=result,counts=dict(counts),
        original_file_signatures_verified=True,original_file_bytes_rehashed=False,recognized_namespace_scope_qualified=True,namespace_inventory_complete=False,
        filesystem_collection_authority_qualified=False,reader_lease_coverage_qualified=False,lifecycle_qualified=False,global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
    output['ownership_scope_id']=identity(output);encoded=canonical(output)
    if len(encoded)>MAX_FILE:raise ValueError('ownership proof metadata budget exhausted')
    return loads(encoded)
