"""Read-only, optimistic inventory of the actual bounded shared-state archive.

Physical objects have path-and-byte identities; semantic IDs can occur in more
than one custody bucket. No expiry policy, consumer completeness or permission
to collect is inferred from a successful filesystem scan.
"""
from .state_storage import OPPORTUNITY_FILES,signature
from pathlib import Path
from hashlib import sha256
import os,re,stat
from .codec import canonical,loads,identity
from .state_storage import MAX_OBJECTS,MAX_ARCHIVE_OBJECTS,entries,MAX_ARCHIVE_BYTES
from .state_retention import plan_retention,ROOT_KINDS
from household_observation import _directory,_private_file

BUCKETS=('objects','weather-originals','weather-emissions','weather-blobs','advice-originals','state-emissions','observation-originals')
MAX_FILE=16*1024**2
MAX_TOTAL=MAX_ARCHIVE_BYTES
# Paged read-only inventory includes aggregate charged originals plus bounded
# uncharged root controls/interrupted evidence. Flat catalogs and local graph
# planning retain MAX_OBJECTS; this does not enlarge producer directories.
MAX_CATALOG_OBJECTS=MAX_ARCHIVE_OBJECTS+MAX_OBJECTS
NAME=re.compile(r'[a-f0-9]{64}\.json')
SCHEMA='earthship-shared-archive-catalog/v2'


def _identified(v,key):
    if not isinstance(v,dict) or v.get(key)!=identity({k:x for k,x in v.items() if k!=key}):
        raise ValueError('original archive document identity differs')


