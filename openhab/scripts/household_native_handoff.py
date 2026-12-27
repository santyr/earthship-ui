"""Reconcile a private native handoff with both currently owned service stages.

This module seals and verifies proposed changes. It performs no installation,
unit reload, timer activation, model fitting, publication or physical action.
"""
from hashlib import sha256
import json
from pathlib import Path
import os
import household_cycle_deploy as deploy
import household_native_family as family_api

SCHEMA='earthship-native-thermal-handoff/v1'
MAX_HISTORY_PROOF_BYTES=32000000
FILES={'forecast':'forecast.conf','score':'score.conf','score_timer':'score-timer.conf',
       'preparer_service':'thermal-native-geometry-prepare.service','preparer_timer':'thermal-native-geometry-prepare.timer'}


def _history_settings(family):
    reference=None if family is None else family.get('common_capture')
    if reference is None:return None
    from household_native_common_capture import read_config
    settings,_=read_config(reference['path'],reference['sha256'])
    history = settings.get('history_catalog')
    archive = settings.get('history_membership_archive')
    return history if archive is None else {**history, 'membership_archive': archive}


def _require_history_custody(selected,previous,state,*,guard,capacity=None):
    """Changing the numerical source cannot change the selected history owner."""
    history,original=_history_settings(selected),_history_settings(previous)
    if capacity is not None:
        from household_native_source_upgrade import supported_capacity_step
        old, new = capacity['previous'], capacity['selected']
        if (not history or not original or original['max_segments'] != capacity['previous']
                or history != dict(original, max_segments=capacity['selected'])
                or not supported_capacity_step(old, new)
                or capacity['proof']['previous_limit'] != min(old, new)
                or capacity['proof']['proposed_limit'] != max(old, new)
                or capacity['proof']['catalog_sha256'] != capacity['catalog_sha256']
                or state is None or state['state_id'] != capacity['proof']['state_id']):
            raise ValueError('capacity custody differs from confirmed predecessor')
        original=dict(original, max_segments=capacity['selected'])
    checkpoint=state is not None and 'history_checkpoint' in state['component_status']
    if original is not None and (history is None or any(
            history[key] != original[key] for key in ('path', 'max_segments', 'legacy_ledger'))):
        raise ValueError('native handoff must preserve the exact history catalog selection')
    previous_archive = None if original is None else original.get('membership_archive')
    next_archive = None if history is None else history.get('membership_archive')
    if history is None:
        if checkpoint:raise ValueError('committed history checkpoint requires a catalog-compatible writer')
        return False

    from household.state_history_catalog import (
        _checkpoint, _membership_page, history_membership_capacity, open_history_catalog, read_history_checkpoint,
    )
    from household.state_history_membership_pack import HistoryMembershipPack
    from pathlib import Path

    root = Path(history['path'])
    archive = None
    if next_archive is not None:
        archive = HistoryMembershipPack(next_archive['directory'], catalog=root,
                                        manifest_sha256=next_archive['sha256'])
    options=dict(max_segments=history['max_segments'],guard=guard)
    with open_history_catalog(history['path'],**options) as (pin,layout):
        if capacity is not None and (pin != capacity['catalog_sha256'] or len(layout['retained']) + 1 != min(old, new)):
            raise ValueError('capacity catalog changed during handoff')
        ancestry=layout['retained']
        oldest=ancestry[0]['directory'] if ancestry else layout['active']
        if oldest!=history['legacy_ledger']:
            raise ValueError('history catalog must preserve the original flat ledger')
        if original is None and (ancestry or layout['previous'] is not None or checkpoint):
            raise ValueError('first catalog selection requires the original unsplit ledger')
        if checkpoint:
            watermark = state['history']['event_watermark']
            read_history_checkpoint(history['path'],watermark,**options)
            if archive is not None:
                for prefix, digest in _checkpoint(root, watermark).get('pages', {}).items():
                    guard()
                    _membership_page(root/'membership', prefix, digest, membership_pack=archive)
        elif original is None and state is not None and state['history'].get('event_watermark') is not None:
            from household.state_history import HistoryStore
            if HistoryStore(oldest,read_only=True).references()!=state['history']:
                raise ValueError('initial catalog ledger must match the incumbent state history')
        if previous_archive is not None and next_archive != previous_archive:
            archived = HistoryMembershipPack(previous_archive['directory'], catalog=root,
                                              manifest_sha256=previous_archive['sha256'])
            if archive is not None:
                archive.require_handoff_from(archived, guard=guard)
                budget = history_membership_capacity(root, membership_pack=archive, **options)['membership']
                if budget['charged_bytes'] > budget['maximum_bytes']:
                    raise ValueError('membership rotation exceeds the retained archive budget')
            archived.custody_head.require_loose_membership(root/'membership', guard=guard)
        guard()
    return True


