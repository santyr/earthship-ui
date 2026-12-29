"""Draft one coherent private native service family without installing it."""
from pathlib import Path
from hashlib import sha256
import json,os,stat


def prepare(stage,libraries,output,*,guard,deployment_sha256=None,interpreter=None,shared_state_store=None,common_capture=None):
    import household_cycle_deploy as deploy
    from household_native_geometry_prepare import _library_paths
    from astro_geometry_worker import runtime_identity
    stage,libraries,output=map(deploy._path,(stage,libraries,output))
    guard();interpreter=_interpreter_reference(interpreter);record=_stage_record(stage,deployment_sha256)
    if record['schema'] not in ('earthship-household-cycle-deployment/v2','earthship-household-cycle-deployment/v3'):
        raise ValueError('explicit native deployment stage required')
    original=deploy._bytes(libraries,private=True);paths=_library_paths(original)
    cycle=json.loads(deploy._bytes(stage/'cycle.json',private=True));config=deploy._path(cycle['forecast_config'])
    settings=json.loads(deploy._bytes(config,private=True))
    if settings['artifact_sha256']!=record['artifact_sha256'] or settings['runtime_sha256']!=record['runtime_sha256']:
        raise ValueError('native family model selection differs')
    geometry=json.loads(deploy._bytes(record['native_originals']['geometry']['path'],private=True,maximum=4*1024*1024))
    expected=geometry['native_runtime']
    actual=runtime_identity(paths,binding_version=expected['binding_version'],guard=guard)
    if actual!=expected:raise ValueError('native family libraries differ from fitted geometry')
    serving=record['schema']=='earthship-household-cycle-deployment/v3'
    _model_interpreter(settings,interpreter,serving=serving)
    if serving:
        from household_forecast_score import read_score_dispatch
        read_score_dispatch(stage,deployment_sha256=deployment_sha256,guard=guard)
    files=_render(stage,config,libraries,deployment_sha256=deployment_sha256 if serving else None,interpreter=interpreter,shared_state_store=shared_state_store,common_capture=common_capture,
        candidate_sources=record['source_manifest'])
    guard()
    if deploy._bytes(libraries,private=True)!=original or _stage_record(stage,deployment_sha256)!=record:
        raise ValueError('native family original configuration changed')
    if output.exists() or output.is_symlink():raise ValueError('distinct private native family output required')
    deploy._directory(output.parent);output.mkdir(mode=0o700)
    for name,raw in files.items():deploy._write(output/name,raw)
    family=_metadata(stage,libraries,original,actual,record,files,interpreter=interpreter,shared_state_store=shared_state_store,common_capture=common_capture)
    deploy._write(output/'family.json',deploy._encode(family));guard()
    if (_interpreter_reference(interpreter)!=interpreter or deploy._bytes(libraries,private=True)!=original or _stage_record(stage,deployment_sha256)!=record or
        any(deploy._bytes(output/name,private=True)!=raw for name,raw in files.items())):
        raise ValueError('native family draft readback differs')
    return dict(status='native_family_staged',artifact_sha256=family['artifact_sha256'],runtime_sha256=family['runtime_sha256'],
        live_units_changed=False,automatic_actuation=False)


def _verify_weather_sources(weather_path, candidate_sources):
    """Check the selected weather reader against the *candidate* stage before drafting units."""
    import household_cycle_deploy as deploy
    raw = deploy._bytes(weather_path, private=True, maximum=65536)
    weather = json.loads(raw)
    manifest = weather.get('runtime_manifest') if isinstance(weather, dict) else None
    if not isinstance(manifest, dict) or not manifest:
        raise ValueError('selected weather runtime manifest required')
    for name, digest in manifest.items():
        if name not in candidate_sources or candidate_sources[name] != digest:
            raise ValueError('selected weather source differs from candidate stage: ' + name)


def _extended_score_window(stage):
    # The caller verifies the complete immutable stage first. Old sealed stages
    # retain their exact original family bytes during an owned upgrade.
    import household_cycle_deploy as deploy
    source=stage/'sources/openhab/scripts/household_forecast_score.py'
    return b'\nSCORE_LIFETIME_SECONDS = 120\n' in b'\n'+deploy._bytes(source)


def _forecast_cpu_quota(stage):
    # The staged driver explicitly opts into the production CPU profile. Keep
    # earlier sealed families byte-identical during upgrade verification.
    import household_cycle_deploy as deploy
    source=stage/'sources/openhab/scripts/household_cycle.py'
    return '100%' if b"\nFORECAST_CPU_QUOTA = '100%'\n" in b'\n'+deploy._bytes(source) else '20%'


def _score_cpu_quota(stage):
    import household_cycle_deploy as deploy
    source=stage/'sources/openhab/scripts/household_forecast_score.py'
    return '100%' if b"\nSCORE_CPU_QUOTA = '100%'\n" in b'\n'+deploy._bytes(source) else '20%'


def _frequent_current_scores(stage):
    import household_cycle_deploy as deploy
    source=stage/'sources/openhab/scripts/household_forecast_score.py'
    return b'\nSCORE_CURRENT_PERIOD_MINUTES = 10\n' in b'\n'+deploy._bytes(source)


def _native_only_scores(stage):
    # Sealed earlier families retain their original legacy routing metadata.
    import household_cycle_deploy as deploy
    source=stage/'sources/openhab/scripts/household_forecast_score.py'
    return b'\nSCORE_HISTORY_PERIOD_MINUTES = 10\n' in b'\n'+deploy._bytes(source)