def _summary(bucket,v,stem,*,store=None,guard=lambda:None):
    """Registered custody edges; domain semantics retain their own validators."""
    schema=v.get('schema');deps=[];external=[];historical=[]
    def dep(bucket,pin):
        if not isinstance(pin,str) or not re.fullmatch('[a-f0-9]{64}',pin):raise ValueError('original archive reference required')
        deps.append(bucket+'/'+pin+'.json')
    if bucket=='opportunity':
        from .observation_ready import POINTER as OBSERVATION_POINTER,READY,REQUEST,validate_pointer
        observation_name=stem+'.json' in (READY,REQUEST)
        if observation_name:
            if schema!=OBSERVATION_POINTER:raise ValueError('observation control filename requires its original pointer type')
            validate_pointer(v);dep('weather-blobs',v['request_sha256'])
        else:
            if schema==OBSERVATION_POINTER:raise ValueError('observation pointer requires its original control filename')
            from .forecast_opportunity import POINTER
            if schema!=POINTER or set(v)!=set('schema checkpoint_sha256 pointer_id'.split()):raise ValueError('closed forecast opportunity pointer required')
            _identified(v,'pointer_id');dep('weather-blobs',v['checkpoint_sha256'])
    elif bucket in ('objects','pointer'):
        from .state_contracts import validate_household_state
        validate_household_state(v,now=v['published_at'])
        if bucket=='pointer':dep('objects',v['state_id'])
        elif stem!=v['state_id']:raise ValueError('original state filename differs')
        # Publication compares this identity to the current state; replay does
        # not recursively load its ancestors. Advice retains previous_report.
        if v['previous_state_id'] is not None:
            historical.append('objects/'+v['previous_state_id']+'.json')
        f=v['forecast']
        if f:
            if f.get('weather'):dep('weather-originals',f['weather']['weather_id'])
            from .forecast_originals import STATUS
            if STATUS in f['component_status']:dep('weather-blobs',f['selection_id'])
            embedded={p['product_id'] for p in f['products']}
            for p in f['products']:
                external.extend(('forecast_parent',pin) for pin in p['parent_ids'] if pin not in embedded)
        a=v['advisories']
        if a and 'retained_baseline_comfort_comparison' in a['reasons']:dep('advice-originals',v['state_id'])
        if 'observation_original' in v['component_status']:dep('observation-originals',v['snapshot']['snapshot_id'])
        if 'history_checkpoint' in v['component_status']:
            external.append(('history_checkpoint',v['history']['event_watermark']))
        from .state_outcome_checkpoint import STATUS
        if STATUS in v['component_status']:
            dep('weather-blobs',v['history']['outcome_watermark'])
        external.append(('producer_revision',v['producer_revision']))
    elif bucket=='observation-originals':
        from .observation_originals import validate_marker
        marker=validate_marker(v)
        if marker['snapshot_id']!=stem:raise ValueError('observation original filename differs')
        dep('weather-blobs',marker['retention']['blob_sha256'])
        if marker.get('predecessor_context') is not None:dep('weather-blobs',marker['predecessor_context']['blob_sha256'])
    elif bucket=='weather-originals':
        if schema not in ('earthship-cycle-weather-capsule/v1','earthship-cycle-weather-capsule/v2','earthship-cycle-weather-capsule/v3'):raise ValueError('unsupported weather custody schema')
        _identified(v,'capsule_id')
        if v['weather_id']!=stem:raise ValueError('original weather filename differs')
        refs=v.get('references',[])
        if not isinstance(refs,list) or len(refs)>64:raise ValueError('bounded weather references required')
        for ref in refs:dep('weather-blobs',ref['bytes_sha256'])
        external.append(('weather_evidence',v['evidence_id']))
    elif bucket=='weather-blobs':
        from .weather_blob_storage import _unpack
        if schema!='earthship-weather-original-blob/v1' or set(v)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()):raise ValueError('closed weather blob required')
        raw=_unpack(v['gzip_base64'])
        if type(v['uncompressed_bytes']) is not int or len(raw)!=v['uncompressed_bytes'] or sha256(raw).hexdigest()!=stem or v['bytes_sha256']!=stem:raise ValueError('original weather blob bytes differ')
        try:retained=loads(raw)
        except ValueError:retained={}
        if not isinstance(retained,dict):retained={}
        if retained.get('schema') in ('earthship-frozen-forecast-intake/v1','earthship-frozen-forecast-intake/v2','earthship-frozen-forecast-intake/v3'):
            from .source_handoff import FrozenForecastIntake
            intake=FrozenForecastIntake(raw).to_dict();reference=intake['weather_retention']
            if reference is not None:dep('weather-blobs',reference['blob_sha256'])
            thermal=intake.get('thermal_retention')
            if thermal is not None:
                dep('weather-blobs',thermal['capsule']['blob_sha256'])
                for row in thermal['sources']:dep('weather-blobs',row['blob']['blob_sha256'])
            external.append(('source_handoff',intake['handoff']['handoff_id']))
            external.append(('producer_revision',intake['input_snapshot']['code_revision']))
        elif retained.get('schema') in ('earthship-independent-forecast-preparation/v1','earthship-independent-forecast-preparation/v2','earthship-independent-forecast-preparation/v3','earthship-independent-forecast-preparation/v4'):
            _identified(retained,'preparation_id')
            dep('weather-blobs',retained['input_retention']['blob_sha256'])
            extension=retained.get('extended_pv')
            if extension is not None:
                dep('weather-blobs',extension['inputs']['backbone_input_retention']['blob_sha256'])
                external.append(('independent_future_pv_original',identity(extension['inputs']['backbone'])))
            if retained['weather'] is not None:dep('weather-originals',retained['weather']['weather_id'])
            external.append(('source_qualification',retained['source_qualification']['qualification_id']))
            thermal=retained.get('thermal')
            if thermal is not None:
                external.extend(('thermal_execution_source',pin) for pin in thermal['execution_runtime'].values())
                if thermal.get('handoff') is not None:dep('weather-blobs',thermal['handoff']['blob_sha256'])
        elif retained.get('schema')=='earthship-independent-thermal-preparation/v1':
            _identified(retained,'thermal_id')
            external.append(('thermal_inputs',retained['inputs_id']))
            external.extend(('thermal_execution_source',pin) for pin in retained['execution_runtime'].values())
        elif retained.get('schema') in ('earthship-thermal-result-original/v1','earthship-thermal-result-original/v2'):
            common=retained['schema']=='earthship-thermal-result-original/v2'
            fields=set('schema input_capsule_sha256 thermal_id inputs_id input_snapshot_id source_receipt_sha256 execution_runtime capture_sha256 issued_at capture_published_at computed_at output automatic_actuation'.split())
            if common:fields.update(('weather_parent','weather_input_retention'))
            if (set(retained)!=fields
                    or retained['automatic_actuation'] is not False):raise ValueError('closed original thermal result required')
            dep('weather-blobs',retained['input_capsule_sha256'])
            if common:
                parent=retained['weather_parent'];ref=retained['weather_input_retention']
                from .common_thermal_weather import PARENT_FIELDS,PARENT_SCHEMA,PREFIX_FIELDS
                prefix=parent.get('prefix') if isinstance(parent,dict) else None
                if (not isinstance(parent,dict) or set(parent)!=PARENT_FIELDS or parent['schema']!=PARENT_SCHEMA or
                        parent['parent_id']!=identity({k:v for k,v in parent.items() if k!='parent_id'}) or
                        parent['automatic_actuation'] is not False or not isinstance(prefix,dict) or set(prefix)!=PREFIX_FIELDS or
                        prefix.get('prefix_id')!=identity({k:v for k,v in prefix.items() if k!='prefix_id'}) or
                        parent['thermal_inputs_id']!=retained['inputs_id'] or prefix['input_snapshot_id']!=retained['input_snapshot_id'] or
                        prefix['source_receipt_sha256']!=retained['source_receipt_sha256'] or not isinstance(parent['runtime_manifest'],dict) or
                        not isinstance(ref,dict) or set(ref)!=set('schema inputs_id blob_sha256 blob_signature retained_at receipt_id'.split()) or
                        ref.get('schema')!='earthship-retained-weather-inputs/v1' or ref.get('inputs_id')!=parent['prefix']['inputs_id'] or
                        ref.get('receipt_id')!=identity({k:v for k,v in ref.items() if k!='receipt_id'})):
                    raise ValueError('original common thermal weather handoff required')
                dep('weather-blobs',ref['blob_sha256'])
                external.extend(('thermal_weather_execution_source',pin) for pin in parent['runtime_manifest'].values())
            external.extend(('thermal_execution_source',pin) for pin in retained['execution_runtime'].values())
        elif retained.get('schema')=='earthship-frozen-native-thermal-inputs/v1':
            from .thermal_inputs import FIELDS
            if set(retained)!=FIELDS:raise ValueError('closed thermal input custody required')
            _identified(retained,'inputs_id')
            sources=retained['native_sources']
            if not isinstance(sources,dict) or not 1<=len(sources)<=4:raise ValueError('complete thermal query inventory required')
            for row in sources.values():dep('weather-blobs',row['bytes_sha256'])
            selected=retained['selected_model']
            external.extend([('native_model_artifact',selected['artifact_sha256']),('native_model_runtime',selected['runtime_sha256']),
                ('native_deployment',selected['deployment_sha256']),('native_model_receipt',selected['receipt']['sha256'])])
            for row in retained['model_original']['candidate']['originals'].values():external.append(('native_model_original',row['sha256']))
            conditioning=retained['weather_conditioning']
            if conditioning is not None:
                if conditioning['schema']=='earthship-thermal-weather-context/v2':
                    refs=conditioning['originals'];runtime=conditioning['runtime_manifest']
                else:
                    refs=[conditioning['admission_ref'],*conditioning['admission']['originals'],*conditioning['geometry_refs']]
                    runtime=conditioning['admission']['runtime_manifest']
                external.extend(('thermal_conditioning_original',ref['sha256']) for ref in refs)
                external.extend(('thermal_conditioning_runtime',pin) for pin in runtime.values())
        elif retained.get('schema') in ('earthship-observation-request/v1','earthship-observation-request/v2'):
            from .observation_request import validate
            request=validate(retained);dep('weather-blobs',request['retention']['blob_sha256'])
            if request.get('predecessor_context') is not None:dep('weather-blobs',request['predecessor_context']['blob_sha256'])
            external.extend([('producer_revision',request['producer_revision']),
                ('native_deployment',request['selected']['deployment_sha256']),
                ('observation_source_binding',request['source_binding_sha256'])])
        elif retained.get('schema')=='earthship-observation-predecessor-context/v1':
            from .observation_predecessor import PredecessorContext,_validate_update
            prepared=PredecessorContext(raw);context=prepared.to_dict();dep('weather-blobs',context['retention']['blob_sha256'])
            if store is not None:
                from .observation_update_storage import read_observation_update
                _validate_update(prepared,read_observation_update(store,context['retention'],guard=guard))
            historical.append('objects/'+context['original_state']['state_id']+'.json')
        elif retained.get('schema')=='earthship-prepared-observation-update/v1':
            from .observation_update import PreparedObservationUpdate
            update=PreparedObservationUpdate(raw).to_dict()
            previous=update['expected_previous_state_id']
            if previous is not None:historical.append('objects/'+previous+'.json')
            external.append(('producer_revision',update['producer_revision']))
            external.extend(('observation_decoder_runtime',pin) for pin in update['power_receipt']['runtime_manifest'].values())
        elif retained.get('schema') in ('earthship-household-outcome-checkpoint/v1','earthship-household-outcome-checkpoint/v2','earthship-household-outcome-page/v1'):
            from .state_outcome_checkpoint import PAGE, validate_checkpoint, validate_page
            if retained['schema']!=PAGE:
                for pin in validate_checkpoint(retained)['pages']:
                    dep('weather-blobs',pin)
            else:
                for row in validate_page(retained)['reports']:
                    # The score owner protects its forecast sources. A direct edge
                    # here would recursively pin every prior public outcome checkpoint.
                    external.append((row['owner']+'_outcome_state',row['state_id']))
                    external.append((row['owner']+'_outcome_reference',identity(row)))
        elif retained.get('schema') in ('earthship-forecast-opportunity/v1','earthship-forecast-opportunity/v2'):
            from .forecast_opportunity import validate,OBSERVATION_SCHEMA
            record=validate(retained);dep('weather-blobs',record['input_retention']['blob_sha256'])
            if record['previous_checkpoint'] is not None:
                # Recovery stops at captured. Its predecessor belongs to an
                # older opportunity; preparing/prepared still need their chain.
                if record['phase']=='captured':
                    historical.append('weather-blobs/'+record['previous_checkpoint']+'.json')
                else:dep('weather-blobs',record['previous_checkpoint'])
            if record['physical_state_id'] is not None:dep('objects',record['physical_state_id'])
            if record['candidate_state_id'] is not None:dep('objects',record['candidate_state_id'])
            if record['numerical_original'] is not None:dep('weather-blobs',record['numerical_original'])
            if record['schema']==OBSERVATION_SCHEMA:
                for pin in record['observation_predecessor_ids']:dep('objects',pin)
                if store is not None:
                    from .forecast_opportunity import read_checkpoint
                    from .observation_originals import verify_observation_successors
                    prior=read_checkpoint(store,record['previous_checkpoint'])
                    ids=list(reversed(verify_observation_successors(store,prior['physical_state_id'],record['physical_state_id'],
                            guard=guard,return_state_ids=True)))
                    if ids!=record['observation_predecessor_ids']:raise ValueError('exact checkpoint observation dependencies required')
    elif bucket=='state-emissions':
        from .state_confirmation import validate_marker
        validate_marker(v)
        if v['state_id']!=stem:raise ValueError('original state confirmation filename differs')
        dep('objects',v['state_id'])
    elif bucket=='weather-emissions':
        if schema not in ('earthship-confirmed-shared-weather-emission/v1','earthship-confirmed-shared-weather-emission/v2'):raise ValueError('unsupported weather emission schema')
        _identified(v,'emission_id')
        if stem!=v['emission_id']:raise ValueError('weather emission filename differs')
        dep('objects',v['state_id']);dep('weather-originals',v['weather_id'])
        external.append(('weather_evidence',v['evidence_id']))
    elif bucket=='advice-originals':
        if schema in ('earthship-household-advice-original/v1','earthship-household-advice-original/v2','earthship-household-advice-original/v3'):
            _identified(v,'evidence_id')
            if stem!=v['state_id']:raise ValueError('advice original filename differs')
            external.append(('producer_revision',v['producer_revision']))
        elif schema=='earthship-confirmed-shared-advice/v1':
            _identified(v,'confirmation_id')
            if stem!=v['confirmation_id']:raise ValueError('advice confirmation filename differs')
            dep('advice-originals',v['state_id'])
        else:raise ValueError('unsupported advice custody schema')
        dep('objects',v['state_id'])
    return sorted(set(deps)),sorted(set(external)),sorted(set(historical))