def _require_shared_storage_compatibility(selected,previous,record,previous_record,*,guard,capacity=None):
    """Refuse an unqualified writer downgrade after observation custody enters.

    Stage/family verification belongs to the caller. This recognizes only the
    exact currently executing component closure, not a filename capability or
    numerical/model approval. A different compatible closure needs its own
    qualification before it can be admitted here.
    """
    guard()
    store=selected.get('shared_state_store')
    old_store=None if previous is None else previous.get('shared_state_store')
    if old_store is not None and store!=old_store:
        raise ValueError('handoff must preserve the existing shared publication store')
    if store is None:return
    root=deploy._path(store)
    marker='openhab/scripts/household/observation_originals.py'
    required=previous_record is not None and marker in previous_record['source_manifest']
    # Presence is conservative, including an empty directory or a broken link.
    # Never parse or repair pending metadata to make a downgrade admissible.
    for name in ('observation-originals','observation-capture-ready.json','observation-capture-request.json'):
        path=root/name
        required=required or path.exists() or path.is_symlink()
    state=None
    if (root/'current.json').exists() or (root/'current.json').is_symlink():
        from household.state_publication import read_current
        state=read_current(root)
        required=required or state is not None and 'observation_original' in state['component_status']
    history_required=_require_history_custody(selected,previous,state,guard=guard,capacity=capacity)
    if required or history_required:
        from weather_learning.production_pv_runtime import runtime_manifest
        expected=runtime_manifest()
        if any(record['source_manifest'].get(name)!=pin for name,pin in expected.items()):
            if history_required:
                raise ValueError('history catalog requires a qualified compatible component writer')
            raise ValueError('observation storage requires a qualified compatible component writer')
    guard()


STARTUP_GATE = 'earthship-native-startup-readiness.service'
STARTUP_DROPIN = '90-native-startup-readiness.conf'
STARTUP_DROPIN_BYTES = (
    f'[Unit]\nRequires={STARTUP_GATE}\nAfter={STARTUP_GATE}\n'.encode()
)
STARTUP_GATED_NATIVE_TRIGGERS = frozenset({
    'thermal-provisional-forecast.timer', 'thermal-provisional-score.timer',
    'thermal-native-geometry-prepare.timer', 'household-observation-capture.timer',
    'household-observation-delivery.path',
})
STARTUP_ROUTE_FIELDS = ('Requires', 'After', 'NeedDaemonReload')


def _unit_definition(path):
    fields = ('FragmentPath', 'DropInPaths', *STARTUP_ROUTE_FIELDS)
    raw = deploy._systemctl('show', path.name, *[f'--property={name}' for name in fields])
    return dict(row.split('=', 1) for row in raw.splitlines() if '=' in row)


def _family_dropins(state, root, name, *, historical_absence=False):
    """Exclude only the owned independent startup prerequisite from family comparison."""
    paths = state.get('DropInPaths', '').split()
    if name not in STARTUP_GATED_NATIVE_TRIGGERS:
        return paths
    gate = root / (name + '.d') / STARTUP_DROPIN
    values = [STARTUP_GATE in state.get(field, '').split() for field in ('Requires', 'After')]
    if any(Path(path).name == STARTUP_DROPIN and path != str(gate) for path in paths):
        raise ValueError('Unexpected native startup prerequisite path')
    if str(gate) not in paths:
        observation_trigger = name in (
            family_api.OBSERVATION_FILES['observation_capture_timer'],
            family_api.OBSERVATION_FILES['observation_delivery_path'],
        )
        if (observation_trigger and state.get('LoadState') == 'not-found'
                and state.get('ActiveState') == 'inactive'
                and state.get('FragmentPath') == '' and not paths and not any(values)
                and (historical_absence or not os.path.lexists(root / name))
                and state.get('NeedDaemonReload') == 'no'
                and (gate.exists() or gate.is_symlink())
                and deploy._bytes(gate, private=True) == STARTUP_DROPIN_BYTES):
            return []
        if any(values) or gate.exists() or gate.is_symlink():
            raise ValueError('Unexpected native startup prerequisite route')
        return paths
    if (paths.count(str(gate)) != 1 or not all(values)
            or state.get('NeedDaemonReload') != 'no'
            or deploy._bytes(gate, private=True) != STARTUP_DROPIN_BYTES):
        raise ValueError('Exact native startup prerequisite drop-in required')
    return [path for path in paths if path != str(gate)]


