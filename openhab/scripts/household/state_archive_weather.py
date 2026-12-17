"""Resolve embedded weather-evidence claims to literal archived originals.

Lossless decoding and original public-view validation are custody checks; they
are not a new weather selection, model inference or a numerical cold replay.
"""
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_archive_catalog import revalidate,signature,MAX_FILE,MAX_TOTAL,SCHEMA as CATALOG_SCHEMA
from .weather_blob_storage import decode,_unpack
from .weather_originals import validate_weather_original
from household_observation import _private_file,_directory
from .state_fields import DIGEST
from .state_storage import MAX_OBJECTS

SCHEMA='earthship-shared-weather-evidence-custody/v1'


def resolve_weather_evidence(catalog,*,evidence_ids=None,guard=lambda:None):
    if evidence_ids is None:revalidate(catalog,guard=guard)
    elif (catalog.get('schema')!=CATALOG_SCHEMA or catalog.get('catalog_id')!=identity({k:v for k,v in catalog.items() if k!='catalog_id'})):
        raise ValueError('original archive catalog identity differs')
    root=Path(catalog['store'])
    if tuple(catalog['directories']['.'][:3])!=_directory(root):raise ValueError('original shared store identity differs')
    rows={r['path']:r for r in catalog['objects']};cache={};read_paths=set();used=set();bytes_read=0;expanded=0;cache_bytes=0
    all_wanted={r['id'] for row in catalog['objects'] for r in row['external_references'] if r['kind']=='weather_evidence'}
    if evidence_ids is None:wanted=all_wanted
    else:
        if (not isinstance(evidence_ids,(list,tuple)) or len(evidence_ids)>MAX_OBJECTS
                or any(not isinstance(pin,str) or not DIGEST.fullmatch(pin) for pin in evidence_ids)
                or len(set(evidence_ids))!=len(evidence_ids) or set(evidence_ids)-all_wanted):raise ValueError('explicit original weather claim subset required')
        wanted=set(evidence_ids)
    desired={path for path,row in rows.items() if path.startswith('weather-originals/') and
        any(r['kind']=='weather_evidence' and r['id'] in wanted for r in row['external_references'])}
    def read(path):
        nonlocal bytes_read,cache_bytes
        guard()
        if path not in rows:raise ValueError('missing cataloged weather original')
        row=rows[path];p=root/path
        read_paths.add(path)
        if signature(p)!=row['signature']:raise ValueError('weather original changed before read')
        if path in cache:return cache[path]
        raw,opened=_private_file(p,MAX_FILE);s=row['signature']
        if opened!=(s[0],s[1],s[2],s[5],s[6],s[7]) or signature(p)!=s or sha256(raw).hexdigest()!=row['bytes_sha256']:raise ValueError('literal weather original differs')
        bytes_read+=len(raw)
        if bytes_read>MAX_TOTAL:raise ValueError('weather custody byte-read budget exhausted')
        if path.startswith('weather-blobs/') and cache_bytes+len(raw)<=MAX_FILE:
            cache[path]=raw;cache_bytes+=len(raw)
        return raw
    views={}
    for row in catalog['objects']:
        candidates=[p for p in row['required_paths'] if p in desired]
        if not row['path'].startswith('objects/') or row['schema']!='earthship-household-state/v1' or not candidates:continue
        key=candidates[0]
        if key not in views:
            views[key]=row['path']
    resolved={};unvalidated=[];objects=[]
    for path,row in sorted(rows.items()):
        if path not in desired:continue
        capsule=loads(read(path));schema=capsule.get('schema');material=[row['id']]
        if schema in ('earthship-cycle-weather-capsule/v2','earthship-cycle-weather-capsule/v3'):
            def blob(pin):
                p='weather-blobs/'+pin+'.json';raw=read(p);material.append(rows[p]['id']);used.add(rows[p]['id']);return raw
            original=decode(capsule,blob)
        elif schema=='earthship-cycle-weather-capsule/v1':
            fields=set('schema weather_id evidence_id uncompressed_bytes original_bytes_sha256 gzip_base64 capsule_id'.split())
            if set(capsule)!=fields or capsule['capsule_id']!=identity({k:v for k,v in capsule.items() if k!='capsule_id'}):raise ValueError('original weather capsule identity differs')
            raw=_unpack(capsule['gzip_base64'])
            if type(capsule['uncompressed_bytes']) is not int or len(raw)!=capsule['uncompressed_bytes'] or sha256(raw).hexdigest()!=capsule['original_bytes_sha256']:raise ValueError('original weather capsule bytes differ')
            original=loads(raw)
        else:raise ValueError('supported original weather capsule required')
        expanded+=capsule['uncompressed_bytes']
        if expanded>MAX_TOTAL:raise ValueError('original weather expansion budget exhausted')
        if (not isinstance(original,dict) or original.get('schema') not in ('earthship-cycle-weather-original/v1','earthship-cycle-weather-original/v2')
                or original.get('evidence_id')!=identity({k:v for k,v in original.items() if k!='evidence_id'})
                or any(original.get(k)!=capsule[k] for k in ('weather_id','evidence_id'))):raise ValueError('embedded original weather identity differs')
        if path in views:
            state=loads(read(views[path]));validate_weather_original(original,state['forecast']['weather'])
        else:unvalidated.append(path)
        pin=original['evidence_id'];resolved.setdefault(pin,[]).extend(material);used.add(row['id'])
        objects.append(dict(evidence_id=pin,capsule_path=path,weather_id=original['weather_id'],public_view_validated=path in views,
            original_bytes_sha256=capsule['original_bytes_sha256'],original_uncompressed_bytes=capsule['uncompressed_bytes']))
    if evidence_ids is None:revalidate(catalog,guard=guard)
    for path in read_paths:
        guard()
        if signature(root/path)!=rows[path]['signature']:raise ValueError('original weather validation input changed')
    result=dict(schema=SCHEMA,catalog_id=catalog['catalog_id'],resolved={k:sorted(set(v)) for k,v in sorted(resolved.items()) if k in wanted},
        unresolved=sorted(wanted-resolved.keys()),not_requested=sorted(all_wanted-wanted),catalog_claims_complete=wanted==all_wanted and not wanted-resolved.keys(),
        originals=objects,unvalidated_public_views=unvalidated,bytes_read=bytes_read,expanded_bytes=expanded,
        physical_original_ids=sorted(used),validation_inputs=[{k:rows[path][k] for k in ('id','path','bytes_sha256','signature')} for path in sorted(read_paths)],
        current_inventory_revalidated=evidence_ids is None,numerical_original_replay_qualified=False,global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['custody_id']=identity(result);return loads(canonical(result))
