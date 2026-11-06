"""Original measurement files required by retained shared-weather scores.

This binds the existing observer's immutable files and original measurement
arithmetic. It does not acquire labels, replay forecasts, select a model, grant
filesystem collection ownership or establish a continuing database/reader lease.
"""
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import read_private_file,require_private_directory,MAX_OBJECTS
from .state_archive_catalog import snapshot_catalog,revalidate as revalidate_catalog,signature,MAX_FILE,MAX_TOTAL
from .shared_weather_retention import _snapshot as snapshot_census,bind_census
from weather_learning.marginal_outcomes import load_observation,observation_key

SCHEMA='earthship-shared-weather-observation-custody/v1'


def capture(census,*,catalog,guard=lambda:None):
    census=snapshot_census(census);catalog=snapshot_catalog(catalog)
    consumer=bind_census(census,catalog=catalog,guard=guard)
    database=Path(census['database']);folder=database.parent/'weather-outcomes'
    if not database.is_absolute() or database.resolve()!=database or folder.resolve()!=folder:
        raise ValueError('literal original weather observer namespace required')
    require_private_directory(database.parent);require_private_directory(folder);directory=signature(folder)[:4]
    scores={}
    for row in census['tables']['shared_weather_scores']:
        value=loads(row['body']);scores[value['score_sha256']]=value
    objects={};groups={};resolved=[];total=0
    for ref in consumer['external_observation_references']:
        guard();header=ref['observation'];score=scores[ref['score_sha256']]
        work=dict(kind=header['kind'],start=header['target_start'],end=header['target_end'])
        key=observation_key(work,header['observation_policy_sha256']);path=folder/(key+'.marginal.json')
        if str(path) not in objects:
            before=signature(path);raw=read_private_file(path,MAX_FILE)[0];value=loads(raw)
            if signature(path)!=before or canonical(value)!=raw:raise ValueError('same canonical original weather measurement required')
            original=load_observation(value).to_dict()
            total+=len(raw)
            if total>MAX_TOTAL:raise ValueError('weather measurement custody byte bound exceeded')
            pin=sha256(raw).hexdigest()
            objects[str(path)]=dict(id=identity(dict(path=str(path),bytes_sha256=pin)),path=str(path),bytes=len(raw),
                bytes_sha256=pin,signature=before,schema=original['schema'],dependencies=[],retain_until=None,
                roles=['shared_weather_measurement_original'],binding=dict(observation_sha256=original['observation_sha256'],
                    observation_key=key,header={k:v for k,v in original.items() if k!='original'}))
        node=objects[str(path)];actual=node['binding']['header'];frame=score['forecast']
        if (actual!=header or any(actual[k]!=frame[k] for k in ('kind','target_start','target_end')) or
                clock(actual['available_at'])>clock(score['assessed_at']) or clock(score['assessed_at'])>clock(census['captured_at'])):
            raise ValueError('retained score and original weather measurement differ')
        group_id=identity(dict(kind='shared_weather_score_measurement_dependency',census_id=census['census_id'],
            score_sha256=ref['score_sha256'],observation_object_id=node['id']))
        groups[group_id]=dict(id=group_id,bytes=0,dependencies=[node['id']],retain_until=None,
            binding=dict(score_sha256=ref['score_sha256'],census_id=census['census_id']))
        resolved.append(dict(score_sha256=ref['score_sha256'],observation_object_id=node['id'],group_id=group_id))
        if len(objects)+len(groups)>MAX_OBJECTS:raise ValueError('bounded weather measurement custody graph required')
    proof=dict(schema=SCHEMA,consumer_proof_id=consumer['proof_id'],census_id=census['census_id'],captured_at=census['captured_at'],
        database=str(database),observation_directory=str(folder),directory_identity=directory,
        objects=sorted(objects.values(),key=lambda r:r['id']),groups=sorted(groups.values(),key=lambda r:r['id']),
        roots={'score':sorted(groups)},resolved_score_observations=resolved,retained_score_revisions=consumer['retained_score_revisions'],
        total_bytes=total,referenced_observation_custody_qualified=True,measurement_original_replay_performed=True,
        forecast_score_replay_performed=False,live_consumer_inventory_qualified=False,global_consumer_roots_qualified=False,
        execution_authorized=False,automatic_actuation=False)
    proof['custody_id']=identity(proof)
    revalidate(proof,guard=guard);revalidate_catalog(catalog,guard=guard)
    return proof