def _reference(path,*,private=False,maximum=deploy.MAX_BYTES):
    path=deploy._path(path);raw=deploy._bytes(path,private=private,maximum=maximum)
    return dict(path=str(path),sha256=sha256(raw).hexdigest()),raw


def _score_override(stage,config):
    scripts=stage/'sources/openhab/scripts'
    return ('[Service]\nEnvironment="PYTHONPATH='+str(scripts)+':/home/sat/Solar_PV/analytics/src"\n'
        'ExecStart=\nExecStart=/usr/bin/python3 '+str(scripts/'household_forecast_score.py')+
        ' --config '+str(config)+' --stage '+str(stage)+'\n').encode()


def _rows(raw,key):
    return [row.split('=',1)[1] for row in raw.decode('utf-8').splitlines() if row.startswith(key+'=')]


def verify_intake_transition(selected,previous,*,transition):
    """Explicit feature recovery preserves all non-intake inputs and ownership."""
    from household_cycle_sources import CONFIG_SCHEMAS
    if transition not in ('enable','disable'):raise ValueError('explicit intake transition required')
    for cycle in (selected,previous):
        if not isinstance(cycle,dict) or set(cycle)!=CONFIG_SCHEMAS.get(cycle.get('schema')):
            raise ValueError('closed intake transition cycles required')
    enabled=lambda cycle:cycle['schema'] in ('earthship-household-cycle-config/v2','earthship-household-cycle-config/v3')
    if (enabled(selected),enabled(previous))!=((True,False) if transition=='enable' else (False,True)):
        raise ValueError('intake transition direction differs or is unchanged')
    excluded={'schema','evidence_directory','forecast_config','source_handoff_store','source_handoff_storage'}
    base=lambda cycle:{k:v for k,v in cycle.items() if k not in excluded}
    if base(selected)!=base(previous):raise ValueError('intake transition cannot change original cycle inputs')
    active=selected if enabled(selected) else previous
    store=Path(active['source_handoff_store']);cache=Path(active['observation_cache'])
    if not store.is_absolute() or store.parent!=cache.parent or store in {Path(active[key]) for key in ('forecast_config','retained_energy_parameters','evidence_directory','observation_cache')}:
        raise ValueError('same-owner distinct intake required')


def _cycle_inputs_match(selected,previous,*,upgrade,intake_transition=None):
    """An externally pinned upgrade may add intake, preserving every old input."""
    if intake_transition is not None:
        if not upgrade:return False
        try:verify_intake_transition(selected,previous,transition=intake_transition)
        except (ValueError,TypeError,KeyError):return False
        return True
    ignored={'evidence_directory','forecast_config'}
    stripped=lambda cycle:{k:v for k,v in cycle.items() if k not in ignored}
    if stripped(selected)==stripped(previous):return True
    if not upgrade:return False
    from household_cycle_sources import CONFIG_SCHEMAS
    old_schema=previous.get('schema');new_schema=selected.get('schema')
    transitions={'earthship-household-cycle-config/v1':{'earthship-household-cycle-config/v2','earthship-household-cycle-config/v3'},
                 'earthship-household-cycle-config/v2':{'earthship-household-cycle-config/v3'}}
    if (new_schema not in transitions.get(old_schema,set()) or
            set(selected)!=CONFIG_SCHEMAS.get(new_schema) or set(previous)!=CONFIG_SCHEMAS.get(old_schema)):
        return False
    # Stage validation already requires the distinct intake to share the cache's
    # owner. Existing store/policy fields cannot be redirected or removed here.
    additions=set(selected)-set(previous)
    return {k:v for k,v in stripped(selected).items() if k not in additions|{'schema'}}=={
        k:v for k,v in stripped(previous).items() if k!='schema'}