def _read_catalog_row(root,path,bucket,*,guard,retained_path=None):
    # A retained copy supplies bytes and its own physical signature while the
    # logical path and dependency validators keep the original store context.
    # This is used for anchored controls after the live pointer has advanced.
    byte_path=path if retained_path is None else Path(retained_path)
    if retained_path is not None and (
            not byte_path.is_absolute() or byte_path.resolve()!=byte_path or
            byte_path.name!=path.name or not root.is_absolute() or root.resolve()!=root or
            path.relative_to(root).as_posix()!=str(path.relative_to(root)) or
            '..' in path.relative_to(root).parts):
        raise ValueError('literal retained byte path and original logical path required')
    guard();before=signature(byte_path);raw,metadata=_private_file(byte_path,MAX_FILE)
    opened=(before[0],before[1],before[2],before[5],before[6],before[7])
    if metadata!=opened or before!=signature(byte_path) or len(raw)!=before[5]:raise ValueError('archive original changed during read')
    row=_catalog_row_for_bytes(root,path,bucket,raw,before,guard=guard)
    if signature(byte_path)!=before:raise ValueError('archive original changed during decode')
    return row


def _catalog_row_for_bytes(root,path,bucket,raw,before,*,guard):
    relative=str(path.relative_to(root));pin=sha256(raw).hexdigest();deps=[];external=[];historical=[];schema=None;state_pin=None
    if bucket in ('pointer','opportunity') or bucket in BUCKETS and NAME.fullmatch(path.name):
        v=loads(raw)
        if not isinstance(v,dict) or canonical(v)!=raw:raise ValueError('canonical archive original required')
        deps,external,historical=_summary(bucket,v,path.stem,store=root,guard=guard);schema=v['schema'];state_pin=v.get('state_bytes_sha256')
        if bucket=='observation-originals':
            from .observation_originals import read_snapshot_original
            marker,_=read_snapshot_original(root,v['snapshot_id'],guard=guard)
            if canonical(marker)!=raw:raise ValueError('observation marker changed during catalog read')
        elif bucket=='weather-blobs' and any(kind=='observation_source_binding' for kind,pin in external):
            from .observation_request import read_request
            read_request(root,path.stem,guard=guard)
        elif bucket=='opportunity' and v['schema']=='earthship-observation-dispatch-pointer/v1':
            from .observation_ready import pointer_for
            from .observation_request import read_request
            request,_=read_request(root,v['request_sha256'],guard=guard)
            if pointer_for(v["request_sha256"],request)!=v:
                raise ValueError('observation dispatch pointer differs from original request')
    elif bucket=='root' and path.name=='publication.lock':pass
    elif not re.fullmatch(r'\.(?:pending|interrupted|state)-[a-f0-9]{32}',path.name):raise ValueError('unclassified archive entry refused')
    row=dict(id=identity(dict(path=relative,bytes_sha256=pin)),path=relative,bytes=len(raw),bytes_sha256=pin,
        signature=before,schema=schema,required_paths=deps,historical_paths=historical,external_references=[dict(kind=k,id=v) for k,v in external],
        state_bytes_sha256=state_pin,retain_until=None)
    return row


