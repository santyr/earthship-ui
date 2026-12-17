"""Private coherent family drafts; no unit installation or model selection."""
import importlib,json
from pathlib import Path
import pytest
from test_native_household_deploy import native_fixture
from test_household_cycle_deploy import api as deployment,encode,write


def api():return importlib.import_module('household_native_family')


def fixture(tmp_path,monkeypatch):
    args,files,candidate,settings=native_fixture(tmp_path)
    import astro_geometry_worker as worker
    geometry=Path(candidate['originals']['geometry']['path'])
    native_runtime={'binding_version':'5.2.3','libraries':{role:'a'*64 for role in worker.ROLES},'collector_sha256':'b'*64}
    write(geometry,encode({'native_runtime':native_runtime}))
    from hashlib import sha256
    candidate['originals']['geometry']['sha256']=sha256(geometry.read_bytes()).hexdigest()
    from native_thermal_artifact import digest
    candidate['artifact_sha256']=digest(candidate,'artifact_sha256');settings['artifact_sha256']=candidate['artifact_sha256']
    write(Path(settings['candidate_path']),encode(candidate));write(args['forecast_config'],encode(settings))
    deployment().stage_deployment(**args);record=deployment().verify_stage(args['stage'])
    paths={role:str(tmp_path/(role+'.jar')) for role in worker.ROLES}
    libraries=tmp_path/'libraries.json';write(libraries,encode({'schema':'earthship-native-geometry-libraries/v1','library_paths':paths}))
    monkeypatch.setattr(worker,'runtime_identity',lambda actual,**kw:native_runtime if actual=={key:Path(value) for key,value in paths.items()} else pytest.fail('wrong native libraries'))
    return api(),args,settings,record,libraries,tmp_path/'family'


def test_private_draft_uses_one_stage_config_and_nonoverlapping_bounded_clocks(tmp_path,monkeypatch):
    m,args,settings,record,libraries,out=fixture(tmp_path,monkeypatch)
    result=m.prepare(args['stage'],libraries,out,guard=lambda:None)
    assert result['status']=='native_family_staged' and result['live_units_changed'] is False
    assert (out/'forecast.conf').read_bytes()==(args['stage']/'service.conf').read_bytes()
    import shlex
    def unit(name):
        text=(out/name).read_text();rows={}
        for line in text.splitlines():
            if '=' in line:
                key,value=line.split('=',1);rows.setdefault(key,[]).append(value)
        return rows
    prep=unit('thermal-native-geometry-prepare.service');timer=unit('thermal-native-geometry-prepare.timer');score=unit('score.conf')
    for key,value in {'TimeoutStartSec':'90','CPUQuota':'20%','MemoryMax':'256M','MemorySwapMax':'0','TasksMax':'24','Nice':'15','IOSchedulingClass':'idle','IOWeight':'10'}.items():assert prep[key]==[value]
    prep_command=shlex.split(prep['ExecStart'][0]);score_command=shlex.split(score['ExecStart'][-1])
    for command in (prep_command,score_command):
        assert command[0]=='/usr/bin/python3'
        assert command[command.index('--config')+1]==str(args['forecast_config'])
        assert command[command.index('--stage')+1]==str(args['stage'])
    assert prep_command[prep_command.index('--libraries')+1]==str(libraries)
    assert timer['OnCalendar']==['*-*-* *:03/5:05 UTC']
    assert unit('score-timer.conf')['OnCalendar']==['','*-*-* *:01/5:00 UTC','*-*-* *:02/5:00 UTC']
    # Latest score starts at120s and ends by180s; prep starts185s,
    # ends by275s; the unchanged forecast warm slot is285s.
    assert 120+60<185 and 185+90<285
    assert all(path.stat().st_mode&0o777==0o600 for path in out.iterdir() if path.is_file())
    saved=json.loads((out/'family.json').read_bytes())
    assert saved['artifact_sha256']==settings['artifact_sha256'] and saved['runtime_sha256']==settings['runtime_sha256']
    assert saved['automatic_actuation'] is False


def test_draft_refuses_library_identity_change(tmp_path,monkeypatch):
    m,args,settings,record,libraries,out=fixture(tmp_path,monkeypatch)
    import astro_geometry_worker as worker
    monkeypatch.setattr(worker,'runtime_identity',lambda *a,**k:{'binding_version':'unqualified'})
    with pytest.raises(ValueError):m.prepare(args['stage'],libraries,out,guard=lambda:None)
    assert not out.exists()


def test_draft_refuses_legacy_stage_and_existing_output(tmp_path,monkeypatch):
    m,args,settings,record,libraries,out=fixture(tmp_path,monkeypatch)
    record['schema']='earthship-household-cycle-deployment/v1'
    monkeypatch.setattr(deployment(),'verify_stage',lambda stage:record)
    with pytest.raises(ValueError):m.prepare(args['stage'],libraries,out,guard=lambda:None)
    assert not out.exists()