def _assemble(family,previous_forecast_stage,previous_score_stage,*,guard,previous_family=None,previous_deployment_sha256=None,history_proof=None,intake_transition=None,_history_checks=None,observation_schedule=None,previous_observation_schedule=None,capacity_catalog_sha256=None):
    family,forecast,score=map(deploy._directory,(family,previous_forecast_stage,previous_score_stage))
    guard();selected=family_api.verify(family,guard=guard);stage=deploy._directory(selected['stage'])
    serving=selected['schema'] in ('earthship-native-thermal-service-family/v2','earthship-native-thermal-service-family/v3')
    upgrade=previous_family is not None
    if upgrade!=(previous_deployment_sha256 is not None):raise ValueError('paired previous family and external pin required')
    if intake_transition is not None and (not upgrade or intake_transition not in ('enable','disable')):
        raise ValueError('externally pinned intake transition required')
    old_family=None;old_selected=None;reset=False
    def previous_family_record():
        if reset:
            return family_api.verify_handoff_baseline(old_family,
                expected_deployment_sha256=previous_deployment_sha256,guard=guard)
        return family_api.verify(old_family,guard=guard)
    if upgrade:
        # Determine source transition only from the externally pinned original.
        deploy.verify_handoff_baseline(forecast,expected_deployment_sha256=previous_deployment_sha256)
        previous_cycle=json.loads(deploy._bytes(forecast/'cycle.json',private=True))
        previous_settings=json.loads(deploy._bytes(previous_cycle['forecast_config'],private=True,maximum=8192))
        reset=previous_settings.get('schema') not in deploy.GOOGLE_SCHEMAS
        old_family=deploy._directory(previous_family);old_selected=previous_family_record()
        if (not serving or old_selected['schema'] not in ('earthship-native-thermal-service-family/v2','earthship-native-thermal-service-family/v3') or
                old_selected['deployment_sha256']!=previous_deployment_sha256 or
                forecast!=score or str(forecast)!=old_selected['stage'] or forecast==stage):
            raise ValueError('explicit previous owned receipt family pin required')
    def stage_record(path):
        if upgrade and path==forecast:
            verifier=deploy.verify_handoff_baseline if reset else deploy.verify_stage
            return verifier(path,expected_deployment_sha256=previous_deployment_sha256)
        if path==stage:return deploy.verify_stage(path,**({'expected_deployment_sha256':selected['deployment_sha256']} if serving else {}))
        return deploy.verify_handoff_baseline(path)
    records=[stage_record(path) for path in (stage,forecast,score)]
    capacity=None
    if capacity_catalog_sha256 is not None:
        if (not upgrade or reset or intake_transition is not None
                or observation_schedule is None or previous_observation_schedule is None):
            raise ValueError('paired capacity-only upgrade required')
        from household_native_source_upgrade import verify_capacity_reselection
        from household_history_transition import inspect
        def forecast_bytes(directory):
            cycle=json.loads(deploy._bytes(directory/'cycle.json',private=True))
            return deploy._bytes(deploy._path(cycle['forecast_config']),private=True,maximum=8192)
        capacity=verify_capacity_reselection(records[1],records[0],forecast_bytes(forecast),
            forecast_bytes(stage),previous_capture=old_selected['common_capture'],
            selected_capture=selected['common_capture'],catalog_sha256=capacity_catalog_sha256,guard=guard)
        ref=(old_selected if capacity['previous'] < capacity['selected'] else selected)['common_capture']
        proof=inspect(ref['path'],ref['sha256'],guard=guard)
        if proof['catalog_sha256'] != capacity_catalog_sha256:
            raise ValueError('capacity predecessor generation changed')
        capacity['proof']=proof
    _require_shared_storage_compatibility(selected,old_selected,records[0],
        records[1] if upgrade else None,guard=guard,capacity=capacity)
    if serving:
        from household_forecast_score import read_score_dispatch
        dispatch=read_score_dispatch(stage,deployment_sha256=selected['deployment_sha256'],guard=guard)
        if reset:
            if dispatch['historical']:raise ValueError('initial Google cohort requires an empty score history')
        elif upgrade:
            previous_dispatch=read_score_dispatch(forecast,deployment_sha256=previous_deployment_sha256,guard=guard)
            required=[dict(stage=str(forecast),deployment_sha256=previous_deployment_sha256),*previous_dispatch['historical']]
            omitted=[row for row in required if row not in dispatch['historical']]
            if omitted:
                if history_proof is None:raise ValueError('upgrade must retain all Google native score backlogs')
                from household_dispatch_validation import historical_inventory
                from household_native_history import validate_partition
                from datetime import datetime,timezone
                proof_bytes=deploy._bytes(history_proof,private=True,maximum=MAX_HISTORY_PROOF_BYTES)
                proof=json.loads(proof_bytes)
                validate_partition(proof)
                if proof['references']!=previous_dispatch['historical']+[required[0]] or required[0] in omitted:
                    raise ValueError('history retirement must bind exact original dispatch and retain incumbent')
                current,check=historical_inventory(proof,proof_bytes=proof_bytes,now=datetime.now(timezone.utc),
                    guard=guard,custody=_history_checks is not None)
                if any(row not in proof['retired'] or row not in current['retired'] or row in current['retained'] for row in omitted):
                    raise ValueError('retired history still required')
                if _history_checks is not None:
                    _history_checks.append(check)
    cycles=[json.loads(deploy._bytes(path/'cycle.json',private=True)) for path in (stage,forecast,score)]
    current,old_forecast,old_score=records
    if (any(record['service_file']!=current['service_file'] for record in records[1:]) or
        old_forecast['protected_runtime_sources']!=old_score['protected_runtime_sources'] or
        any(not _cycle_inputs_match(cycles[0],cycle,upgrade=upgrade,intake_transition=intake_transition) for cycle in cycles[1:]) or cycles[1]['forecast_config']!=cycles[2]['forecast_config']):
        raise ValueError('same owned forecast inputs, cache and previous fitted sources required')
    configs=[deploy._path(cycle['forecast_config']) for cycle in cycles]
    settings=[json.loads(deploy._bytes(path,private=True,maximum=8192)) for path in configs]
    if set(settings[1])!=deploy._baseline_configuration_fields(settings[1].get('schema')):
        raise ValueError('closed original handoff baseline required')
    selection={'schema','candidate_path','evidence_directory','geometry_directory','artifact_sha256','runtime_sha256',
        'model_receipt_path','model_receipt_sha256'}
    if settings[1].get('schema') not in deploy.GOOGLE_SCHEMAS:
        selection|={'forecast_dsn_file','weather_source'}
    if {k:v for k,v in settings[0].items() if k not in selection}!={k:v for k,v in settings[1].items() if k not in selection}:
        raise ValueError('native selection cannot change source endpoints, credentials or shared lock')
    # Each stage already pins its own originals and fitted source closure.
    # A Google-only reset must not import or require the old model's runtime.
    # All local source selections and the shared lock remain equal above.
    service=deploy._path(current['service_file']);base=service.parent
    if observation_schedule is None and previous_observation_schedule is None:
        paths=[base/name for name in family_api.OBSERVATION_FILES.values()]
        paths.extend((base/directory/name) for directory,name in (
            ('timers.target.wants','household-observation-capture.timer'),
            ('default.target.wants','household-observation-delivery.path')))
        if any(path.exists() or path.is_symlink() for path in paths):
            raise ValueError('installed observation scheduling requires an explicit paired transition')
    if service.name!='thermal-provisional-forecast.service':raise ValueError('fixed owned forecast service required')
    score_service=base/'thermal-provisional-score.service'
    forecast_timer=base/'thermal-provisional-forecast.timer';score_timer=base/'thermal-provisional-score.timer'
    targets={
        'forecast':base/'thermal-provisional-forecast.service.d'/'zzzz-household-cycle.conf',
        'score':base/'thermal-provisional-score.service.d'/'zzzz-household-score.conf',
        'score_timer':base/'thermal-provisional-score.timer.d'/'zzzz-household-native-timer.conf',
        'preparer_service':base/'thermal-native-geometry-prepare.service',
        'preparer_timer':base/'thermal-native-geometry-prepare.timer'}
    selected_files=dict(FILES);previous_files=dict(FILES)
    if selected.get('common_capture') is not None:selected_files['forecast_timer']='forecast-timer.conf'
    if old_selected is not None and old_selected.get('common_capture') is not None:previous_files['forecast_timer']='forecast-timer.conf'
    if 'forecast_timer' in selected_files or 'forecast_timer' in previous_files:
        targets['forecast_timer']=base/'thermal-provisional-forecast.timer.d'/'zzzz-household-native-forecast-timer.conf'
    originals={};raws={}
    for role,path,private in (
        ('forecast_service',service,False),('score_service',score_service,False),
        ('forecast_timer',forecast_timer,False),('score_timer',score_timer,False),
        ('forecast_override',targets['forecast'],True),('score_override',targets['score'],True)):
        originals[role],raws[role]=_reference(path,private=private)
    previous_raws=([deploy._bytes(old_family/FILES[role],private=True) for role in ('forecast','score')]
        if upgrade else [deploy._bytes(forecast/'service.conf',private=True),_score_override(score,configs[2])])
    if upgrade:
        for role in ('score_timer','preparer_service','preparer_timer',*(['forecast_timer'] if 'forecast_timer' in previous_files else [])):
            originals[role+'_override'],raws[role+'_override']=_reference(targets[role],private=True)
            if raws[role+'_override']!=deploy._bytes(old_family/previous_files[role],private=True):
                raise ValueError('exact previous owned native family files required')
    if raws['forecast_override']!=previous_raws[0] or raws['score_override']!=previous_raws[1]:
        raise ValueError('exact previous owned forecast and score overrides required')
    for path,expected_dropins,expected_raw in ((service,[str(targets['forecast'])],previous_raws[0]),
            (score_service,[str(targets['score'])],previous_raws[1]),(forecast_timer,[str(targets['forecast_timer'])] if 'forecast_timer' in previous_files else [],None),
            (score_timer,[str(targets['score_timer'])] if upgrade else [],None),
            *(((targets['preparer_service'],[],raws['preparer_service_override']),
               (targets['preparer_timer'],[],None)) if upgrade else ())):
        definition=_unit_definition(path)
        if definition.get('FragmentPath')!=str(path) or _family_dropins(definition, base, path.name) != expected_dropins:
            raise ValueError('owned unit fragment or drop-in inventory differs')
        if expected_raw is not None:
            state=deploy._service_state(path)
            limits=dict(deploy.EFFECTIVE_LIMITS)
            if b'CPUQuota=100%\n' in expected_raw:
                limits['CPUQuotaPerSecUSec']='1s'
            if any(state.get(k)!=v for k,v in limits.items()) or not deploy._entry_matches(state,expected_raw):
                raise ValueError('effective owned command or resource limits differ')
    expected_score_caps={**deploy.LIMITS,'TimeoutStartSec':'60'}
    if any(_rows(raws['score_service'],key)!=[value] for key,value in expected_score_caps.items()):
        raise ValueError('original scorer resource or timeout contract differs')
    if _rows(raws['forecast_timer'],'OnCalendar')!=[selected['original_forecast_warm_clock']]:
        raise ValueError('original forecast warm clock differs')
    if _rows(raws['score_timer'],'OnCalendar')!=['*-*-* *:'+slot+'/5:10 UTC' for slot in ('00','01','02','03')]:
        raise ValueError('original scorer clocks differ')
    files=selected_files
    changes={}
    for role,target in targets.items():
        target=deploy._path(target)
        previous=originals.get(role+'_override')
        if previous is None and (target.exists() or target.is_symlink()):raise ValueError('new handoff target already exists')
        desired=None
        if role in files:desired,_=_reference(family/files[role],private=True)
        if desired is None and (role!='forecast_timer' or previous is None):raise ValueError('only owned obsolete capture timer may be removed')
        changes[role]=dict(target=str(target),previous=previous,desired=desired)
    family_ref,_=_reference(family/'family.json',private=True)
    record=dict(schema=SCHEMA,family=str(family),family_sha256=family_ref['sha256'],
        previous_forecast_stage=str(forecast),previous_score_stage=str(score),
        previous_deployment_sha256={role:sha256(deploy._bytes(path/'deployment.json',private=True)).hexdigest()
            for role,path in (('forecast',forecast),('score',score))},
        deployment_sha256=selected['deployment_sha256'],artifact_sha256=selected['artifact_sha256'],
        runtime_sha256=selected['runtime_sha256'],originals=originals,changes=changes,
        creator_source_sha256=sha256(deploy._bytes(Path(__file__))).hexdigest(),
        live_units_changed=False,automatic_actuation=False)
    guard()
    if serving:record.update(schema='earthship-native-thermal-handoff/v2',model_verification=selected['model_verification'],score_dispatch=selected['score_dispatch'])
    if upgrade:
        previous_ref,_=_reference(old_family/'family.json',private=True)
        if previous_family_record()!=old_selected:raise ValueError('previous native family changed')
        record.update(schema='earthship-native-thermal-handoff/v3',previous_family=previous_ref)
        if intake_transition is not None:record.update(schema='earthship-native-thermal-handoff/v4',intake_transition=intake_transition)
    if any(stage_record(path)!=old for path,old in zip((stage,forecast,score),records)):
        raise ValueError('handoff stage originals changed')
    if family_api.verify(family,guard=guard)!=selected or any(_reference(row['path'],private=role.endswith('override'))[0]!=row for role,row in originals.items()):
        raise ValueError('handoff unit or family originals changed')
    if history_proof is not None:record['history_proof']=_reference(history_proof,private=True,maximum=MAX_HISTORY_PROOF_BYTES)[0]
    if observation_schedule is not None or previous_observation_schedule is not None:
        observation=_observation_changes(family,old_family if upgrade else None,base,
            observation_schedule,previous_observation_schedule,guard=guard,capacity=capacity)
        if capacity is not None:record['history_capacity']=capacity
        record.update(schema='earthship-native-thermal-handoff/v5',observation_schedules=observation['references'])
        record['changes'].update(observation['changes'])
        record['observation_enablement']=observation['enablement']
    record['handoff_sha256']=sha256(deploy._encode(record)).hexdigest()
    return record