def _resolve_row(row,by_path):
    missing={path for path in row['required_paths'] if path not in by_path}
    if missing:raise ValueError('missing internal archive dependency: '+sorted(missing)[0])
    row['dependencies']=[by_path[p]['id'] for p in row['required_paths']]
    row['historical_links']=[dict(path=p,object_id=by_path[p]['id'] if p in by_path else None) for p in row['historical_paths']]
    if row['state_bytes_sha256'] is not None:
        states=[by_path[p] for p in row['required_paths'] if p.startswith('objects/')]
        if len(states)!=1 or states[0]['bytes_sha256']!=row['state_bytes_sha256']:raise ValueError('archive state-byte custody differs')
    return row


def _header(root,directories,total,current_id):
    return dict(schema=SCHEMA,store=str(root),directories=directories,total_bytes=total,
        current_id=current_id,file_inventory_complete=True,internal_paths_closed=True,
        domain_original_replay_qualified=False,external_consumer_inventory_qualified=False,execution_authorized=False,automatic_actuation=False)


def _assemble_catalog(root,directories,rows,total,*,guard):
    if len(rows)>MAX_OBJECTS or total>MAX_TOTAL:raise ValueError('archive catalog budget exhausted')
    by_path={r['path']:r for r in rows}
    if 'current.json' not in by_path:raise ValueError('actual current pointer required')
    for row in rows:_resolve_row(row,by_path)
    result=dict(_header(root,directories,total,by_path['current.json']['id']),objects=rows)
    result['catalog_id']=identity(result);revalidate(result,guard=guard);return result