def _score_calendars(stage):
    """Derive both rendered and effective timers from the sealed scorer."""
    import household_cycle_deploy as deploy
    source = stage/'sources/openhab/scripts/household_forecast_score.py'
    lines = deploy._bytes(source).splitlines()
    offsets = [line for line in lines if line.startswith(b'NATIVE_SCORE_OFFSET_SECOND')]
    if offsets and offsets != [b'NATIVE_SCORE_OFFSET_SECOND = 40']:
        raise ValueError('unsupported native scoring offset')
    launch = [line for line in lines if line.startswith(b'NATIVE_SCORE_LAUNCH_SECOND')]
    if launch:
        if offsets or launch != [b'NATIVE_SCORE_LAUNCH_SECOND = 40'] or not _shared_job_pool(stage):
            raise ValueError('unsupported native score launch offset')
        if not any(line.startswith(b'def _launch_native_score(') for line in lines):
            raise ValueError('staged native score launcher required')
    # Earlier stages must reproduce their original timer bytes on rollback.
    calendars = ['*-*-* *:01/5:40 UTC' if offsets else '*-*-* *:01/5:00 UTC']
    if _independent_battery_slot(stage):
        calendars.append('*-*-* *:08/10:20 UTC')
    return calendars


def _independent_battery_slot(stage):
    import household_cycle_deploy as deploy
    scripts=stage/'sources/openhab/scripts';raw=b'\n'+deploy._bytes(scripts/'household_forecast_score.py')
    if b'\nBATTERY_SCORE_PERIOD_MINUTES = 10\n' not in raw:return False
    if (b'\nBATTERY_SCORE_OFFSET_MINUTE = 8\n' not in raw or b'\nBATTERY_SCORE_OFFSET_SECOND = 20\n' not in raw
        or not (scripts/'household_battery_score.py').is_file()):raise ValueError('complete independent battery opportunity required')
    return True


def _shared_job_pool(stage):
    import household_cycle_deploy as deploy
    scripts=stage/'sources/openhab/scripts'
    policy=scripts/'household_cycle_resources.py'
    if not policy.exists() or b'\nSHARED_PRODUCTION_POOL = True\n' not in b'\n'+deploy._bytes(policy):
        return False
    for name in ('run','launch','pool','budget','start'):
        if not (scripts/('household_job_'+name+'.py')).is_file():
            raise ValueError('complete sealed shared launcher required')
    return True


def _shared_command(raw, scripts, seconds, *, minimum_mib=256, preferred_mib=512, admission_wait=0, score_wait=False):
    rows=raw.decode().splitlines()
    commands=[i for i,line in enumerate(rows) if line.startswith('ExecStart=') and line!='ExecStart=']
    if len(commands)!=1:raise ValueError('one shared worker command required')
    i=commands[0]
    rows[i]='ExecStart=/usr/bin/python3 '+str(scripts/'household_job_run.py')+(
        f' --production --minimum-mib {minimum_mib} --preferred-mib {preferred_mib}'
        f' --tasks 24 --seconds {seconds}')+(
        f' --admission-wait-seconds {admission_wait}' if admission_wait else '')+' -- '+rows[i][10:]
    if score_wait:
        # The weather release pins the unmodified job launcher. Delay only
        # its invocation for this service, preserving every launcher argument.
        entry = scripts/'household_forecast_score.py'
        rows[i] = f'ExecStart=/usr/bin/python3 {entry} --defer-admission ' + rows[i][10:]
    return ('\n'.join(rows)+'\n').encode()



def _interpreter_reference(value):
    import household_cycle_deploy as deploy
    if value is None:return None
    if not isinstance(value,dict) or set(value)!={'path','sha256'}:raise ValueError('closed original native interpreter required')
    from thermal_model.graduation_policy import _sha
    path=deploy._path(value['path']);_sha(value['sha256']);info=path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1 or info.st_mode&0o222 or
            not info.st_mode&stat.S_IXUSR or info.st_size>64000000 or sha256(deploy._bytes(path,maximum=64000000)).hexdigest()!=value['sha256']):
        raise ValueError('unchanged owned retained native interpreter required')
    return dict(path=str(path),sha256=value['sha256'])


def _model_interpreter(settings,interpreter,*,serving):
    if interpreter is None:return
    import household_cycle_deploy as deploy
    if not serving:raise ValueError('explicit receipt-serving model required for retained interpreter')
    candidate=json.loads(deploy._bytes(settings['candidate_path'],private=True))
    if candidate['runtime']['base_runtime']['interpreter_sha256']!=interpreter['sha256']:
        raise ValueError('retained interpreter differs from admitted model')


def _shared_score_store(stage,value,pin):
    if value is None:return None
    import household_cycle_deploy as deploy
    if pin is None:raise ValueError('owned serving deployment required for shared scoring')
    path=deploy._path(value);scripts=stage/'sources/openhab/scripts'
    raw=b'\n'+deploy._bytes(scripts/'household_forecast_score.py')
    if b'\nSHARED_THERMAL_SCORE = True\n' not in raw:
        raise ValueError('staged shared thermal scoring capability required')
    for name in ('shared_thermal_origin','shared_thermal_outcomes','shared_thermal_schedule','shared_thermal_performance','shared_thermal_retention'):
        deploy._bytes(scripts/'household'/(name+'.py'))
    return str(path)