def _observation_enablement(root):
    """Snapshot enable links; file installation never creates or removes them."""
    from household_native_lifecycle import fingerprint
    result={}
    for directory,name in (('timers.target.wants','household-observation-capture.timer'),
            ('default.target.wants','household-observation-delivery.path')):
        path=root/directory/name
        result[str(path)]=fingerprint(path,link=True) if path.exists() or path.is_symlink() else None
        if result[str(path)] is not None and result[str(path)][-1]!=str(root/name):
            raise ValueError('exact owned observation enablement link required')
    return result


def _observation_units_inactive(root):
    from household_native_install import _effective_state
    for name in family_api.OBSERVATION_FILES.values():
        state=_effective_state(name)
        if (state.get('LoadState') not in ('loaded','not-found') or
                state.get('ActiveState')!='inactive' or
                (state.get('MainPID')!='0' if name.endswith('.service') else state.get('MainPID','0') not in ('','0')) or
                _family_dropins(state, root, name) or
                (state.get('FragmentPath')!=str(root/name) if state.get('LoadState')=='loaded' else state.get('FragmentPath','')!='')):
            raise ValueError('observation actors must be inactive with exact owned definitions')


def _verify_capacity_options(options,capacity):
    if set(options) != {'previous','selected'}:
        raise ValueError('capacity transition needs both observation owners')
    original,target=options['previous'],options['selected']
    if (original.get('history_max_segments')!=capacity['previous']
            or original.get('history_catalog') is None or original.get('history_store') is not None
            or deploy._encode(target)!=deploy._encode(dict(original,history_max_segments=capacity['selected']))):
        raise ValueError('only the paired observation capacity may change')


