"""Read-only custody of declared retained native runtime and binary roots.

Existing deployment/family validators remain authoritative. This inventories
pinned files without importing archived code, fitting, geometry acquisition or
service changes. OS-wide reproducibility and other consumer roots are separate.
"""
from pathlib import Path
from hashlib import sha256
import os,stat
from .codec import canonical,loads,identity
# Runtime custody needs only storage primitives. Importing the catalog
# here also pulls the publication and serving graph into outcome replay.
from .state_storage import MAX_ARCHIVE_BYTES as MAX_TOTAL, MAX_OBJECTS, signature
from household_cycle_deploy import verify_stage
from household_native_family import verify_retained_serving_family
from native_thermal_artifact import LIMITS
from weather_learning.retained_scenarios import _check_binaries
from household_observation import _private_file

SCHEMA='earthship-retained-runtime-root-custody/v2'
BINARY_LIMIT=128*1024**2


class RuntimeFiles:
    def __init__(self,guard):self.guard=guard;self.rows={};self.groups={};self.aliases={};self.directories={};self.total=0

    def directory(self,path):
        self.guard();path=Path(path);sig=signature(path)
        if not stat.S_ISDIR(sig[2]) or path.resolve()!=path:raise ValueError('original runtime directory required')
        if str(path) in self.directories and self.directories[str(path)]!=sig:raise ValueError('runtime directory changed')
        if len(self.directories)>=MAX_OBJECTS:raise ValueError('runtime directory inventory bound exhausted')
        self.directories[str(path)]=sig

    def add(self,path,pin,*,role,maximum,private=False,owners=None):
        self.guard();declared=Path(path)
        if not declared.is_absolute():raise ValueError('absolute retained runtime file required')
        path=declared.resolve()
        if path!=declared:
            before=signature(declared)
            if not stat.S_ISLNK(before[2]) or declared.parent.resolve()!=declared.parent:raise ValueError('original interpreter alias differs')
            target=os.readlink(declared)
            if signature(declared)!=before:raise ValueError('original interpreter alias changed')
            alias=dict(path=str(declared),target=target,resolved=str(path),signature=before)
            if str(declared) in self.aliases and self.aliases[str(declared)]!=alias:raise ValueError('original interpreter alias changed after capture')
            self.aliases[str(declared)]=alias
        if not isinstance(pin,str) or len(pin)!=64 or any(c not in '0123456789abcdef' for c in pin):raise ValueError('original runtime byte pin required')
        name=str(path)
        if name in self.rows:
            row=self.rows[name]
            allowed=(0,os.getuid()) if owners is None else owners
            if (row['bytes_sha256']!=pin or row['bytes']>maximum or signature(path)!=row['signature'] or row['signature'][3] not in allowed
                    or private and (stat.S_IMODE(row['signature'][2])!=0o600 or row['signature'][4]!=1)):raise ValueError('retained runtime reference differs')
            row['roles']=sorted(set([*row['roles'],role]));return row
        if len(self.rows)+len(self.groups)>=MAX_OBJECTS:raise ValueError('retained runtime object budget exhausted')
        before=signature(path);allowed=(0,os.getuid()) if owners is None else owners
        if (not stat.S_ISREG(before[2]) or before[3] not in allowed or before[2]&0o022 or before[5]>maximum
                or private and (stat.S_IMODE(before[2])!=0o600 or before[4]!=1)):
            raise ValueError('original runtime file qualification differs')
        digest=sha256();size=0;fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            s=os.fstat(fd);opened=[s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
            if opened!=before:raise ValueError('opened runtime file differs')
            while raw:=os.read(fd,1024**2):
                self.guard();size+=len(raw)
                if size>maximum:raise ValueError('original runtime byte limit exceeded')
                digest.update(raw)
            s=os.fstat(fd);after=[s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
            if after!=before or signature(path)!=before or size!=before[5]:raise ValueError('runtime original changed during read')
        finally:os.close(fd)
        if digest.hexdigest()!=pin:raise ValueError('runtime original bytes differ')
        self.total+=size
        if self.total>MAX_TOTAL:raise ValueError('retained runtime total byte budget exhausted')
        row=dict(id=identity(dict(path=name,bytes_sha256=pin)),kind='physical_file',path=name,bytes=size,bytes_sha256=pin,signature=before,
            roles=[role],dependencies=[],retain_until=None)
        self.rows[name]=row;return row

    def group(self,kind,label,children):
        children=sorted(set(children))
        if len(children)>64:raise ValueError('retained runtime fanout exceeds graph bound')
        pin=identity(dict(kind=kind,label=label,dependencies=children))
        if len(self.rows)+len(self.groups)>=MAX_OBJECTS:raise ValueError('retained runtime object budget exhausted')
        self.groups[pin]=dict(id=pin,kind=kind,label=label,bytes=0,dependencies=children,retain_until=None)
        return pin

    def verify(self):
        for path,sig in self.directories.items():
            self.guard()
            if signature(Path(path))!=sig:raise ValueError('retained runtime directory changed')
        for row in [*self.rows.values(),*self.aliases.values()]:
            self.guard()
            if signature(Path(row['path']))!=row['signature']:raise ValueError('retained runtime original changed after capture')


def _pinned_bytes(files,path):
    path=Path(path);row=files.rows[str(path.resolve())];raw,opened=_private_file(path,row['bytes']);s=row['signature']
    if opened!=(s[0],s[1],s[2],s[5],s[6],s[7]) or signature(path)!=s or sha256(raw).hexdigest()!=row['bytes_sha256']:raise ValueError('pinned runtime JSON changed')
    return raw


def _json(files,path):
    return loads(_pinned_bytes(files,path))


def resolve_runtime_roots(custody,*,guard=lambda:None):
    if custody.get('custody_id')!=identity({k:v for k,v in custody.items() if k!='custody_id'}):raise ValueError('original custody identity differs')
    frontier=custody['source_frontier']
    if not isinstance(frontier,list) or len(frontier)>64:raise ValueError('bounded declared runtime frontier required')
    files=RuntimeFiles(guard);roots=[];stages=[];environments=[];unresolved=[]
    for claim in frontier:
        guard()
        if claim['kind']=='numerical_environment':
            env,binaries=claim['environment'],claim['binary_files'];_check_binaries(env,binaries)
            children=[files.add(path,pin,role='original_numerical_binary',maximum=BINARY_LIMIT)['id'] for path,pin in sorted(binaries.items())]
            roots.append(files.group('numerical_environment',identity(claim),children));environments.append(identity(claim));continue
        if claim['kind'] not in ('native_producer','retained_native_copy'):raise ValueError('unsupported original runtime frontier kind')
        copied=claim['kind']=='retained_native_copy'
        if copied and (set(claim)!={'kind','reference','original_producer_path_qualified'} or claim['original_producer_path_qualified'] is not False or set(claim['reference'])!={'stage','deployment_sha256'}):raise ValueError('retained copy cannot assert original producer path')
        ref=claim['reference'];stage=Path(ref['stage']);record=verify_stage(stage,expected_deployment_sha256=ref['deployment_sha256'])
        manifest=files.add(stage/'deployment.json',ref['deployment_sha256'],role='native_deployment_manifest',maximum=2*1024**2,private=True)
        if _json(files,stage/'deployment.json')!=record:raise ValueError('verified runtime manifest changed')
        files.directory(stage/'sources')
        for p in (stage/'sources').rglob('*'):
            guard()
            if p.is_dir():files.directory(p)
        source_ids=[]
        for name,pin in sorted(record['source_manifest'].items()):
            relative=Path(name)
            if relative.is_absolute() or '..' in relative.parts:raise ValueError('relative declared staged source required')
            source_ids.append(files.add(stage/'sources'/relative,pin,role='staged_source',maximum=2*1024**2)['id'])
        children=[files.group('staged_source_group',str(stage)+':'+str(i),source_ids[i:i+32]) for i in range(0,len(source_ids),32)]
        for name,pin in record['original_bindings'].items():children.append(files.add(name,pin,role='original_deployment_binding',maximum=2*1024**2,private=name!=record['service_file'])['id'])
        for role,reference in record['native_originals'].items():children.append(files.add(reference['path'],reference['sha256'],role='native_'+role,maximum=LIMITS[role],private=True)['id'])
        for name,key in (('cycle.json','cycle_sha256'),('service.conf','dropin_sha256')):children.append(files.add(stage/name,record[key],role='native_stage_contract',maximum=2*1024**2,private=True)['id'])
        for role,reference in [*record['model_verification'].items(),('score_dispatch',record['score_dispatch'])]:children.append(files.add(reference['path'],reference['sha256'],role='native_verification_or_dispatch',maximum=2*1024**2,private=role!='helper')['id'])
        manifest['dependencies']=sorted(set(children))
        if len(manifest['dependencies'])>64:raise ValueError('native manifest graph fanout exceeds bound')
        family_path=stage.parent/'family';family=verify_retained_serving_family(family_path,expected_deployment_sha256=ref['deployment_sha256'],guard=guard)
        files.directory(family_path)
        family_raw=_private_file(family_path/'family.json',2*1024**2)[0];family_node=files.add(family_path/'family.json',sha256(family_raw).hexdigest(),role='retained_service_family',maximum=2*1024**2,private=True)
        if _json(files,family_path/'family.json')!=family:raise ValueError('verified retained family changed')
        children=[manifest['id']]
        for name,pin in family['file_sha256'].items():
            if Path(name).name!=name:raise ValueError('literal family filename required')
            children.append(files.add(family_path/name,pin,role='retained_service_contract',maximum=2*1024**2,private=True)['id'])
        library=files.add(family['libraries_path'],family['libraries_sha256'],role='native_library_configuration',maximum=8192,private=True);children.append(library['id'])
        config=_json(files,family['libraries_path'])
        from astro_geometry_worker import ROLES,NATIVE_ROOTS,_openhab_uid
        if set(config.get('library_paths',{}))!=ROLES:raise ValueError('original native library roles differ')
        for role,path in sorted(config['library_paths'].items()):
            owners=(0,os.getuid());service=_openhab_uid()
            if service is not None and any(Path(path).is_relative_to(root) for root in NATIVE_ROOTS):owners+= (service,)
            children.append(files.add(path,family['native_library_runtime']['libraries'][role],role='native_library_'+role,maximum=16*1024**2,owners=owners)['id'])
        interpreter=family.get('interpreter')
        if interpreter is None:
            if not copied or family.get('schema')!='earthship-native-thermal-service-family/v2':raise ValueError('original interpreter binding required')
            unresolved.append(dict(kind='historical_interpreter_binding_unrecorded',stage=str(stage),deployment_sha256=ref['deployment_sha256'],original_producer_path_qualified=False))
        else:
            if 'python_path' in ref and (interpreter['path']!=ref['python_path'] or interpreter['sha256']!=ref['python_sha256']):raise ValueError('original interpreter selection differs')
            children.append(files.add(interpreter['path'],interpreter['sha256'],role='native_interpreter',maximum=BINARY_LIMIT)['id'])
        family_node['dependencies']=sorted(set(children))
        if len(family_node['dependencies'])>64:raise ValueError('retained family graph fanout exceeds bound')
        root=files.group(claim['kind'],identity(ref),[manifest['id'],family_node['id']]);roots.append(root)
        if verify_stage(stage,expected_deployment_sha256=ref['deployment_sha256'])!=record:raise ValueError('native runtime changed after capture')
        stages.append(dict(stage=str(stage),deployment_sha256=ref['deployment_sha256'],artifact_sha256=record['artifact_sha256'],runtime_sha256=record['runtime_sha256'],source_files=len(source_ids),root=root,source_kind=claim['kind'],interpreter_declared=interpreter is not None,original_producer_path_qualified=False if copied else None))
    files.verify()
    result=dict(schema=SCHEMA,parent_custody_id=custody['custody_id'],roots=sorted(set(roots)),objects=sorted(files.rows.values(),key=lambda r:r['path']),
        groups=sorted(files.groups.values(),key=lambda r:r['id']),directories=files.directories,interpreter_aliases=sorted(files.aliases.values(),key=lambda r:r['path']),stages=stages,
        environments=sorted(environments),total_bytes=files.total,declared_files_custody_resolved=True,declared_runtime_frontier_resolved=not unresolved,unresolved_runtime_dependencies=unresolved,numerical_original_replay_qualified=False,
        global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['runtime_custody_id']=identity(result);return loads(canonical(result))