def _common_capture_reference(stage,value,pin):
    if value is None:return None
    import household_cycle_deploy as deploy
    from household_native_common_capture import read_config
    if pin is None or not isinstance(value,dict) or set(value)!={'path','sha256'}:
        raise ValueError('pinned serving common capture selection required')
    scripts=stage/'sources/openhab/scripts'
    if b"'--shared-common-capture-config'" not in deploy._bytes(scripts/'household_cycle.py'):
        raise ValueError('staged common capture entry required')
    deploy._bytes(scripts/'household_native_common_capture.py')
    settings,_=read_config(value['path'],value['sha256'])
    if 'history_catalog' in settings:
        worker=deploy._bytes(scripts/'component_household_worker.py')
        if not all(flag in worker for flag in (b'--shared-history-catalog',b'--shared-history-max-segments')):
            raise ValueError('staged common history catalog writer required')
        deploy._bytes(scripts/'household/state_history_catalog.py')
        if 'calibrated_receipt_selection' in settings:
            if not all(flag in worker for flag in (b'--multiday-receipt-selection',b'--multiday-receipt-selection-sha256')):
                raise ValueError('staged calibrated receipt retry reader required')
            deploy._bytes(scripts/'household/calibrated_receipt_selection.py')
    return dict(path=str(deploy._path(value['path'])),sha256=value['sha256'])


def selected_common_capture(stage,*,deployment_sha256,guard):
    import household_cycle_deploy as deploy
    stage=deploy._path(stage);root=stage.parent/'family'
    if not (root/'family.json').exists():return None
    family=verify(root,guard=guard)
    if family['stage']!=str(stage) or family['deployment_sha256']!=deployment_sha256:
        raise ValueError('selected common capture family stage differs')
    return family.get('common_capture')


def selected_shared_state_store(stage,*,deployment_sha256,guard):
    """Carry the verified owner's explicit scoring selection into retraining."""
    import household_cycle_deploy as deploy
    stage=deploy._path(stage);root=stage.parent/'family'
    if not (root/'family.json').exists():return None
    family=verify(root,guard=guard)
    if family['stage']!=str(stage) or family['deployment_sha256']!=deployment_sha256:
        raise ValueError('selected shared scoring family stage differs')
    return family.get('shared_state_store')