def _observation_changes(family,previous_family,root,current,previous,*,guard,capacity=None):
    references={};schedules={};options={}
    for role,path,expected in (('selected',current,family),('previous',previous,previous_family)):
        if path is None:references[role]=None;continue
        if expected is None:raise ValueError('previous observation schedule requires its native family')
        path=deploy._directory(path);value=family_api.verify_observation_schedule(path,guard=guard)
        if value['family_path']!=str(expected):raise ValueError('observation schedule must bind the exact native family')
        references[role]=_reference(path/'observation-schedule.json',private=True)[0]
        schedules[role]=path
        options[role]=value['options']
    if capacity is not None:
        _verify_capacity_options(options,capacity)
    elif 'selected' in options and 'previous' in options:
        target,original=options['selected'],options['previous']
        if original.get('history_catalog') is not None:
            keys=('history_catalog','history_max_segments')
            if any(target.get(key)!=original[key] for key in keys):
                raise ValueError('observation handoff must preserve the same history catalog')
        elif target.get('history_catalog') is not None:
            selected_history=_history_settings(family_api.verify(family,guard=guard))
            if selected_history is None or original.get('history_store')!=selected_history['legacy_ledger']:
                raise ValueError('observation catalog must adopt the same original flat history ledger')
    _observation_units_inactive(root);enablement=_observation_enablement(root)
    if previous is None and any(value is not None for value in enablement.values()):
        raise ValueError('unowned observation enablement requires reconciliation')
    changes={}
    for role,name in family_api.OBSERVATION_FILES.items():
        target=root/name;old=None;new=None
        if previous is not None:
            old,raw=_reference(target,private=True)
            if raw!=deploy._bytes(schedules['previous']/name,private=True):
                raise ValueError('exact previous observation unit bytes required')
        elif target.exists() or target.is_symlink():raise ValueError('new observation target already exists')
        if current is not None:new=_reference(schedules['selected']/name,private=True)[0]
        changes[role]=dict(target=str(target),previous=old,desired=new)
    guard();_observation_units_inactive(root)
    if _observation_enablement(root)!=enablement:raise ValueError('observation enablement changed')
    for role,path in schedules.items():
        if _reference(path/'observation-schedule.json',private=True)[0]!=references[role]:
            raise ValueError('observation schedule changed during handoff')
        family_api.verify_observation_schedule(path,guard=guard)
    return dict(references=references,changes=changes,enablement=enablement)