def capture(store,*,guard=lambda:None):
    root=Path(store)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError('resolved original store required')
    _directory(root);directories={'.':signature(root)};rows=[];total=0
    def read(path,bucket):
        nonlocal total
        row=_read_catalog_row(root,path,bucket,guard=guard);total+=row['bytes']
        if len(rows)>=MAX_OBJECTS or total>MAX_TOTAL:raise ValueError('archive catalog budget exhausted')
        rows.append(row)
    for path in sorted(entries(root)):
        guard()
        if path.name in BUCKETS:
            _directory(path);directories[path.name]=signature(path)
            for child in sorted(entries(path)):read(child,path.name)
        elif path.is_file() or path.is_symlink():read(path,'pointer' if path.name=='current.json' else 'opportunity' if path.name in OPPORTUNITY_FILES else 'root')
        else:raise ValueError('unexpected archive directory refused')
    return _assemble_catalog(root,directories,rows,total,guard=guard)


def snapshot_catalog(catalog):
    """Detach supplied custody metadata before any admission/owner callbacks."""
    from .state_archive_catalog_pages import CatalogPages
    if isinstance(catalog,CatalogPages):return catalog
    raw=canonical(catalog)
    if len(raw)>MAX_FILE:raise ValueError('bounded archive catalog metadata required')
    catalog=loads(raw)
    if (catalog.get('schema')!=SCHEMA or
            catalog.get('catalog_id')!=identity({k:v for k,v in catalog.items() if k!='catalog_id'})):
        raise ValueError('original archive catalog differs')
    return catalog


def revalidate(catalog,*,guard=lambda:None):
    from .state_archive_catalog_pages import CatalogPages
    if isinstance(catalog,CatalogPages):return catalog.revalidate(guard=guard)
    supplied=catalog
    catalog=snapshot_catalog(catalog)
    root=Path(catalog['store'])
    for name,sig in catalog['directories'].items():
        guard()
        if signature(root/name)!=sig:raise ValueError('archive directory changed during inventory')
    for row in catalog['objects']:
        guard()
        if signature(root/row['path'])!=row['signature']:raise ValueError('archive original changed after inventory')
    for name,sig in catalog['directories'].items():
        guard()
        if signature(root/name)!=sig:raise ValueError('archive directory changed during final inventory check')
    if canonical(supplied)!=canonical(catalog):raise ValueError('archive catalog metadata changed during revalidation')
    return True