def _render(stage,config,libraries,*,deployment_sha256=None,interpreter=None,shared_state_store=None,common_capture=None,candidate_sources=None):
    import household_cycle_deploy as deploy
    interpreter=_interpreter_reference(interpreter)
    scripts=stage/'sources/openhab/scripts'
    shared_state_store=_shared_score_store(stage,shared_state_store,deployment_sha256)
    common_capture=_common_capture_reference(stage,common_capture,deployment_sha256)
    packed_arguments=''
    if common_capture is not None:
        from household_native_common_capture import read_config
        capture_settings,_=read_config(common_capture['path'],common_capture['sha256'])
        if candidate_sources is not None:
            _verify_weather_sources(capture_settings['weather_config'], candidate_sources)
        if shared_state_store!=capture_settings['shared_state_store']:raise ValueError('same shared capture and scoring store required')
        packed=capture_settings.get('packed_archive')
        if packed is not None:
            if (b'--shared-archive-journal' not in deploy._bytes(scripts/'household/packed_archive_rollover.py') or
                    b'selected_packed_read' not in deploy._bytes(scripts/'household_forecast_score.py')):
                raise ValueError('staged packed scoring reader required')
            if b'from .weather_originals import read_weather_blob' not in deploy._bytes(scripts/'household/forecast_originals.py'):
                raise ValueError('staged retained forecast reader must select packed custody')
            packed_arguments=' --shared-archive-journal '+packed['journal']+' --shared-archive-intent-sha256 '+packed['intent_sha256']
    pin='' if deployment_sha256 is None else ' --deployment-sha256 '+deployment_sha256
    environment='Environment="PYTHONPATH='+str(scripts)+':/home/sat/Solar_PV/analytics/src"\n'
    caps='\n'.join(key+'='+value for key,value in deploy.LIMITS.items())+'\n'
    service=('[Unit]\nDescription=Prepare the selected native thermal forecast geometry\n\n[Service]\nType=oneshot\n'
        'Environment=EARTHSHIP_QUALIFICATION_FIT=0 EARTHSHIP_REMOTE_QUALIFICATION_FIT=0\n'
        'Environment=OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1\n'+environment+
        'ExecStart=/usr/bin/python3 '+str(scripts/'household_native_geometry_prepare.py')+' --config '+str(config)+
        ' --libraries '+str(libraries)+' --stage '+str(stage)+pin+'\n'+caps+'OOMPolicy=kill\nUMask=0077\n')
    timer=('[Unit]\nDescription=Prepare native geometry before the existing forecast warm slot\n\n[Timer]\n'
        'OnCalendar=*-*-* *:03/5:05 UTC\nAccuracySec=1s\nRandomizedDelaySec=0\nPersistent=false\n'
        'Unit=thermal-native-geometry-prepare.service\n\n[Install]\nWantedBy=timers.target\n')
    score=('[Service]\n'+environment+'ExecStart=\nExecStart=/usr/bin/python3 '+str(scripts/'household_forecast_score.py')+
        ' --config '+str(config)+' --stage '+str(stage)+pin+('' if shared_state_store is None else ' --shared-state-store '+shared_state_store)+packed_arguments+'\n')
    score_timer=('[Timer]\nOnCalendar=\nOnCalendar=*-*-* *:01/5:00 UTC\nOnCalendar=*-*-* *:02/5:00 UTC\n')
    forecast=deploy._bytes(stage/'service.conf',private=True)
    if deployment_sha256 is not None:
        from thermal_model.graduation_policy import _sha
        _sha(deployment_sha256)
        rows=forecast.decode().splitlines()
        commands=[index for index,line in enumerate(rows) if line.startswith('ExecStart=') and line!='ExecStart=']
        if len(commands)!=1 or '--deployment-sha256' in rows[commands[0]]:
            raise ValueError('one inert receipt-serving forecast template required')
        if ' --stage '+str(stage) not in rows[commands[0]]:raise ValueError('serving stage template binding required')
        rows[commands[0]]+=pin;forecast=('\n'.join(rows)+'\n').encode()
        score_timer=('[Timer]\nOnCalendar=\n'+''.join('OnCalendar=*-*-* *:'+minute+'/5:10 UTC\n' for minute in ('00','01','02','03')))
    if deployment_sha256 is not None and _extended_score_window(stage):
        score+='TimeoutStartSec=130\n'
        score_timer='[Timer]\nOnCalendar=\n'+''.join('OnCalendar='+slot+'\n' for slot in _score_calendars(stage))
    if deployment_sha256 is not None and _forecast_cpu_quota(stage)=='100%':
        forecast+=b'CPUQuota=100%\n'
    if deployment_sha256 is not None and _score_cpu_quota(stage)=='100%':
        score+='CPUQuota=100%\n'
    files={'forecast.conf':forecast,
        'score.conf':score.encode(),'score-timer.conf':score_timer.encode(),
        'thermal-native-geometry-prepare.service':service.encode(),'thermal-native-geometry-prepare.timer':timer.encode()}
    if common_capture is not None:
        from household_native_common_capture import CLOCK
        rows=files['forecast.conf'].decode().splitlines()
        commands=[i for i,line in enumerate(rows) if line.startswith('ExecStart=') and line!='ExecStart=']
        if len(commands)!=1:raise ValueError('one common capture entry required')
        rows[commands[0]]+=' --shared-common-capture-config '+common_capture['path']+' --shared-common-capture-sha256 '+common_capture['sha256']
        files['forecast.conf']=('\n'.join(rows)+'\n').encode()
        files['forecast-timer.conf']=('[Timer]\nOnCalendar=\nOnCalendar='+CLOCK+'\n').encode()
    if interpreter is not None:
        for name in ('forecast.conf','score.conf','thermal-native-geometry-prepare.service'):
            rows=files[name].decode().splitlines()
            commands=[i for i,line in enumerate(rows) if line.startswith('ExecStart=') and line!='ExecStart=']
            if len(commands)!=1 or not rows[commands[0]].startswith('ExecStart=/usr/bin/python3 '):
                raise ValueError('one original inner numerical worker required')
            rows[commands[0]]='ExecStart='+interpreter['path']+' '+rows[commands[0]][len('ExecStart=/usr/bin/python3 '):]
            files[name]=('\n'.join(rows)+'\n').encode()
    if deployment_sha256 is not None and _shared_job_pool(stage):
        for name,seconds in (('forecast.conf',90),('score.conf',120 if _extended_score_window(stage) else 60),
                ('thermal-native-geometry-prepare.service',90)):
            memory = {}
            if name == 'forecast.conf' and common_capture is not None:
                # Reproduce historical family bytes when verifying a rollback.
                import household_cycle_deploy as deploy
                policy = scripts/'household/source_handoff.py'
                if policy.exists() and b'\nCAPTURE_MEMORY_MIB = (640, 768)\n' in b'\n'+deploy._bytes(policy):
                    memory = {'minimum_mib': 640, 'preferred_mib': 768}
                    capture = deploy._bytes(scripts/'household_native_common_capture.py')
                    if b'\nCAPTURE_ADMISSION_WAIT_SECONDS = 5\n' in b'\n'+capture:
                        launcher = deploy._bytes(scripts/'household_job_run.py')
                        if (b"parser.add_argument('--admission-wait-seconds'" not in launcher or
                                b'\nWARM_LEAD_SECONDS = 57\n' not in b'\n'+capture):
                            raise ValueError('staged capture admission wait launcher and warm window required')
                        memory['admission_wait'] = 5
            elif name == 'score.conf' and common_capture is not None:
                # Only the pinned scorer opts in. Older releases must reproduce
                # their original service files during handoff and recovery.
                import household_cycle_deploy as deploy
                scorer = scripts/'household_forecast_score.py'
                if b'\nSCORE_MEMORY_MIB = (256, 768)\n' in b'\n'+deploy._bytes(scorer):
                    memory = {'minimum_mib': 256, 'preferred_mib': 768}
            elif name == 'thermal-native-geometry-prepare.service':
                # Read the sealed stage so prior families retain their exact bytes.
                import household_cycle_deploy as deploy
                preparer = scripts/'household_native_geometry_prepare.py'
                if preparer.exists() and b'\nGEOMETRY_ADMISSION_WAIT_SECONDS = 7\n' in b'\n'+deploy._bytes(preparer):
                    launcher = deploy._bytes(scripts/'household_job_run.py')
                    if b"parser.add_argument('--admission-wait-seconds'" not in launcher:
                        raise ValueError('staged geometry admission wait launcher required')
                    memory['admission_wait'] = 7
            if name == 'score.conf' and _extended_score_window(stage):
                # Keep timer ownership fixed across a source-only handoff.
                scorer = deploy._bytes(scripts/'household_forecast_score.py')
                memory['score_wait'] = b'NATIVE_SCORE_LAUNCH_SECOND = 40' in scorer.splitlines()
            files[name]=_shared_command(files[name],scripts,seconds,**memory)
    return files