def prepare(family,*,previous_forecast_stage,previous_score_stage,output,guard,previous_family=None,previous_deployment_sha256=None,history_proof=None,intake_transition=None,observation_schedule=None,previous_observation_schedule=None,capacity_catalog_sha256=None):
    # Preparation and private readback share one transaction-local history
    # verification; a cold pass still closes custody before returning. The
    # installer starts its own scope and performs its original commit checks.
    from household_dispatch_validation import installation_dispatch_validation
    with installation_dispatch_validation(guard) as final_check:
        output=deploy._path(output)
        record=_assemble(family,previous_forecast_stage,previous_score_stage,guard=guard,previous_family=previous_family,previous_deployment_sha256=previous_deployment_sha256,history_proof=history_proof,intake_transition=intake_transition,observation_schedule=observation_schedule,previous_observation_schedule=previous_observation_schedule,capacity_catalog_sha256=capacity_catalog_sha256)
        if output.exists() or output.is_symlink():raise ValueError('distinct private handoff output required')
        deploy._directory(output.parent);output.mkdir(mode=0o700)
        deploy._write(output/'handoff.json',deploy._encode(record))
        if verify(output,guard=guard)!=record:raise ValueError('private handoff readback differs')
        final_check()
        return dict(status='native_handoff_staged',handoff_sha256=record['handoff_sha256'],live_units_changed=False,automatic_actuation=False)