def protected_plan(catalog,*,now,consumer_roots=None,shared_score_owner=None,shared_thermal_config=None,guard=lambda:None,owner_exclusion=None,lifecycle_policy=None,partition_rows=None,lifecycle_segments=None,shared_weather_census=None,derived_custody=None,shared_sensitivity_owner=None,partitioned_metadata=False,production_issue_owner=None,history_catalog=None,history_max_segments=None,history_membership_pack=None):
    if (history_membership_pack is not None and history_catalog is None
            or (history_catalog is None)!=(history_max_segments is None) or
            history_max_segments is not None and (type(history_max_segments) is not int or history_max_segments<1)):
        raise ValueError('explicit history catalog and positive segment bound required')
    if type(partitioned_metadata) is not bool or partitioned_metadata and partition_rows is None:
        raise ValueError('explicit partitioned metadata requires bounded graph partitions')
    if partition_rows is not None and (type(partition_rows) is not int or not 1<=partition_rows<=4096):
        raise ValueError('bounded explicit catalog partition size required')
    catalog=snapshot_catalog(catalog)
    if shared_weather_census is not None:
        from .shared_weather_retention import _snapshot as snapshot_weather_census
        from .state_fields import clock
        shared_weather_census=snapshot_weather_census(shared_weather_census)
        if clock(shared_weather_census['captured_at'])>clock(now):raise ValueError('weather census cannot postdate retention assessment')
    consumer_roots=loads(canonical({'roots':{} if consumer_roots is None else consumer_roots}))['roots']
    if (not isinstance(consumer_roots,dict) or set(consumer_roots)-ROOT_KINDS or
            any(not isinstance(values,list) or len(values)>MAX_OBJECTS or
                any(not isinstance(v,str) for v in values) for values in consumer_roots.values())):
        raise ValueError('bounded named consumer roots required')
    lifecycle=None;close_lifecycle=None
    if lifecycle_policy is not None:
        from .state_archive_lifecycle import snapshot_policy,assess_lifecycle
        lifecycle_policy=snapshot_policy(lifecycle_policy,now=now)
    if derived_custody is not None and (lifecycle_policy is None or lifecycle_policy['schema']!='earthship-household-archive-lifecycle-policy/v3'):
        raise ValueError('derived custody requires an explicit v3 lifecycle policy')
    if derived_custody is not None and lifecycle_segments is not None:
        raise ValueError('complete derived custody cannot use legacy lifecycle segments')
    if lifecycle_policy is not None and lifecycle_policy['schema']=='earthship-household-archive-lifecycle-policy/v3':
        from .state_derived_lifecycle import _request
        derived_custody=_request(derived_custody)
    if lifecycle_segments is not None:
        raw=canonical(lifecycle_segments)
        if len(raw)>MAX_FILE:raise ValueError('bounded lifecycle segments required')
        lifecycle_segments=loads(raw)
        if (lifecycle_policy is None or not isinstance(lifecycle_segments,dict) or set(lifecycle_segments)!={'index','segments'} or
                not isinstance(lifecycle_segments['index'],dict) or lifecycle_segments['index'].get('policy')!=lifecycle_policy or
                lifecycle_segments['index'].get('now')!=now):raise ValueError('same explicit lifecycle policy and assessment time required')
    revalidate(catalog,guard=guard)
    # No publication expiry is silently promoted into an evidence-retention TTL.
    rows=[dict(id=r['id'],bytes=r['bytes'],dependencies=r['dependencies'],retain_until=None) for r in catalog_rows(catalog,guard=guard)]
    if lifecycle_policy is not None:
        if lifecycle_segments is None:
            if lifecycle_policy['schema']=='earthship-household-archive-lifecycle-policy/v3':
                from .state_derived_lifecycle import _prepare_assessment
                lifecycle,close_lifecycle=_prepare_assessment(catalog,policy=lifecycle_policy,now=now,guard=guard,derived_custody=derived_custody)
            else:lifecycle=assess_lifecycle(catalog,policy=lifecycle_policy,now=now,guard=guard)
        else:
            from .state_archive_lifecycle_segments import finish_assessment
            lifecycle=finish_assessment(lifecycle_segments['index'],catalog=catalog,segments=lifecycle_segments['segments'],guard=guard)
        deadlines={r['object_id']:r['retain_until'] for r in lifecycle['assignments']}
        for row in rows:row['retain_until']=deadlines.get(row['id'])
    # Whole-root custody requires both original bytes and their retained marker.
    # Keep this derived planning edge separate from literal catalog dependencies.
    by_path={r['path']:{k:r[k] for k in ('id','schema','required_paths','state_bytes_sha256','bytes_sha256','external_references')} for r in catalog_rows(catalog,guard=guard)};by_id={r['id']:r for r in rows};pairs=[]
    for path,marker in by_path.items():
        if marker['schema']!='earthship-confirmed-shared-state/v1' or not path.startswith('state-emissions/'):continue
        state_path='objects/'+Path(path).name
        state=by_path.get(state_path)
        if (state is None or marker['required_paths']!=[state_path] or
                marker['state_bytes_sha256']!=state['bytes_sha256']):raise ValueError('exact state confirmation custody pair required')
        row=by_id[state['id']]
        row['dependencies']=sorted(set([*row['dependencies'],marker['id']]))
        pairs.append(dict(state_object_id=state['id'],confirmation_object_id=marker['id']))
    roots={k:list(v) for k,v in consumer_roots.items()}
    shared_proof=None
    if shared_score_owner is not None:
        from .shared_energy_retention import capture as capture_scores
        shared_proof=capture_scores(shared_score_owner,catalog=catalog,now=now,guard=guard,owner_exclusion=owner_exclusion)
        for kind,values in shared_proof['roots'].items():
            roots[kind]=list(dict.fromkeys([*roots.get(kind,[]),*values]))
    thermal_proof=None
    if shared_thermal_config is not None:
        from .shared_thermal_retention import capture as capture_thermal
        thermal_proof=capture_thermal(shared_thermal_config,catalog=catalog,now=now,guard=guard,owner_exclusion=owner_exclusion)
        for kind,values in thermal_proof['roots'].items():
            roots[kind]=list(dict.fromkeys([*roots.get(kind,[]),*values]))
    sensitivity_proof=None;sensitivity_binding=None
    if shared_sensitivity_owner is not None:
        from .shared_sensitivity_retention import capture as capture_sensitivity,bind_catalog
        sensitivity_proof=capture_sensitivity(shared_sensitivity_owner,shared_store=catalog['store'],now=now,guard=guard,owner_exclusion=owner_exclusion)
        sensitivity_binding=bind_catalog(sensitivity_proof,catalog=catalog,guard=guard)
        for kind,values in sensitivity_binding['roots'].items():
            roots[kind]=list(dict.fromkeys([*roots.get(kind,[]),*values]))
    weather_proof=None
    if shared_weather_census is not None:
        from .shared_weather_retention import bind_census
        weather_proof=bind_census(shared_weather_census,catalog=catalog,guard=guard)
        for kind,values in weather_proof['roots'].items():
            roots[kind]=list(dict.fromkeys([*roots.get(kind,[]),*values]))
    issue_proof=None
    if production_issue_owner is not None:
        from .production_issue_retention import capture as capture_issues
        issue_proof,recheck_issues=capture_issues(production_issue_owner,store=catalog['store'],by_path=by_path,guard=guard)
        roots['cross_store_dependency']=sorted(set(roots.get('cross_store_dependency',[])).union(issue_proof['roots']))
    roots['current_state']=list(dict.fromkeys([catalog['current_id'],*roots.get('current_state',[])]))
    result=(plan_retention(rows,roots=roots,now=now) if partition_rows is None else
        _partitioned_catalog_plan(rows,roots=roots,now=now,catalog_id=catalog['catalog_id'],partition_rows=partition_rows,guard=guard,partitioned_metadata=partitioned_metadata))
    result.update(catalog_id=catalog['catalog_id'],external_consumer_inventory_qualified=False,
        confirmation_custody_pairs=sorted(pairs,key=lambda p:p['state_object_id']))
    retained=set(result['retained'])
    history_watermarks=set()
    outcome_roles={'shared_energy_outcome_reference':shared_proof,
                   'shared_thermal_outcome_reference':thermal_proof}
    outcome_refs={role:set() for role in outcome_roles}
    for row in by_path.values():
        if row['id'] not in retained:continue
        guard()
        for ref in row['external_references']:
            kind=ref['kind']
            if kind=='history_checkpoint':history_watermarks.add(ref['id'])
            elif kind in outcome_refs:outcome_refs[kind].add(ref['id'])
    for role,refs in outcome_refs.items():
        if not refs:continue
        proof=outcome_roles[role]
        if proof is None:raise ValueError('retained outcome references require their original score owner')
        verified={record['outcome_reference_id'] for record in proof['files'].values()
                  if 'outcome_reference_id' in record}
        if not refs<=verified:raise ValueError('retained outcome reference lacks exact original score custody')
    if any(outcome_refs.values()):
        result['outcome_reference_custody_id']=identity({role:sorted(refs) for role,refs in outcome_refs.items()})
    if history_watermarks and history_catalog is None:
        raise ValueError('retained state history checkpoint requires its original catalog')
    if history_catalog is not None:
        from .state_history_retention import capture_history_retention
        result['history_retention']=capture_history_retention(history_catalog,watermarks=history_watermarks,
            max_segments=history_max_segments,guard=guard,membership_pack=history_membership_pack)
    if lifecycle is not None:
        result.update(lifecycle_assessment_id=lifecycle['assessment_id'],lifecycle_policy_id=lifecycle['policy_id'],
            lifecycle_policy_operationally_selected=False,lifecycle_qualified=False)
        if 'derived_custody_assessment_id' in lifecycle:result['derived_custody_assessment_id']=lifecycle['derived_custody_assessment_id']
    if shared_proof is not None:
        from .shared_energy_retention import revalidate as revalidate_scores
        revalidate_scores(shared_proof,catalog=catalog,guard=guard)
        result['shared_score_consumer_proof_id']=shared_proof['proof_id']
    if thermal_proof is not None:
        from .shared_thermal_retention import revalidate as revalidate_thermal
        revalidate_thermal(thermal_proof,catalog=catalog,guard=guard)
        result['shared_thermal_consumer_proof_id']=thermal_proof['proof_id']
    if weather_proof is not None:
        result.update(shared_weather_consumer_proof_id=weather_proof['proof_id'],shared_weather_live_consumer_inventory_qualified=False)
    if sensitivity_proof is not None:
        from .shared_sensitivity_retention import revalidate as revalidate_sensitivity
        revalidate_sensitivity(sensitivity_proof,guard=guard)
        result.update(shared_sensitivity_consumer_proof_id=sensitivity_proof['proof_id'],shared_sensitivity_binding_id=sensitivity_binding['binding_id'])
    revalidate(catalog,guard=guard)
    if issue_proof is not None:
        recheck_issues()
        result['production_issue_consumer_proof_id']=issue_proof['proof_id']
    if close_lifecycle is not None:close_lifecycle()
    result.pop('plan_id');result['plan_id']=identity(result);return result


