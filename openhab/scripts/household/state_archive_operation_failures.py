"""Literal model-failure evidence roots; no lifecycle or replay authority."""
from pathlib import Path
import re
from .codec import canonical,identity
from .state_archive_runtime import RuntimeFiles,_json
from .state_fields import clock
from .state_retention import plan_retention


def bind_operation_failure(*,owner_store,record_path,record_sha256,now,guard=lambda:None):
    owner=Path(owner_store);path=Path(record_path)
    if not owner.is_absolute() or owner.resolve()!=owner or path.parent!=owner/'outcomes' or path.resolve()!=path or path.name!=record_sha256+'.model-operation-failure-v1.json':raise ValueError('literal failure original required')
    files=RuntimeFiles(guard);node=files.add(path,record_sha256,role='model_operation_failure_original',maximum=32768,private=True);v=_json(files,path)
    fields='schema recorded_at mode producer_root interpreter error_type returncode request_path request_bytes request_sha256 result diagnostic lifecycle_qualified execution_authorized automatic_actuation failure_id'.split()
    if (set(v)!=set(fields) or v['schema']!='earthship-model-operation-failure/v1' or v['failure_id']!=identity({k:x for k,x in v.items() if k!='failure_id'})
            or v['mode'] not in ('origin','score') or any(v[k] is not False for k in ('lifecycle_qualified','execution_authorized','automatic_actuation'))
            or clock(v['recorded_at'])>clock(now) or type(v['request_bytes']) is not int or not 0<=v['request_bytes']<=16*1024**2
            or not isinstance(v['diagnostic'],str) or len(v['diagnostic'])>8192):raise ValueError('bounded original failure contract required')
    request=Path(v['request_path']);match=re.fullmatch(r'\.model-request-([a-f0-9]{32})\.json',request.name)
    if request.parent!=owner/'outcomes' or request.resolve()!=request or not match:raise ValueError('literal original failure request required')
    original=files.add(request,v['request_sha256'],role='failed_model_request_original',maximum=16*1024**2,private=True)
    if original['bytes']!=v['request_bytes']:raise ValueError('original failure request size differs')
    children=[original['id']]
    if v['result'] is not None:
        ref=v['result']
        if (not isinstance(ref,dict) or set(ref)!={'path','bytes','bytes_sha256','status'} or ref['status']!='retained_original'
                or Path(ref['path']).resolve()!=Path(ref['path']) or ref['path']!=str(request.with_name('.model-result-'+match[1]+'.json')) or type(ref['bytes']) is not int or not 0<=ref['bytes']<=5*1024**2):raise ValueError('qualified original failure result required')
        result=files.add(Path(ref['path']),ref['bytes_sha256'],role='failed_model_result_original',maximum=5*1024**2,private=True)
        if result['bytes']!=ref['bytes']:raise ValueError('original failure result size differs')
        children.append(result['id'])
    node['dependencies']=sorted(children);files.verify()
    proof=dict(schema='earthship-operation-failure-root-binding/v1',owner_store=str(owner),record_path=str(path),record_sha256=record_sha256,
        objects=list(files.rows.values()),roots={'explanation':[node['id']]},total_bytes=files.total,
        runtime_originals_qualified=False,numerical_replay_executed=False,namespace_inventory_complete=False,
        live_consumer_inventory_qualified=False,lifecycle_qualified=False,execution_authorized=False,automatic_actuation=False)
    proof['binding_id']=identity(proof);return proof


def protected_operation_failure_plan(binding,*,now,guard=lambda:None):
    if binding.get('binding_id')!=identity({k:v for k,v in binding.items() if k!='binding_id'}):raise ValueError('original failure proof required')
    repeated=bind_operation_failure(owner_store=binding['owner_store'],record_path=binding['record_path'],record_sha256=binding['record_sha256'],now=now,guard=guard)
    if canonical(repeated)!=canonical(binding):raise ValueError('original failure proof differs')
    plan=plan_retention([dict(id=n['id'],bytes=n['bytes'],dependencies=n['dependencies'],retain_until=None) for n in repeated['objects']],roots=repeated['roots'],now=now)
    plan.update(binding_id=binding['binding_id'],execution_authorized=False,lifecycle_qualified=False)
    plan.pop('plan_id');plan['plan_id']=identity(plan);return plan