def verify(output,*,guard,_history_checks=None):
    output=deploy._directory(output)
    if {p.name for p in output.iterdir()}!={'handoff.json'}:raise ValueError('closed private handoff directory required')
    raw=deploy._bytes(output/'handoff.json',private=True)
    from household.codec import loads
    record=loads(raw)
    upgrade=(record.get('schema') in ('earthship-native-thermal-handoff/v3','earthship-native-thermal-handoff/v4') or
        record.get('schema')=='earthship-native-thermal-handoff/v5' and 'previous_family' in record)
    kwargs={}
    if upgrade:
        ref=record['previous_family'];path=deploy._path(ref['path'])
        if path.name!='family.json' or _reference(path,private=True)[0]!=ref:raise ValueError('previous family reference differs')
        kwargs=dict(previous_family=path.parent,previous_deployment_sha256=record['previous_deployment_sha256']['forecast'])
    if record.get('schema')=='earthship-native-thermal-handoff/v4' or record.get('schema')=='earthship-native-thermal-handoff/v5' and 'intake_transition' in record:
        if record.get('intake_transition') not in ('enable','disable'):raise ValueError('closed explicit intake transition required')
        kwargs['intake_transition']=record['intake_transition']
    if record.get('schema')=='earthship-native-thermal-handoff/v5':
        refs=record.get('observation_schedules')
        if not isinstance(refs,dict) or set(refs)!={'selected','previous'} or all(v is None for v in refs.values()):
            raise ValueError('closed observation schedule transition required')
        for role,key in (('selected','observation_schedule'),('previous','previous_observation_schedule')):
            ref=refs[role]
            if ref is None:continue
            path=deploy._path(ref['path'])
            if path.name!='observation-schedule.json' or _reference(path,private=True)[0]!=ref:
                raise ValueError('original observation schedule reference differs')
            kwargs[key]=path.parent
    if 'history_capacity' in record:
        kwargs['capacity_catalog_sha256']=record['history_capacity']['catalog_sha256']
    if 'history_proof' in record:
        ref=record['history_proof']
        if _reference(ref['path'],private=True,maximum=MAX_HISTORY_PROOF_BYTES)[0]!=ref:raise ValueError('history proof changed')
        kwargs['history_proof']=ref['path']
    if _history_checks is not None:kwargs['_history_checks']=_history_checks
    expected=_assemble(record['family'],record['previous_forecast_stage'],record['previous_score_stage'],guard=guard,**kwargs)
    if deploy._encode(record)!=deploy._encode(expected) or deploy._bytes(output/'handoff.json',private=True)!=raw:
        raise ValueError('native handoff differs from original bindings')
    return record


def verify_installation(output,*,guard):
    """Return the full handoff verification and its continuous history custody.

    The installer must keep its existing epoch guard. History is fully scanned
    by the verifier once; metadata custody starts there, before other family
    reads. No result survives this installation or replaces final cold checks.
    """
    checks=[];record=verify(output,guard=guard,_history_checks=checks)
    if len(checks)>1:raise ValueError('one verified history proof required')
    reference=None if 'history_proof' not in record else dict(record['history_proof'])
    if reference is not None and not checks:
        # A supplied proof is still validated when no dispatch row is omitted.
        from datetime import datetime,timezone
        from household_dispatch_validation import historical_inventory
        proof_bytes=deploy._bytes(reference['path'],private=True,maximum=MAX_HISTORY_PROOF_BYTES)
        _,check=historical_inventory(json.loads(proof_bytes),proof_bytes=proof_bytes,
            now=datetime.now(timezone.utc),guard=guard,custody=True)
        checks.append(check)
    def history_check():
        if reference is not None and _reference(reference['path'],private=True,maximum=MAX_HISTORY_PROOF_BYTES)[0]!=reference:
            raise ValueError('history proof changed during installation')
        for check in checks:check()
    guard();history_check()
    return record,history_check