def _partitioned_catalog_plan(rows,*,roots,now,catalog_id,partition_rows,guard,partitioned_metadata=False):
    """Project exact graph slices into the existing bounded partition engine.

    Slices are metadata partitions of one catalog, never new filesystem owners.
    Validate every supplied root before filtering; an unresolved root must not
    disappear merely because it belongs to no slice.
    """
    from .state_retention import ROOT_KINDS
    from .state_retention_partitions import compose_custody_partitions,plan_partitioned_retention
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_CATALOG_OBJECTS:
        raise ValueError('bounded complete catalog graph required')
    ids={row['id'] for row in rows}
    if len(ids)!=len(rows) or not isinstance(roots,dict) or set(roots)-ROOT_KINDS:
        raise ValueError('unique original catalog graph and known roots required')
    for values in roots.values():
        if not isinstance(values,list) or len(values)>MAX_OBJECTS or any(not isinstance(v,str) or v not in ids for v in values):
            raise ValueError('all named consumer roots must resolve')
    ordered=sorted(rows,key=lambda row:row['id'])
    pending=[ordered[n:n+partition_rows] for n in range(0,len(ordered),partition_rows)]
    slices=[]
    while pending:
        guard()
        if len(pending)+len(slices)>64:raise ValueError('catalog partition count budget exhausted')
        chunk=pending.pop(0);owned={row['id'] for row in chunk}
        imports={dep for row in chunk for dep in row['dependencies'] if dep not in owned}
        if len(chunk)+len(imports)>MAX_OBJECTS or sum(len(row['dependencies']) for row in chunk)>65536:
            if len(chunk)==1:raise ValueError('catalog node and imports exceed local planner bound')
            middle=len(chunk)//2;pending[0:0]=[chunk[:middle],chunk[middle:]]
            continue
        slices.append(chunk)
    proofs=[]
    for number,chunk in enumerate(slices):
        guard();owned={row['id'] for row in chunk}
        artifact=dict(schema='earthship-catalog-retention-slice/v1',catalog_id=catalog_id,
            objects=chunk,roots={kind:[v for v in values if v in owned] for kind,values in roots.items()})
        proofs.append(dict(authority='catalog_slice_%03d'%number,artifact=artifact,artifact_sha256=identity(artifact)))
    composition=compose_custody_partitions(proofs,guard=guard,partitioned_metadata=partitioned_metadata)
    result=plan_partitioned_retention(composition,now=now,guard=guard,partitioned_metadata=partitioned_metadata)
    result.update(inventory_id=identity(ordered),roots_id=identity({k:sorted(v) for k,v in roots.items()}),
        max_local_plan_nodes=composition['max_local_plan_nodes'],catalog_partition_count=len(slices))
    return result


def lookup_paths(catalog,paths,*,guard=lambda:None):
    from .state_archive_catalog_pages import CatalogPages
    if isinstance(catalog,CatalogPages):return catalog.lookup(paths,guard=guard)
    return {r['path']:r for r in catalog['objects'] if r['path'] in paths}


def catalog_rows(catalog,*,guard=lambda:None):
    from .state_archive_catalog_pages import CatalogPages
    if isinstance(catalog,CatalogPages):return catalog.iter_objects(guard=guard)
    return iter(catalog['objects'])
