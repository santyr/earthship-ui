"""Retained shared scores keep exact original marginal measurement files."""
from datetime import timedelta
from copy import deepcopy
import pytest
from household.codec import canonical,identity,loads
from household.state_fields import clock
from household.state_archive_catalog import capture as catalog_capture
from household.shared_weather_retention import capture_database
from household.shared_weather_observation_custody import capture,revalidate
from household.state_retention_partitions import compose_custody_partitions,plan_partitioned_retention
from test_household_shared_weather_retention import weather_queue,custody,selected,serving


@pytest.fixture
def scored(weather_queue):
    from household.shared_weather_queue import monitor_shared_weather
    from weather_learning.marginal_outcomes import temperature_observation
    from learning_fixtures import receipt as temperature_receipt,EPOCH
    queue,receipt,state=weather_queue;now=clock(receipt['confirmed_at']).replace(minute=0)+timedelta(hours=1,minutes=3)
    def read(work,assessed):
        at=clock(work['end'])
        return temperature_observation(temperature_receipt(at,celsius=12),target=at,acquired_at=now,sensor_epoch=EPOCH,observation_policy_sha256='c'*64)
    result=monitor_shared_weather(queue,now=now,observation_policy_sha256='c'*64,read_observation=read,limit=1,clock_now=lambda:now,guard=lambda:None)
    assert result['new_scores']==1
    census=capture_database(queue.db,now=now.isoformat());catalog=catalog_capture(queue.shared_store)
    path=next((queue.state.root/'weather-outcomes').glob('*.marginal.json'))
    return queue,census,catalog,path


def test_exact_measurement_bytes_and_score_dependency_are_retained(scored):
    queue,census,catalog,path=scored;raw=path.read_bytes();original=loads(raw)
    proof=capture(census,catalog=catalog)
    assert len(proof['objects'])==len(proof['groups'])==1
    node=proof['objects'][0];group=proof['groups'][0]
    assert node['path']==str(path) and node['binding']['observation_sha256']==original['observation_sha256']
    assert group['dependencies']==[node['id']] and proof['roots']['score']==[group['id']]
    assert proof['referenced_observation_custody_qualified'] and proof['measurement_original_replay_performed']
    assert not proof['forecast_score_replay_performed'] and not proof['execution_authorized']
    composition=compose_custody_partitions([dict(authority='weather_observations',artifact=proof,artifact_sha256=identity(proof))])
    plan=plan_partitioned_retention(composition,now=census['captured_at'])
    assert set(plan['retained'])=={node['id'],group['id']} and not plan['collection_candidates']
    assert path.read_bytes()==raw and revalidate(proof)


@pytest.mark.parametrize('damage',['missing','changed','resealed','header'])
def test_wrong_or_missing_original_is_never_replaced_with_current_measurement(scored,damage):
    queue,census,catalog,path=scored
    if damage=='missing':path.unlink()
    elif damage=='changed':path.write_bytes(path.read_bytes()+b' ')
    else:
        value=loads(path.read_bytes());value['value']+=1
        if damage=='resealed':value['observation_sha256']=identity({k:v for k,v in value.items() if k!='observation_sha256'})
        path.write_bytes(canonical(value))
    with pytest.raises((ValueError,FileNotFoundError)):capture(census,catalog=catalog)


@pytest.mark.parametrize('damage',['same-bytes','missing','permissions'])
def test_closed_proof_refuses_later_original_drift(scored,damage):
    queue,census,catalog,path=scored;proof=capture(census,catalog=catalog)
    if damage=='missing':path.unlink()
    elif damage=='permissions':path.chmod(0o644)
    else:path.write_bytes(path.read_bytes())
    with pytest.raises((ValueError,FileNotFoundError)):revalidate(proof)


def test_repeated_score_scopes_share_one_physical_measurement(scored):
    queue,census,catalog,path=scored
    with queue.connect() as db:
        key,body=db.execute('SELECT id,body FROM shared_weather_scores').fetchone()
        db.execute('INSERT INTO shared_weather_scores VALUES(?,?,?)',('d'*64,key,body))
    census=capture_database(queue.db,now=census['captured_at']);proof=capture(census,catalog=catalog)
    assert proof['retained_score_revisions']==2 and len(proof['resolved_score_observations'])==2
    assert len(proof['objects'])==len(proof['groups'])==1