def test_draft_refuses_source_drift_before_creating_output(tmp_path,monkeypatch):
    m,args,settings,record,libraries,out=fixture(tmp_path,monkeypatch)
    calls=[]
    def guard():
        calls.append(1)
        if len(calls)==2:libraries.write_text('{}')
    with pytest.raises(ValueError):m.prepare(args['stage'],libraries,out,guard=guard)
    assert not out.exists()


def test_independent_family_verification_reads_original_stage_and_library_pins(tmp_path,monkeypatch):
    m,args,settings,record,libraries,out=fixture(tmp_path,monkeypatch)
    m.prepare(args['stage'],libraries,out,guard=lambda:None)
    checked=m.verify(out,guard=lambda:None)
    assert checked['artifact_sha256']==settings['artifact_sha256']
    assert checked['runtime_sha256']==settings['runtime_sha256']
    assert checked['live_units_changed'] is False and checked['automatic_actuation'] is False


@pytest.mark.parametrize('damage',['memory','timer','model','extra_file','library_config'])
def test_family_verifier_refuses_resealed_unsafe_or_unbound_drafts(tmp_path,monkeypatch,damage):
    m,args,settings,record,libraries,out=fixture(tmp_path,monkeypatch)
    m.prepare(args['stage'],libraries,out,guard=lambda:None)
    from hashlib import sha256
    meta=json.loads((out/'family.json').read_bytes())
    if damage in ('memory','timer'):
        name='thermal-native-geometry-prepare.service' if damage=='memory' else 'score-timer.conf'
        path=out/name;text=path.read_text()
        text=text.replace('MemoryMax=256M','MemoryMax=2G') if damage=='memory' else text.replace('*:02/5:00','*:03/5:10')
        path.write_text(text);meta['file_sha256'][name]=sha256(path.read_bytes()).hexdigest()
    elif damage=='model':meta['artifact_sha256']='f'*64
    elif damage=='extra_file':write(out/'unexpected.conf',b'unbound')
    else:libraries.write_text('{}')
    write(out/'family.json',encode(meta))
    with pytest.raises((ValueError,OSError)):m.verify(out,guard=lambda:None)


def test_retained_serving_family_uses_frozen_geometry_and_exact_external_selection(tmp_path,monkeypatch):
    """Metadata-only serving fixture; physical admission is tested separately."""
    from hashlib import sha256
    m,args,settings,record,libraries,out=fixture(tmp_path,monkeypatch)
    stage=args['stage'];pin=sha256((stage/'deployment.json').read_bytes()).hexdigest()
    binary=tmp_path/'python3.12';write(binary,b'explicit unit interpreter bytes',0o500)
    interpreter=dict(path=str(binary),sha256=sha256(binary.read_bytes()).hexdigest())
    path=Path(settings['candidate_path']);candidate=json.loads(path.read_bytes())
    candidate['runtime']['base_runtime']['interpreter_sha256']=interpreter['sha256'];write(path,encode(candidate))
    record=dict(record,schema='earthship-household-cycle-deployment/v3',model_verification={'unit':'metadata'},score_dispatch={'unit':'metadata'})
    def selected(actual,expected_deployment_sha256=None):
        if actual!=stage or expected_deployment_sha256!=pin:raise ValueError('external stage pin differs')
        return record
    monkeypatch.setattr(m,'_stage_record',selected)
    monkeypatch.setattr(deployment(),'verify_stage',selected)
    import household_forecast_score as scoring
    monkeypatch.setattr(scoring,'read_score_dispatch',lambda *a,**k:{})
    write(stage/'sources/openhab/scripts/household_forecast_score.py',b'# original unit metadata\n',0o644)
    template=(stage/'service.conf').read_text();write(stage/'service.conf',template.replace('--code-revision','--stage '+str(stage)+' --code-revision').encode())
    m.prepare(stage,libraries,out,guard=lambda:None,deployment_sha256=pin,interpreter=interpreter)
    assert m.verify(out,guard=lambda:None)['interpreter']==interpreter
    import astro_geometry_worker
    def unavailable(*a,**k):raise ValueError('current geometry unavailable')
    monkeypatch.setattr(astro_geometry_worker,'runtime_identity',unavailable)
    assert m.verify_retained_serving_family(out,expected_deployment_sha256=pin,guard=lambda:None)['interpreter']==interpreter
    with pytest.raises(ValueError,match='current geometry'):m.verify(out,guard=lambda:None)
    with pytest.raises(ValueError):m.verify_retained_serving_family(out,expected_deployment_sha256='f'*64,guard=lambda:None)