def _metadata(stage,libraries,original,actual,record,files,*,interpreter=None,shared_state_store=None,common_capture=None):
    import household_cycle_deploy as deploy
    result=dict(schema='earthship-native-thermal-service-family/v1',stage=str(stage),
        deployment_sha256=sha256(deploy._bytes(stage/'deployment.json',private=True)).hexdigest(),
        libraries_path=str(libraries),libraries_sha256=sha256(original).hexdigest(),native_library_runtime=actual,
        artifact_sha256=record['artifact_sha256'],runtime_sha256=record['runtime_sha256'],
        file_sha256={name:sha256(raw).hexdigest() for name,raw in files.items()},
        original_forecast_warm_clock='*-*-* *:04/5:45 UTC',score_service_timeout_seconds=60,
        schedule=dict(score_offsets_seconds=[60,120],preparer_offset_seconds=185,preparer_timeout_seconds=90,
            forecast_warm_offset_seconds=285,issue_offset_seconds=315),
        live_units_changed=False,automatic_actuation=False)
    if record['schema']=='earthship-household-cycle-deployment/v3':
        result.update(schema='earthship-native-thermal-service-family/v2',model_verification=record['model_verification'],
            score_dispatch=record['score_dispatch'],score_slot_roles=dict(current=[0,2],legacy=[1,3]))
        result['schedule']['score_offsets_seconds']=[10,70,130,190]
        if _extended_score_window(stage):
            result['score_service_timeout_seconds']=130
            result['score_slot_roles']=dict(current=[1],legacy=[6],period_minutes=10)
            result['schedule'].update(score_offsets_seconds=[60],score_work_timeout_seconds=120,
                score_cycle_period_seconds=300,score_role_period_seconds=600,score_stop_offset_seconds=180)
            if _frequent_current_scores(stage):
                result['score_slot_roles']=dict(current=[1,11],historical=[16],legacy=[6],period_minutes=20)
                result['schedule']['score_role_period_seconds']=1200
            if _native_only_scores(stage):
                result['score_slot_roles']=dict(current=[1,11],historical=[6,16],period_minutes=20)
            if _independent_battery_slot(stage):
                result['score_slot_roles']['battery']=[8,18]
                result['schedule'].update(battery_score_offsets_seconds=[500],battery_score_period_seconds=600,
                    battery_work_timeout_seconds=20,battery_total_timeout_seconds=45)
    if interpreter is not None:
        if record['schema']!='earthship-household-cycle-deployment/v3':raise ValueError('receipt-serving retained interpreter family required')
        result.update(schema='earthship-native-thermal-service-family/v3',interpreter=_interpreter_reference(interpreter))
    if shared_state_store is not None:
        if record['schema']!='earthship-household-cycle-deployment/v3':raise ValueError('owned serving shared scoring family required')
        result['shared_state_store']=str(deploy._path(shared_state_store))
    if common_capture is not None:
        from household_native_common_capture import CLOCK
        result['common_capture']=_common_capture_reference(stage,common_capture,result['deployment_sha256'])
        result['forecast_capture_clock']=CLOCK
        result['schedule']['forecast_warm_offset_seconds']=258
    return result


def _stage_record(stage,pin=None):
    import household_cycle_deploy as deploy
    if pin is None:return deploy.verify_stage(stage)
    from thermal_model.graduation_policy import _sha
    if sha256(deploy._bytes(stage/'deployment.json',private=True)).hexdigest()!=_sha(pin):raise ValueError('external native family deployment pin differs')
    return deploy.verify_stage(stage,expected_deployment_sha256=pin)


def verify(output,*,guard):
    """Verify an active Google family, including its Google-only score dispatch."""
    return _verify(output,guard=guard)


def verify_handoff_baseline(output,*,expected_deployment_sha256,guard):
    """Check a retired receipt family's ownership bytes without selecting it."""
    from thermal_model.graduation_policy import _sha
    return _verify(output,guard=guard,baseline_deployment_sha256=_sha(expected_deployment_sha256))


def verify_retained_serving_family(output,*,expected_deployment_sha256,guard):
    """Verify original ownership without replacing frozen geometry with today."""
    from thermal_model.graduation_policy import _sha
    return _verify(output,guard=guard,baseline_deployment_sha256=_sha(expected_deployment_sha256),retained_serving=True)


def selected_interpreter(stage,*,deployment_sha256,guard,retained=False):
    import household_cycle_deploy as deploy
    stage=deploy._path(stage);root=stage.parent/'family';path=root/'family.json'
    try:path.lstat()
    except FileNotFoundError:return None
    value=json.loads(deploy._bytes(path,private=True))
    if value.get('schema')!='earthship-native-thermal-service-family/v3':return None
    family=verify_retained_serving_family(root,expected_deployment_sha256=deployment_sha256,guard=guard) if retained else verify(root,guard=guard)
    if family['stage']!=str(stage) or family['deployment_sha256']!=deployment_sha256:raise ValueError('selected family interpreter stage differs')
    return family['interpreter']


