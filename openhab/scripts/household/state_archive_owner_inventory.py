"""Complete optimistic filesystem census of the existing calibrated owner.

Byte custody only: no lifecycle, semantic replay, consumer or collection claim.
"""
from pathlib import Path
import os,re
from collections import Counter
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_archive_runtime import RuntimeFiles
from .state_archive_catalog import signature,MAX_FILE,MAX_TOTAL
from .state_archive_ownership import CALIBRATED,HASH
from household_observation import _directory,_private_file


from component_household_capacity import archive_limits


def capture_calibrated_owner(store,*,guard=lambda:None,archive_policy=None):
    maximum_entries,_=archive_limits(archive_policy)
    root=Path(store)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError('resolved original owner required')
    _directory(root);directories={str(root):signature(root)};files=RuntimeFiles(guard);counts=Counter();sizes=Counter();paths=[];entries=0
    def scan(folder,bucket=None):
        nonlocal entries
        with os.scandir(folder) as stream:
            for entry in stream:
                guard();entries+=1
                if entries>maximum_entries:raise ValueError('existing owner entry budget exhausted')
                path=Path(entry.path)
                if path.resolve()!=path:raise ValueError('literal owner path required')
                if entry.is_dir(follow_symlinks=False):
                    if bucket is not None or entry.name not in CALIBRATED:raise ValueError('existing one-level owner namespace required')
                    _directory(path);directories[str(path)]=signature(path);scan(path,entry.name)
                elif entry.is_file(follow_symlinks=False):paths.append((path,bucket))
                else:raise ValueError('regular owner original required')
    scan(root)
    for path,bucket in sorted(paths):
        guard();before=signature(path);raw=_private_file(path,MAX_FILE)[0]
        if signature(path)!=before:raise ValueError('owner original changed before hashing')
        node=files.add(path,sha256(raw).hexdigest(),role='owner_inventory_original',maximum=MAX_FILE,private=True)
        if node['signature']!=before:raise ValueError('owner original changed during hashing')
        known=bucket in CALIBRATED and any(re.fullmatch(HASH+re.escape(suffix),path.name) for suffix in CALIBRATED[bucket])
        kind='recognized_immutable_archive' if known else 'protected_owner_control_or_unknown'
        node['owner_relative_path']=str(path.relative_to(root));node['owner_classification']=kind;counts[kind]+=1;sizes[kind]+=node['bytes']
    files.verify()
    for name,sig in directories.items():
        guard()
        if signature(Path(name))!=sig:raise ValueError('owner namespace changed during inventory')
    result=dict(schema='earthship-calibrated-owner-inventory/v1',store=str(root),directories=directories,objects=list(files.rows.values()),roots={},
        entries=entries,total_bytes=files.total,counts=dict(counts),bytes_by_classification=dict(sizes),file_inventory_complete=True,
        semantic_dependencies_qualified=False,live_consumer_inventory_qualified=False,reader_leases_qualified=False,lifecycle_qualified=False,
        execution_authorized=False,automatic_actuation=False)
    result['inventory_id']=identity(result)
    if len(canonical(result))>MAX_FILE or files.total>MAX_TOTAL:raise ValueError('bounded owner inventory required')
    return loads(canonical(result))
