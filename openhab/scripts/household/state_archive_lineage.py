"""Literal cross-store custody for shared forecast parents; no numerical replay.

Only the explicitly supplied existing calibrated owner is searched. Native
parents, profiles, packages, calendar packets and backbone originals are opened
through their retained references, never a newer observation or selector.
"""
from pathlib import Path
from hashlib import sha256
import os,stat
from .codec import canonical,loads,identity
from .state_archive_catalog import signature,revalidate,MAX_FILE,MAX_TOTAL
from .state_storage import MAX_OBJECTS,entries
from component_household_capacity import reader_entry_limit
from household_observation import _private_file,_directory

SCHEMA='earthship-shared-forecast-parent-custody/v1'
COMPONENT='.component-energy-v2.json'
EXTENSION='.extended-pv-v2.json'
NATIVE_ENERGY='.household-energy-forecast-v1.json'
NATIVE_PROFILE='.household-profiled-energy-v1.json'
REF_FIELDS={'path','bytes_sha256','document_sha256'}


def _self_identified(v,key):
    if v.get(key)!=identity({k:x for k,x in v.items() if k!=key}):raise ValueError('original document identity differs')


class CustodyReader:
    def __init__(self,guard):
        self.guard=guard;self.rows={};self.identities={};self.frontier=[];self.bytes_read=0

    def read(self,path,*,pin=None,document_pin=None,source=False,depth=0):
        self.guard();path=Path(path)
        if depth>64 or not path.is_absolute() or path.resolve()!=path:raise ValueError('bounded resolved original reference required')
        name=str(path)
        if name in self.rows:
            row=self.rows[name]
            if (pin is not None and row['bytes_sha256']!=pin or document_pin is not None and row['document_sha256']!=document_pin
                    or signature(path)!=row['signature']):raise ValueError('retained original reference changed')
            return row
        if len(self.rows)>=MAX_OBJECTS:raise ValueError('original custody object budget exhausted')
        before=signature(path)
        if source:
            info=path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid not in (0,os.getuid()) or info.st_mode&0o022 or info.st_size>MAX_FILE:raise ValueError('original source-file qualification differs')
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                opened=os.fstat(fd);raw=os.read(fd,MAX_FILE+1);after=os.fstat(fd)
                sig=lambda s:[s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
                if sig(opened)!=before or sig(after)!=before:raise ValueError('opened original source changed')
            finally:os.close(fd)
        else:
            raw,opened=_private_file(path,MAX_FILE)
            if opened!=(before[0],before[1],before[2],before[5],before[6],before[7]):raise ValueError('opened original private file changed')
        if signature(path)!=before or len(raw)!=before[5]:raise ValueError('original custody file changed during read')
        self.bytes_read+=len(raw)
        if self.bytes_read>MAX_TOTAL:raise ValueError('original custody byte-read budget exhausted')
        actual=sha256(raw).hexdigest();value=loads(raw);doc=identity(value)
        if not isinstance(value,dict) or pin is not None and pin!=actual or document_pin is not None and document_pin!=doc:raise ValueError('literal original custody differs')
        if value.get('schema')=='earthship-pv-original-capsule/v1':
            from .pv_original_capsule import decode
            value=decode(raw)
        schema=value.get('schema');row=dict(id=identity(dict(path=name,bytes_sha256=actual)),path=name,bytes=len(raw),bytes_sha256=actual,
            document_sha256=doc,signature=before,schema=schema,dependencies=[],binding={},retain_until=None)
        self.rows[name]=row
        if 'receipt_sha256' in value:
            _self_identified(value,'receipt_sha256');pin_id=value['receipt_sha256'];self.identities.setdefault(pin_id,[]).append(row['id']);row['binding']['receipt_sha256']=pin_id
        if 'backbone_id' in value:_self_identified(value,'backbone_id')
        if schema=='earthship-household-calibrated-energy-receipt/v2':
            c=value['inputs']['context'];self.frontier.append(dict(kind='native_producer',reference=c['producer']))
            self.frontier.append(dict(kind='numerical_environment',environment=c['native_environment'],binary_files=c['native_binary_files']))
        for k in ('calibration_sha256','model_id'):
            if k in value:row['binding'][k]=value[k]
        if isinstance(value.get('context'),dict):
            row['binding']['physical_pins']={k:value['context'][k] for k in ('system_sha256','horizon_sha256','power_policy_sha256') if k in value['context']}
        def link(ref):
            child=self.read(ref['path'],pin=ref['bytes_sha256'],document_pin=ref['document_sha256'],depth=depth+1)
            row['dependencies'].append(child['id'])
        def walk(v,level=0):
            if level>64:raise ValueError('bounded original reference nesting required')
            if isinstance(v,dict):
                if set(v)==REF_FIELDS:link(v);return
                if 'path' in v and 'original_file_sha256' in v:
                    child=self.read(v['path'],pin=v['original_file_sha256'],depth=depth+1);row['dependencies'].append(child['id'])
                for child in v.values():walk(child,level+1)
            elif isinstance(v,list):
                for child in v:walk(child,level+1)
        walk(value)
        if schema=='earthship-household-energy-forecast-receipt/v1':
            i=value['inputs'];p=path.parent/(i['plan_document_sha256']+'.household-model-plan-v6.json')
            child=self.read(p,pin=i['plan_document_sha256'],document_pin=i['plan_document_sha256'],depth=depth+1)
            if child['binding'].get('receipt_sha256')!=i['plan_receipt_sha256']:raise ValueError('original native plan binding differs')
            row['dependencies'].append(child['id'])
        elif schema=='earthship-household-profiled-energy-receipt/v1':
            i=value['inputs'];p=path.parent/(i['original_energy_document_sha256']+NATIVE_ENERGY)
            child=self.read(p,pin=i['original_energy_document_sha256'],document_pin=i['original_energy_document_sha256'],depth=depth+1)
            if child['binding'].get('receipt_sha256')!=i['original_energy_receipt_sha256']:raise ValueError('original profiled energy binding differs')
            row['dependencies'].append(child['id'])
        if schema=='earthship-component-pv-production-profile/v1':
            model=self.read(value['model_path'],pin=value['model_file_sha256'],depth=depth+1);row['dependencies'].append(model['id'])
            if model['binding'].get('calibration_sha256')!=value['calibration_sha256']:raise ValueError('retained selected model binding differs')
            pins=model['binding'].get('physical_pins',{})
            for field,key in (('system_path','system_sha256'),('horizon_path','horizon_sha256'),('power_policy_path','power_policy_sha256')):
                child=self.read(value[field],pin=pins[key],source=True,depth=depth+1);row['dependencies'].append(child['id'])
        row['dependencies']=sorted(set(row['dependencies']))
        if len(row['dependencies'])>64:raise ValueError('original custody dependency bound exhausted')
        return row

    def verify(self):
        for row in self.rows.values():
            self.guard()
            if signature(Path(row['path']))!=row['signature']:raise ValueError('retained custody original changed after read')
        return True


def resolve_forecast_parents(catalog,*,owner_store,native_selections=(),guard=lambda:None):
    revalidate(catalog,guard=guard);reader=CustodyReader(guard);root=Path(owner_store)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError('resolved actual calibrated owner required')
    _directory(root);directory=root/'forecasts';_directory(directory);before=signature(directory)
    wanted={r['id'] for node in catalog['objects'] for r in node['external_references'] if r['kind']=='forecast_parent'}
    scanned=0
    # This inventory covers the calibrated owner's forecasts, independently
    # of the number of referenced originals in the shared custody graph.
    for path in sorted(entries(directory, maximum=reader_entry_limit('forecasts'))):
        guard();scanned+=1
        if path.name.endswith(EXTENSION):
            row=reader.read(path)
            if path.name!=row['bytes_sha256']+EXTENSION:raise ValueError('original extension filename differs')
        elif path.name.endswith(COMPONENT):
            # Discover only literal receipt IDs and original parent IDs. Full
            # custody is followed for the receipts actually named by shared state.
            raw,_=_private_file(path,2*1024**2);reader.bytes_read+=len(raw)
            if reader.bytes_read>MAX_TOTAL:raise ValueError('original custody byte-read budget exhausted')
            value=loads(raw);_self_identified(value,'receipt_sha256')
            if path.name!=sha256(raw).hexdigest()+COMPONENT:raise ValueError('original component filename differs')
            i=value['inputs'];pins={value['receipt_sha256'],i['original_energy_receipt_sha256'],i['plan_receipt_sha256']}
            if wanted & pins:reader.read(path,pin=sha256(raw).hexdigest())
    if signature(directory)!=before:raise ValueError('owner original inventory changed during discovery')
    if not isinstance(native_selections,(tuple,list)) or len(native_selections)>64:raise ValueError('bounded explicit native stage selections required')
    native_scans=[];seen=set()
    for ref in native_selections:
        if not wanted-reader.identities.keys():break
        if not isinstance(ref,dict) or set(ref)!={'stage','deployment_sha256'}:raise ValueError('closed retained native stage pin required')
        stage=Path(ref['stage']);_directory(stage)
        if str(stage) in seen:raise ValueError('unique retained native stage required')
        seen.add(str(stage));manifest_path=stage/'deployment.json';manifest_raw,manifest_sig=_private_file(manifest_path,131072)
        if sha256(manifest_raw).hexdigest()!=ref['deployment_sha256']:raise ValueError('retained native manifest pin differs')
        evidence=stage/'evidence';_directory(evidence);evidence_before=signature(evidence);count=0;used=False
        with os.scandir(evidence) as stream:
            for entry in stream:
                guard();count+=1
                if count>20000:raise ValueError('existing native evidence count budget exhausted')
                suffix=next((s for s in (NATIVE_ENERGY,NATIVE_PROFILE) if entry.name.endswith(s)),None)
                if suffix is None:continue
                path=Path(entry.path);raw,_=_private_file(path,262144);reader.bytes_read+=len(raw)
                if reader.bytes_read>MAX_TOTAL:raise ValueError('original custody byte-read budget exhausted')
                value=loads(raw);_self_identified(value,'receipt_sha256')
                if path.name!=sha256(raw).hexdigest()+suffix:raise ValueError('original native forecast filename differs')
                pins={value['receipt_sha256']}
                if suffix==NATIVE_ENERGY:pins.add(value['inputs']['plan_receipt_sha256'])
                if (wanted-reader.identities.keys()) & pins:
                    reader.read(path,pin=sha256(raw).hexdigest());used=True
                if not wanted-reader.identities.keys():break
        if signature(evidence)!=evidence_before or _private_file(manifest_path,131072)!=(manifest_raw,manifest_sig):raise ValueError('retained native inventory changed during lookup')
        native_scans.append(dict(selection=ref,evidence_signature=evidence_before,entries_examined=count,matched=used))
        if used:
            reader.read(manifest_path,pin=ref['deployment_sha256'])
            reader.frontier.append(dict(kind='native_producer',reference=ref))
    reader.verify();revalidate(catalog,guard=guard)
    resolved={pin:sorted(set(reader.identities[pin])) for pin in sorted(wanted & reader.identities.keys())}
    frontier={identity(v):v for v in reader.frontier}
    rows=sorted(reader.rows.values(),key=lambda r:r['path'])
    result=dict(schema=SCHEMA,catalog_id=catalog['catalog_id'],owner_store=str(root),owner_directory_signature=before,scanned_owner_entries=scanned,
        objects=rows,bytes_read=reader.bytes_read,resolved=resolved,unresolved=sorted(wanted-reader.identities.keys()),native_discovery=native_scans,
        source_frontier=[frontier[k] for k in sorted(frontier)],domain_original_replay_qualified=False,global_consumer_roots_qualified=False,
        execution_authorized=False,automatic_actuation=False)
    result['custody_id']=identity(result);return loads(canonical(result))