def _verify(output,*,guard,baseline_deployment_sha256=None,retained_serving=False):
    """Reconstruct the draft from pinned originals, rather than trusting its hashes."""
    import household_cycle_deploy as deploy
    from household_native_geometry_prepare import _library_paths
    from astro_geometry_worker import runtime_identity
    output=deploy._directory(output);guard()
    raw=deploy._bytes(output/'family.json',private=True);family=json.loads(raw)
    interpreter=_interpreter_reference(family.get('interpreter'))
    if (family.get('schema')=='earthship-native-thermal-service-family/v3')!=(interpreter is not None):raise ValueError('explicit retained interpreter family schema required')
    stage=deploy._path(family['stage']);libraries=deploy._path(family['libraries_path'])
    pin=family.get('deployment_sha256') if family.get('schema') in ('earthship-native-thermal-service-family/v2','earthship-native-thermal-service-family/v3') else None
    def selected_record():
        if baseline_deployment_sha256 is not None:
            if family.get('schema') not in ('earthship-native-thermal-service-family/v2','earthship-native-thermal-service-family/v3') or pin!=baseline_deployment_sha256:
                raise ValueError('external retired-family deployment pin differs')
            if retained_serving:return deploy.verify_stage(stage,expected_deployment_sha256=baseline_deployment_sha256)
            return deploy.verify_handoff_baseline(stage,expected_deployment_sha256=baseline_deployment_sha256)
        return _stage_record(stage,pin)
    record=selected_record()
    if record['schema'] not in ('earthship-household-cycle-deployment/v2','earthship-household-cycle-deployment/v3'):
        raise ValueError('explicit native deployment stage required')
    original=deploy._bytes(libraries,private=True);paths=_library_paths(original)
    cycle=json.loads(deploy._bytes(stage/'cycle.json',private=True));config=deploy._path(cycle['forecast_config'])
    settings=json.loads(deploy._bytes(config,private=True))
    if baseline_deployment_sha256 is not None and not retained_serving:
        if (settings.get('schema') in deploy.GOOGLE_SCHEMAS or
                set(settings)!=deploy._baseline_configuration_fields(settings.get('schema'))):
            raise ValueError('closed retired receipt-family configuration required')
    if settings['artifact_sha256']!=record['artifact_sha256'] or settings['runtime_sha256']!=record['runtime_sha256']:
        raise ValueError('native family model selection differs')
    geometry=json.loads(deploy._bytes(record['native_originals']['geometry']['path'],private=True,maximum=4*1024*1024))
    library_runtime=geometry['native_runtime']
    # A retired family contributes frozen ownership metadata, not executable
    # geometry. The new family independently verifies today's collector/JARs.
    if baseline_deployment_sha256 is None:
        actual=runtime_identity(paths,binding_version=library_runtime['binding_version'],guard=guard)
        if actual!=library_runtime:raise ValueError('native family libraries differ from fitted geometry')
    if record['schema']=='earthship-household-cycle-deployment/v3' and baseline_deployment_sha256 is None:
        from household_forecast_score import read_score_dispatch
        read_score_dispatch(stage,deployment_sha256=pin,guard=guard)
    _model_interpreter(settings,interpreter,serving=record['schema']=='earthship-household-cycle-deployment/v3')
    files=_render(stage,config,libraries,deployment_sha256=pin,interpreter=interpreter,shared_state_store=family.get('shared_state_store'),common_capture=family.get('common_capture'))
    expected=_metadata(stage,libraries,original,library_runtime,record,files,interpreter=interpreter,shared_state_store=family.get('shared_state_store'),common_capture=family.get('common_capture'))
    if family!=expected or {path.name for path in output.iterdir()}!=set(files)|{'family.json'}:
        raise ValueError('native family metadata or membership differs')
    if any(deploy._bytes(output/name,private=True)!=content for name,content in files.items()):
        raise ValueError('native family service contract differs')
    guard()
    if (_interpreter_reference(interpreter)!=interpreter or deploy._bytes(output/'family.json',private=True)!=raw or
        deploy._bytes(libraries,private=True)!=original or selected_record()!=record or
        any(deploy._bytes(output/name,private=True)!=content for name,content in files.items())):
        raise ValueError('native family originals changed during verification')
    return family


OBSERVATION_SCHEDULE_SCHEMA='earthship-native-observation-schedule/v1'
CATALOG_OBSERVATION_SCHEDULE_SCHEMA='earthship-native-observation-schedule/v2'
OBSERVATION_FILES={
    'observation_capture_service':'household-observation-capture.service',
    'observation_capture_timer':'household-observation-capture.timer',
    'observation_delivery_service':'household-observation-delivery.service',
    'observation_delivery_path':'household-observation-delivery.path',
}


