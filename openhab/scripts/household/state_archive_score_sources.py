"""Resolve declared score runtime pins to literal retained source copies.

No imports from historical roots, code execution, fitting, inference, selection
or deletion. Copy custody is distinct from historical execution-path authority.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
import os,stat,sys
from .codec import canonical,loads,identity
from .evidence import digest
from .state_archive_runtime import RuntimeFiles
from .state_archive_catalog import signature,MAX_TOTAL
from .state_storage import MAX_OBJECTS

SCHEMA='earthship-score-declared-runtime-custody/v1'
VERSION='runtime/python-version'
PYTHON='runtime/python-executable'


def _logical(name):
    if not isinstance(name,str) or not name or len(name)>512:raise ValueError('bounded logical runtime source name required')
    path=PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or path.as_posix()!=name or not name.startswith(('openhab/','scripts/','docs/','companion/earthship_energy/','runtime/')):raise ValueError('relative declared runtime source required')
    if name.startswith('runtime/') and name not in (VERSION,PYTHON,'runtime/America-Denver-zoneinfo'):raise ValueError('unsupported runtime descriptor')
    return name


class Candidates:
    def __init__(self,guard):self.guard=guard;self.rows={};self.bytes_read=0

    def read(self,path,maximum):
        self.guard();path=Path(path)
        if not path.is_absolute() or path.resolve()!=path:raise ValueError('resolved literal source-copy path required')
        name=str(path)
        if name in self.rows:
            row=self.rows[name]
            if signature(path)!=row['signature'] or row['bytes']>maximum:raise ValueError('source-copy candidate changed')
            return row
        if len(self.rows)>=MAX_OBJECTS:raise ValueError('source-copy candidate count exhausted')
        try:before=signature(path)
        except FileNotFoundError:return None
        if not stat.S_ISREG(before[2]) or before[3] not in (0,os.getuid()) or before[2]&0o022 or before[5]>maximum:raise ValueError('bounded protected source-copy candidate required')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK);h=sha256();size=0
        def sig(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
        try:
            if sig(os.fstat(fd))!=before:raise ValueError('opened source-copy candidate differs')
            while raw:=os.read(fd,1024**2):
                self.guard();size+=len(raw);self.bytes_read+=len(raw)
                if size>maximum or self.bytes_read>MAX_TOTAL:raise ValueError('source-copy candidate byte budget exhausted')
                h.update(raw)
            if sig(os.fstat(fd))!=before or signature(path)!=before or size!=before[5]:raise ValueError('source-copy candidate changed during read')
        finally:os.close(fd)
        row=dict(path=name,bytes=size,bytes_sha256=h.hexdigest(),signature=before);self.rows[name]=row;return row


def resolve_score_sources(manifests,*,candidates,guard=lambda:None):
    if not isinstance(manifests,list) or not 1<=len(manifests)<=64 or not isinstance(candidates,dict):raise ValueError('bounded explicit runtime manifests and candidates required')
    names=set();ids=set();consumers=set();key_count=0
    for ref in manifests:
        if not isinstance(ref,dict) or set(ref)!={'manifest_id','manifest','consumers'}:raise ValueError('closed declared runtime reference required')
        manifest=ref['manifest'];mid=ref['manifest_id'];digest(mid)
        if mid in ids or not isinstance(manifest,dict) or not 1<=len(manifest)<=256 or identity(manifest)!=mid:raise ValueError('unique original runtime manifest identity required')
        ids.add(mid);key_count+=len(manifest)
        if key_count>MAX_OBJECTS:raise ValueError('declared runtime key budget exhausted')
        for name,pin in manifest.items():names.add(_logical(name));digest(pin)
        if not isinstance(ref['consumers'],list) or len(ref['consumers'])>MAX_OBJECTS or len(set(ref['consumers']))!=len(ref['consumers']):raise ValueError('bounded unique runtime consumers required')
        for consumer in ref['consumers']:
            digest(consumer)
            if consumer in consumers:raise ValueError('one original runtime per score consumer required')
            consumers.add(consumer)
        if len(consumers)>MAX_OBJECTS:raise ValueError('runtime consumer budget exhausted')
    if set(candidates)-names or VERSION in candidates:raise ValueError('only declared physical runtime candidates permitted')
    for name,paths in candidates.items():
        _logical(name)
        if not isinstance(paths,list) or len(paths)>64 or any(not isinstance(p,str) for p in paths) or len(set(paths))!=len(paths):raise ValueError('bounded explicit source-copy candidates required')
    reader=Candidates(guard);files=RuntimeFiles(guard);resolved={};unresolved={};bindings={};descriptors=[]
    for ref in manifests:
        guard();mid=ref['manifest_id'];manifest=ref['manifest'];matched={};missing=[]
        for name,pin in sorted(manifest.items()):
            if name==VERSION:continue
            maximum=64*1024**2 if name==PYTHON else 2*1024**2
            for path in candidates.get(name,[]):
                row=reader.read(path,maximum)
                if row is None or row['bytes_sha256']!=pin:continue
                node=files.add(path,pin,role='declared_score_source_copy',maximum=maximum)
                if node['signature']!=row['signature']:raise ValueError('matched source copy changed after discovery')
                matched[name]=node['id'];break
            else:missing.append(dict(name=name,bytes_sha256=pin,reason='exact_declared_source_copy_unavailable'))
        if VERSION in manifest:
            value=dict(version=sys.version);binary=matched.get(PYTHON);node=next((r for r in files.rows.values() if r['id']==binary),None)
            if identity(value)!=manifest[VERSION] or node is None or Path(node['path'])!=Path(sys.executable).resolve():
                missing.append(dict(name=VERSION,descriptor_sha256=manifest[VERSION],reason='exact_executing_python_descriptor_unavailable'))
            else:
                descriptor=files.group('python_version_descriptor',identity(value),[binary]);matched[VERSION]=descriptor
                descriptors.append(dict(id=descriptor,value=value,descriptor_sha256=identity(value),interpreter_file_id=binary))
        children=[files.group('score_runtime_source_group',mid+':'+str(i),list(matched.values())[i:i+32]) for i in range(0,len(matched),32)]
        root=files.group('declared_score_runtime_copy',mid,children)
        resolved[mid]=dict(root=root,matched=matched,declared_files_complete=not missing,original_execution_path_qualified=False)
        if missing:unresolved[mid]=missing
        for consumer in ref['consumers']:bindings[consumer]=root
    files.verify()
    if reader.bytes_read+files.total>MAX_TOTAL or sum(len(row['dependencies']) for row in [*files.rows.values(),*files.groups.values()])>65536:raise ValueError('score source custody budget exhausted')
    result=dict(schema=SCHEMA,resolved=resolved,unresolved=unresolved,consumer_bindings=bindings,objects=sorted(files.rows.values(),key=lambda r:r['path']),groups=sorted(files.groups.values(),key=lambda r:r['id']),
        descriptors=descriptors,candidate_files_read=len(reader.rows),candidate_bytes_read=reader.bytes_read,physical_bytes=files.total,declared_manifest_custody_complete=not unresolved,
        original_execution_paths_qualified=False,os_runtime_closure_qualified=False,numerical_original_replay_qualified=False,global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['custody_id']=identity(result);return loads(canonical(result))


def bind_score_source_graph(score_custody,source_custody,*,expected_score_document_sha256):
    """Attach only exact manifest/consumer matches to a detached bounded graph."""
    if identity(score_custody)!=expected_score_document_sha256 or score_custody.get('schema')!='earthship-calibrated-score-history-batch-union/v1':raise ValueError('original historical score graph required')
    if (source_custody.get('custody_id')!=identity({k:v for k,v in source_custody.items() if k!='custody_id'})
            or source_custody.get('schema')!=SCHEMA or source_custody.get('declared_manifest_custody_complete') is not True or source_custody.get('unresolved')):raise ValueError('complete original declared source custody required')
    score=loads(canonical(score_custody));source=loads(canonical(source_custody));expected={};remaining=[]
    for claim in score['source_frontier']:
        if claim['kind']!='score_runtime':remaining.append(claim);continue
        consumer=claim['score_id'];mid=identity(claim['runtime_manifest']);resolved=source['resolved'].get(mid)
        if resolved is None or resolved.get('declared_files_complete') is not True or consumer in expected:raise ValueError('unique exact original score runtime match required')
        expected[consumer]=resolved['root']
    if expected!=source['consumer_bindings']:raise ValueError('original score runtime consumers differ')
    objects=[*score['objects'],*source['objects']];groups=[*score['groups'],*source['groups']];nodes={r['id']:r for r in [*objects,*groups]}
    if len(nodes)!=len(objects)+len(groups) or len(nodes)>MAX_OBJECTS:raise ValueError('bounded nonoverlapping score source graph required')
    descriptors={r['id']:r for r in source['descriptors']}
    for claim in score['source_frontier']:
        if claim['kind']!='score_runtime':continue
        resolved=source['resolved'][identity(claim['runtime_manifest'])];matched=resolved['matched'];reachable=set();pending=[resolved['root']]
        while pending:
            node_id=pending.pop()
            if node_id in reachable:continue
            if node_id not in nodes:raise ValueError('missing declared source dependency')
            reachable.add(node_id);pending.extend(nodes[node_id]['dependencies'])
        if set(matched)!=set(claim['runtime_manifest']) or not set(matched.values())<=reachable:raise ValueError('declared sources are not protected by runtime root')
        for name,pin in claim['runtime_manifest'].items():
            node=nodes[matched[name]]
            if name==VERSION:
                descriptor=descriptors.get(node['id'])
                if descriptor is None or identity(descriptor['value'])!=pin or descriptor['interpreter_file_id']!=matched.get(PYTHON):raise ValueError('original Python descriptor binding differs')
            elif node.get('bytes_sha256')!=pin:raise ValueError('declared score source byte identity differs')
    for consumer,root in expected.items():
        node=nodes.get(consumer)
        if node is None or not node.get('path','').endswith('.calibrated-score-v1.json.gz') or root not in nodes:raise ValueError('literal original score/source roots required')
        node['dependencies']=sorted(set([*node['dependencies'],root]))
    if (sum(r['bytes'] for r in nodes.values())>MAX_TOTAL or sum(len(r['dependencies']) for r in nodes.values())>65536
            or any(len(r['dependencies'])>64 or any(dep not in nodes for dep in r['dependencies']) for r in nodes.values())
            or any(root not in nodes for values in score['roots'].values() for root in values)):raise ValueError('closed bounded score/source dependency graph required')
    result=dict(schema='earthship-score-source-dependency-graph/v1',original_score_document_sha256=expected_score_document_sha256,source_custody_id=source['custody_id'],
        objects=objects,groups=groups,roots=score['roots'],source_frontier=remaining,resolved_score_runtime_consumers=sorted(expected),
        declared_score_manifest_sources_bound=True,original_execution_paths_qualified=False,os_runtime_closure_qualified=False,
        global_consumer_roots_qualified=False,numerical_original_replay_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['custody_id']=identity(result);return loads(canonical(result))