def test_unrelated_new_outcome_does_not_rewrite_referenced_file_inventory(scored):
    queue,census,catalog,path=scored;proof=capture(census,catalog=catalog)
    other=path.parent/('e'*64+'.marginal.json');other.write_bytes(path.read_bytes());other.chmod(0o600)
    assert revalidate(proof)


def test_callbacks_cannot_rewrite_the_original_census(scored):
    queue,census,catalog,path=scored;expected=capture(census,catalog=catalog)
    def mutate():census['tables'].clear()
    assert capture(census,catalog=catalog,guard=mutate)==expected


@pytest.mark.parametrize('damage',['header','identity','deadline','edge','roots','omission'])
def test_resealed_metadata_cannot_change_original_bindings_or_protection(scored,damage):
    queue,census,catalog,path=scored;proof=capture(census,catalog=catalog)
    if damage=='header':proof['objects'][0]['binding']['header']['value']+=1
    elif damage=='identity':proof['objects'][0]['binding']['observation_sha256']='a'*64
    elif damage=='deadline':proof['objects'][0]['retain_until']=census['captured_at']
    elif damage=='edge':proof['groups'][0]['dependencies']=[]
    elif damage=='roots':proof['roots']['score']=[]
    else:proof['resolved_score_observations']=[]
    proof['custody_id']=identity({k:v for k,v in proof.items() if k!='custody_id'})
    with pytest.raises(ValueError):revalidate(proof)


def test_complete_empty_score_census_has_no_invented_measurement_roots(weather_queue):
    queue,receipt,state=weather_queue;census=capture_database(queue.db,now=receipt['confirmed_at'])
    proof=capture(census,catalog=catalog_capture(queue.shared_store))
    assert proof['objects']==proof['groups']==proof['resolved_score_observations']==[]
    assert proof['roots']=={'score':[]} and proof['retained_score_revisions']==0
    assert revalidate(proof) and not proof['execution_authorized']


def test_original_hour_mean_wind_measurement_is_bound_without_health_promotion(weather_queue):
    from household.shared_weather_scoring import score_shared_weather
    from weather_learning.correction_monitor import wind_outcome
    from weather_learning.marginal_outcomes import wind_observation,observation_key
    queue,receipt,state=weather_queue
    with queue.connect() as db:
        key,pin,row,end,start=db.execute("SELECT id,emission,row,target,start FROM shared_weather_targets WHERE kind='wind' ORDER BY target LIMIT 1").fetchone()
    start,end=clock(start),clock(end);now=end+timedelta(minutes=3)
    values=[(start+timedelta(minutes=i),0. if i<30 else 10.) for i in range(61)]
    original=wind_outcome(values,start=start,assessed_at=now,source_available_at=now,unit='mph')
    observation=wind_observation(original,acquired_at=now,observation_policy_sha256='c'*64)
    work=dict(kind='wind',start=start.isoformat(),end=end.isoformat());name=observation_key(work,'c'*64)
    queue.state._write(queue.state.root/'weather-outcomes'/(name+'.marginal.json'),observation.to_dict(),immutable=True)
    score=score_shared_weather(queue.shared_store,emission_id=pin,row_sha256=row,observation=observation,assessed_at=now.isoformat())
    with queue.connect() as db:db.execute('INSERT INTO shared_weather_scores VALUES(?,?,?)',('d'*64,key,canonical(score).decode()))
    proof=capture(capture_database(queue.db,now=now.isoformat()),catalog=catalog_capture(queue.shared_store))
    header=proof['objects'][0]['binding']['header']
    assert header['kind']=='wind' and header['unit']=='m_s' and header['target_start']!=header['target_end']
    assert header['measurement_health_qualified'] is False and len(proof['groups'])==1
    assert revalidate(proof) and not proof['forecast_score_replay_performed']