def _observation_schedule_files(family,*,baseline_advice,openhab_projection,history_store,
                                history_catalog=None,history_max_segments=None):
    """Render separate wakeups of the existing owner; never a second publisher."""
    import household_cycle_deploy as deploy
    from household_native_common_capture import read_config
    if type(baseline_advice) is not bool or type(openhab_projection) is not bool:
        raise ValueError('explicit observation presentation flags required')
    reference=family.get('common_capture')
    if reference is None or family.get('shared_state_store') is None:
        raise ValueError('existing common capture and shared publication owner required')
    common,_=read_config(reference['path'],reference['sha256'])
    if common['shared_state_store']!=family['shared_state_store']:
        raise ValueError('same observation and forecast publication store required')
    history=common.get('history_catalog')
    if history is not None and (history_store is not None or history_catalog!=history['path']
                                 or history_max_segments!=history['max_segments']):
        raise ValueError('same observation and forecast history catalog required')
    stage=deploy._path(family['stage']);scripts=stage/'sources/openhab/scripts'
    worker=scripts/'component_household_worker.py'
    worker_bytes=deploy._bytes(worker)
    if not all(flag in worker_bytes for flag in
            (b'--shared-observations',b'--shared-observation-capture',b'--shared-dispatch-observations')):
        raise ValueError('complete staged existing-owner observation entry required')
    interpreter=family.get('interpreter',{}).get('path','/usr/bin/python3')
    # verify() owns stage/interpreter custody; this helper cannot install files.
    record=_stage_record(stage,family['deployment_sha256'])
    revision=record['code_revision']
    arguments=['--publish','--shared-observations','--state',common['state'],
        '--view',common['view'],'--observation',common['observation_path'],
        '--profile',common['profile_path'],'--profile-sha256',common['profile_sha256'],
        '--shared-state-store',common['shared_state_store'],'--shared-state-revision',revision,
        '--shared-state-max-bytes',str(common['maximum_store_bytes'])]
    packed=common.get('packed_archive')
    if packed is not None:
        if b'--shared-archive-journal' not in deploy._bytes(scripts/'household/packed_archive_rollover.py'):
            raise ValueError('staged packed observation worker required')
        arguments.extend(['--shared-archive-journal',packed['journal'],
                          '--shared-archive-intent-sha256',packed['intent_sha256']])
    if baseline_advice:arguments.append('--shared-baseline-advice')
    if openhab_projection:arguments.append('--shared-openhab-projection')
    if history_store is not None:arguments.extend(['--shared-history-store',str(deploy._path(history_store))])
    if history_catalog is not None or history_max_segments is not None:
        if (history_store is not None or history_catalog is None or type(history_max_segments) is not int
                or history_max_segments<1):
            raise ValueError('one explicit bounded observation history catalog required')
        if not all(flag in worker_bytes for flag in (b'--shared-history-catalog',b'--shared-history-max-segments')):
            raise ValueError('staged observation catalog writer required')
        deploy._bytes(scripts/'household/state_history_catalog.py')
        arguments.extend(['--shared-history-catalog',str(deploy._path(history_catalog)),
                          '--shared-history-max-segments',str(history_max_segments)])
    from household_native_common_capture import history_membership_arguments
    for flag, values in history_membership_arguments(common).items():
        if values:
            if flag.encode() not in worker_bytes:
                raise ValueError('staged packed history observation writer required')
            deploy._bytes(scripts/'household/state_history_membership_pack.py')
            deploy._bytes(scripts/'household/state_history_membership_rollover.py')
            arguments.extend([flag, *values])
    shared=' '.join(arguments)
    environment=('Environment=PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1\n'
        'Environment="PYTHONPATH='+str(scripts)+':/home/sat/Solar_PV/analytics/src"\n')
    def service(description,command):
        return ('[Unit]\nDescription='+description+'\n\n[Service]\nType=oneshot\n'
            'WorkingDirectory='+str(stage/'sources')+'\n'+environment+'ExecStart='+command+'\n'
            'TimeoutStartSec=105\nTimeoutStopSec=15\nRestart=no\nUMask=0077\n'
            'MemoryMax=256M\nMemorySwapMax=0\nTasksMax=24\nCPUQuota=20%\nNice=15\nIOSchedulingClass=idle\nIOWeight=10\n').encode()
    capture=('/usr/bin/python3 '+str(scripts/'household_job_run.py')+
        ' --production --minimum-mib 256 --preferred-mib 768 --tasks 24 --seconds 90 -- '+
        interpreter+' '+str(worker)+' '+shared+' --shared-observation-capture')
    # The lightweight existing-worker entry claims readiness BEFORE launching
    # the unchanged bounded admission attempt. It never nests admission scopes.
    delivery=interpreter+' '+str(worker)+' '+shared+' --shared-dispatch-observations'
    return {
        'household-observation-capture.service':service('Capture original household observations through the existing owner',capture),
        'household-observation-capture.timer':('[Unit]\nDescription=Capture household observations between forecast issues\n\n[Timer]\n'
            'OnCalendar=*-*-* *:*:00,30 UTC\nAccuracySec=1s\nRandomizedDelaySec=0\nPersistent=false\n'
            'Unit=household-observation-capture.service\n\n[Install]\nWantedBy=timers.target\n').encode(),
        'household-observation-delivery.service':service('Deliver retained observations through the existing owner',delivery),
        'household-observation-delivery.path':('[Unit]\nDescription=Deliver ready original household observations\n\n[Path]\n'
            'PathExists='+common['shared_state_store']+'/observation-capture-ready.json\n'
            'Unit=household-observation-delivery.service\n\n[Install]\nWantedBy=default.target\n').encode(),
    }


def prepare_observation_schedule(family,output,*,guard,baseline_advice=False,openhab_projection=False,
                                 history_store=None,history_catalog=None,history_max_segments=None):
    """Stage optional scheduling separately from approved native-family selection."""
    import household_cycle_deploy as deploy
    family=deploy._directory(family);output=deploy._path(output);guard()
    original=deploy._bytes(family/'family.json',private=True);selected=verify(family,guard=guard)
    options=dict(baseline_advice=baseline_advice,openhab_projection=openhab_projection,
        history_store=None if history_store is None else str(deploy._path(history_store)))
    schema=OBSERVATION_SCHEDULE_SCHEMA
    if history_catalog is not None or history_max_segments is not None:
        options.update(history_catalog=None if history_catalog is None else str(deploy._path(history_catalog)),
                       history_max_segments=history_max_segments)
        schema=CATALOG_OBSERVATION_SCHEDULE_SCHEMA
    files=_observation_schedule_files(selected,**options)
    metadata=dict(schema=schema,family_path=str(family),
        family_sha256=sha256(original).hexdigest(),options=options,
        file_sha256={name:sha256(raw).hexdigest() for name,raw in files.items()},
        install_authorized=False,live_units_changed=False,automatic_actuation=False)
    guard()
    if deploy._bytes(family/'family.json',private=True)!=original or verify(family,guard=guard)!=selected:
        raise ValueError('observation family changed during preparation')
    if output.exists() or output.is_symlink():raise ValueError('distinct private observation schedule output required')
    deploy._directory(output.parent);output.mkdir(mode=0o700)
    for name,raw in files.items():deploy._write(output/name,raw)
    deploy._write(output/'observation-schedule.json',deploy._encode(metadata))
    return verify_observation_schedule(output,guard=guard)