def shared_fixture(tmp_path,monkeypatch):
    """Metadata-only serving family; numerical admission is separate."""
    from hashlib import sha256
    m,args,settings,record,libraries,out=fixture(tmp_path,monkeypatch)
    stage=args['stage'];pin=sha256((stage/'deployment.json').read_bytes()).hexdigest()
    record=dict(record,schema='earthship-household-cycle-deployment/v3',model_verification={},score_dispatch={})
    def selected(actual,expected_deployment_sha256=None):
        if actual!=stage or expected_deployment_sha256!=pin:raise ValueError('external stage pin differs')
        return record
    monkeypatch.setattr(m,'_stage_record',selected)
    import household_forecast_score
    monkeypatch.setattr(household_forecast_score,'read_score_dispatch',lambda *a,**kw:{})
    scripts=stage/'sources/openhab/scripts'
    write(scripts/'household_forecast_score.py',b'SHARED_THERMAL_SCORE = True\n',0o644)
    for name in ('shared_thermal_origin','shared_thermal_outcomes','shared_thermal_schedule','shared_thermal_performance','shared_thermal_retention'):
        write(scripts/'household'/(name+'.py'),b'# metadata fixture\n',0o644)
    template=(stage/'service.conf').read_text()
    write(stage/'service.conf',template.replace('--code-revision','--stage '+str(stage)+' --code-revision').encode())
    return m,args,libraries,out,pin


def test_shared_score_family_roundtrip_preserves_other_units_and_selected_store(tmp_path,monkeypatch):
    m,args,libraries,out,pin=shared_fixture(tmp_path,monkeypatch)
    store=tmp_path/'shared-state';stage=args['stage'];plain=tmp_path/'plain-family'
    m.prepare(stage,libraries,plain,guard=lambda:None,deployment_sha256=pin)
    m.prepare(stage,libraries,out,guard=lambda:None,deployment_sha256=pin,shared_state_store=store)
    family=m.verify(out,guard=lambda:None)
    assert family['shared_state_store']==str(store)
    assert m.selected_shared_state_store(stage,deployment_sha256=pin,guard=lambda:None)==str(store)
    assert (out/'score.conf').read_text().count('--shared-state-store '+str(store))==1
    for name in ('forecast.conf','score-timer.conf','thermal-native-geometry-prepare.service','thermal-native-geometry-prepare.timer'):
        assert (out/name).read_bytes()==(plain/name).read_bytes()
    assert family['schedule']==m.verify(plain,guard=lambda:None)['schedule']
    with pytest.raises(ValueError,match='stage differs'):
        m.selected_shared_state_store(stage,deployment_sha256='f'*64,guard=lambda:None)


@pytest.mark.parametrize('damage',['flag','helper','path','metadata'])
def test_unqualified_or_changed_shared_family_refused(tmp_path,monkeypatch,damage):
    m,args,libraries,out,pin=shared_fixture(tmp_path,monkeypatch)
    stage=args['stage'];store=tmp_path/'shared-state'
    if damage=='flag':write(stage/'sources/openhab/scripts/household_forecast_score.py',b'# old scorer\n',0o644)
    elif damage=='helper':(stage/'sources/openhab/scripts/household/shared_thermal_performance.py').unlink()
    elif damage=='path':store=tmp_path/'unsafe path'
    if damage!='metadata':
        with pytest.raises(ValueError):m.prepare(stage,libraries,out,guard=lambda:None,deployment_sha256=pin,shared_state_store=store)
        assert not out.exists();return
    m.prepare(stage,libraries,out,guard=lambda:None,deployment_sha256=pin,shared_state_store=store)
    value=json.loads((out/'family.json').read_bytes());value['shared_state_store']=str(tmp_path/'other')
    write(out/'family.json',encode(value))
    with pytest.raises(ValueError,match='metadata|contract'):m.verify(out,guard=lambda:None)


@pytest.mark.parametrize('shared',[False,True])
def test_training_successor_preserves_verified_shared_selection_without_inference(tmp_path,monkeypatch,shared):
    from household_native_training import prepare_successor_family
    m,args,libraries,out,pin=shared_fixture(tmp_path,monkeypatch)
    store=tmp_path/'shared-state' if shared else None;stage=args['stage']
    m.prepare(stage,libraries,out,guard=lambda:None,deployment_sha256=pin,shared_state_store=store)
    before={p:p.read_bytes() for p in out.iterdir()}
    successor=tmp_path/'successor-family'
    result=prepare_successor_family(stage,libraries,successor,previous=dict(stage=str(stage),deployment_sha256=pin),
        deployment_sha256=pin,guard=lambda:None)
    assert result['live_units_changed'] is False
    assert m.verify(successor,guard=lambda:None).get('shared_state_store')==(None if store is None else str(store))
    assert (successor/'score.conf').read_bytes()==(out/'score.conf').read_bytes()
    assert all(p.read_bytes()==raw for p,raw in before.items())