def revalidate(proof,*,guard=lambda:None):
    raw=canonical(proof)
    if len(raw)>MAX_FILE:raise ValueError('bounded original weather observation custody required')
    proof=loads(raw)
    fields=set('schema consumer_proof_id census_id captured_at database observation_directory directory_identity objects groups roots resolved_score_observations retained_score_revisions total_bytes referenced_observation_custody_qualified measurement_original_replay_performed forecast_score_replay_performed live_consumer_inventory_qualified global_consumer_roots_qualified execution_authorized automatic_actuation custody_id'.split())
    if (set(proof)!=fields or proof['schema']!=SCHEMA or proof['custody_id']!=identity({k:v for k,v in proof.items() if k!='custody_id'}) or
            proof['referenced_observation_custody_qualified'] is not True or proof['measurement_original_replay_performed'] is not True or
            any(proof[k] is not False for k in ('forecast_score_replay_performed','live_consumer_inventory_qualified','global_consumer_roots_qualified','execution_authorized','automatic_actuation'))):
        raise ValueError('closed original weather observation custody required')
    if (not isinstance(proof['objects'],list) or not isinstance(proof['groups'],list) or
            len(proof['objects'])+len(proof['groups'])>MAX_OBJECTS or not isinstance(proof['resolved_score_observations'],list) or
            type(proof['retained_score_revisions']) is not int or not 0<=proof['retained_score_revisions']<=10000 or
            len(proof['resolved_score_observations'])!=proof['retained_score_revisions']):
        raise ValueError('bounded complete original observation claims required')
    folder=Path(proof['observation_directory']);require_private_directory(folder)
    if signature(folder)[:4]!=proof['directory_identity']:raise ValueError('weather observer namespace identity changed')
    total=0;objects={}
    for row in proof['objects']:
        guard();path=Path(row['path'])
        if (row['id'] in objects or row['dependencies']!=[] or row['retain_until'] is not None or
                path.parent!=folder or path.name!=row['binding']['observation_key']+'.marginal.json' or signature(path)!=row['signature']):
            raise ValueError('original weather measurement path or identity changed')
        body=read_private_file(path,MAX_FILE)[0];total+=len(body)
        if (signature(path)!=row['signature'] or len(body)!=row['bytes'] or sha256(body).hexdigest()!=row['bytes_sha256'] or
                row['id']!=identity(dict(path=str(path),bytes_sha256=row['bytes_sha256']))):
            raise ValueError('original weather measurement bytes changed')
        value=load_observation(loads(body)).to_dict();header={k:v for k,v in value.items() if k!='original'}
        work=dict(kind=value['kind'],start=value['target_start'],end=value['target_end'])
        if (canonical(value)!=body or row['schema']!=value['schema'] or row['binding']!=dict(
                observation_sha256=value['observation_sha256'],observation_key=observation_key(work,value['observation_policy_sha256']),header=header) or
                clock(value['available_at'])>clock(proof['captured_at'])):
            raise ValueError('same original observation binding required')
        objects[row['id']]=row
    groups={r['id']:r for r in proof['groups']};referenced=set()
    for ref in proof['resolved_score_observations']:
        if (not isinstance(ref,dict) or set(ref)!={'score_sha256','observation_object_id','group_id'} or
                not isinstance(ref['score_sha256'],str) or not DIGEST.fullmatch(ref['score_sha256']) or ref['observation_object_id'] not in objects):
            raise ValueError('original score observation reference required')
        group_id=identity(dict(kind='shared_weather_score_measurement_dependency',census_id=proof['census_id'],
            score_sha256=ref['score_sha256'],observation_object_id=ref['observation_object_id']))
        expected=dict(id=group_id,bytes=0,dependencies=[ref['observation_object_id']],retain_until=None,
            binding=dict(score_sha256=ref['score_sha256'],census_id=proof['census_id']))
        if ref['group_id']!=group_id or groups.get(group_id)!=expected:raise ValueError('exact original score measurement edge required')
        referenced.add(group_id)
    if len(groups)!=len(proof['groups']) or referenced!=set(groups) or proof['roots']!={'score':sorted(groups)}:
        raise ValueError('complete original score measurement roots required')
    if total!=proof['total_bytes'] or total>MAX_TOTAL:raise ValueError('same bounded weather measurement total required')
    from .state_retention_partitions import compose_custody_partitions
    compose_custody_partitions([dict(authority='weather_observations',artifact=proof,artifact_sha256=identity(proof))],guard=guard)
    if signature(folder)[:4]!=proof['directory_identity']:raise ValueError('weather observer namespace changed during revalidation')
    return True