def verify_observation_schedule(output,*,guard):
    """Reconstruct every unit from the original verified family and options."""
    import household_cycle_deploy as deploy
    output=deploy._directory(output);guard()
    raw=deploy._bytes(output/'observation-schedule.json',private=True);metadata=json.loads(raw)
    fields={'schema','family_path','family_sha256','options','file_sha256',
        'install_authorized','live_units_changed','automatic_actuation'}
    options=metadata.get('options')
    option_fields={'baseline_advice','openhab_projection','history_store'}
    schema=metadata.get('schema')
    if schema==CATALOG_OBSERVATION_SCHEDULE_SCHEMA:
        option_fields.update(('history_catalog','history_max_segments'))
    if (set(metadata)!=fields or schema not in (OBSERVATION_SCHEDULE_SCHEMA,CATALOG_OBSERVATION_SCHEDULE_SCHEMA) or
            any(metadata[k] is not False for k in ('install_authorized','live_units_changed','automatic_actuation')) or
            not isinstance(options,dict) or set(options)!=option_fields or
            (schema==CATALOG_OBSERVATION_SCHEDULE_SCHEMA and options['history_catalog'] is None)):
        raise ValueError('closed unselected observation schedule required')
    family=deploy._directory(metadata['family_path']);original=deploy._bytes(family/'family.json',private=True)
    if sha256(original).hexdigest()!=metadata['family_sha256']:raise ValueError('original observation family differs')
    selected=verify(family,guard=guard);files=_observation_schedule_files(selected,**metadata['options'])
    if (metadata['file_sha256']!={name:sha256(content).hexdigest() for name,content in files.items()} or
            {p.name for p in output.iterdir()}!=set(files)|{'observation-schedule.json'} or
            any(deploy._bytes(output/name,private=True)!=content for name,content in files.items())):
        raise ValueError('observation schedule membership or service bytes differ')
    guard()
    if (deploy._bytes(output/'observation-schedule.json',private=True)!=raw or
            deploy._bytes(family/'family.json',private=True)!=original or verify(family,guard=guard)!=selected or
            _observation_schedule_files(selected,**metadata['options'])!=files or
            any(deploy._bytes(output/name,private=True)!=content for name,content in files.items())):
        raise ValueError('observation schedule originals changed during verification')
    return metadata


def prepare_score_dispatch(*,historical_selections,output,guard):
    """Bind only Google serving history, without a legacy scorer or self pin."""
    import household_cycle_deploy as deploy
    from household_dispatch_validation import MAX_HISTORICAL_SCORE_SELECTIONS
    from household.codec import loads
    from thermal_model.graduation_policy import _sha
    from copy import deepcopy
    output=deploy._path(output);deploy._directory(output.parent)
    if output.exists() or output.is_symlink():raise ValueError('distinct owned score dispatch output required')
    if type(historical_selections) is not tuple or len(historical_selections)>MAX_HISTORICAL_SCORE_SELECTIONS:
        raise ValueError('bounded explicit historical score selection tuple required')
    references=[];historical=[];seen=set()
    def retained(stage,pin):
        guard();stage=deploy._directory(stage);pin=_sha(pin)
        raw=deploy._bytes(stage/'deployment.json',private=True,maximum=131072)
        if sha256(raw).hexdigest()!=pin:raise ValueError('retained scoring stage pin differs')
        record=deploy.verify_stage(stage,expected_deployment_sha256=pin)
        if record['schema']!='earthship-household-cycle-deployment/v3':raise ValueError('Google receipt-serving history required')
        cycle=deploy._bytes(stage/'cycle.json',private=True,maximum=8192)
        config=deploy._path(loads(cycle)['forecast_config'])
        original=deploy._bytes(config,private=True,maximum=8192)
        if loads(original).get('schema')!='earthship-weathernext-thermal-live-config/v2':
            raise ValueError('Google-only historical model configuration required')
        return ((stage/'deployment.json',raw),(stage/'cycle.json',cycle),(config,original))
    for reference in deepcopy(historical_selections):
        if not isinstance(reference,dict) or set(reference)!={'stage','deployment_sha256'}:
            raise ValueError('closed explicit historical deployment pin required')
        stage=deploy._directory(reference['stage'])
        if str(stage) in seen:raise ValueError('unique retained scoring stages required')
        seen.add(str(stage));references.extend(retained(stage,reference['deployment_sha256']))
        historical.append(dict(stage=str(stage),deployment_sha256=reference['deployment_sha256']))
    record=dict(schema='earthship-native-score-dispatch/v2',current='current',historical=historical)
    raw=deploy._encode(record)
    if len(raw)>131072:raise ValueError('bounded owned score dispatch record required')
    def unchanged():
        guard()
        if any(deploy._bytes(path,private=True,maximum=131072)!=original for path,original in references):
            raise ValueError('retained score selection changed during package preparation')
        for selection in historical:retained(selection['stage'],selection['deployment_sha256'])
    unchanged();deploy._write(output,raw);unchanged()
    if deploy._bytes(output,private=True,maximum=131072)!=raw:raise ValueError('score dispatch readback differs')
    return dict(status='native_score_dispatch_staged',path=str(output),sha256=sha256(raw).hexdigest(),
        live_units_changed=False,automatic_actuation=False)
