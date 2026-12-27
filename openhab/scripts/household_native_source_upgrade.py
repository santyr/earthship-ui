"""Guarded source upgrade and separate one-time hallway profile transition."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import os
import time


# Completed managed handoffs spent up to 36.2 seconds between the source
# activation receipt and timer readback. Leave 45 seconds for that work
# before the unchanged common capture window starts.
_MANAGED_RESTORE_RESERVE_SECONDS = 45


def source_install_deadline(issue, *, common_capture):
    if common_capture is None:
        return issue - timedelta(seconds=35)
    from household_native_common_capture import WARM_LEAD_SECONDS
    return issue - timedelta(seconds=WARM_LEAD_SECONDS + _MANAGED_RESTORE_RESERVE_SECONDS)


def _verify_model_identity(previous, selected, old_config_raw, new_config_raw):
    """No new model, runtime, fit evidence, configuration or freshness clocks."""
    keys=('artifact_sha256','runtime_sha256','protected_runtime_sources',
          'native_runtime_sources','native_originals')
    if any(previous[k]!=selected[k] for k in keys):
        raise ValueError('source upgrade must preserve exact fitted model and runtime')
    if previous['model_verification']['receipt']!=selected['model_verification']['receipt']:
        raise ValueError('source upgrade must preserve original model verification receipt')
    if old_config_raw!=new_config_raw:
        raise ValueError('source upgrade must preserve exact forecast configuration bytes')


def verify_same_model(previous, selected, old_config_raw, new_config_raw):
    _verify_model_identity(previous,selected,old_config_raw,new_config_raw)
    if previous['source_manifest']==selected['source_manifest']:
        raise ValueError('source upgrade requires an explicit changed source package')


def supported_capacity_step(old, new):
    """One segment at a time within the qualified membership inventory."""
    from household.state_history_catalog import MEMBERSHIP_SEGMENT_BUDGET
    return (type(old) is int and type(new) is int and abs(old - new) == 1
            and 3 <= min(old, new) <= MEMBERSHIP_SEGMENT_BUDGET)


def verify_capacity_reselection(previous, selected, old_config_raw, new_config_raw, *,
                                previous_capture, selected_capture, catalog_sha256, guard):
    """Only change the shared segment allowance, with both readers still compatible."""
    from household.codec import canonical
    from household_native_common_capture import read_config
    from household.state_history_catalog import open_history_catalog

    guard()
    _verify_model_identity(previous, selected, old_config_raw, new_config_raw)
    if (previous['code_revision'] != selected['code_revision']
            or previous['source_manifest'] != selected['source_manifest']
            or 'openhab/scripts/household_history_transition.py' not in selected['source_manifest']):
        raise ValueError('capacity transition requires identical qualified source')
    before, after = [read_config(ref['path'], ref['sha256'])[0]
                     for ref in (previous_capture, selected_capture)]
    old, new = (capture['history_catalog']['max_segments'] for capture in (before, after))
    expected = dict(before, history_catalog=dict(before['history_catalog'], max_segments=new))
    if not supported_capacity_step(old, new) or canonical(expected) != canonical(after):
        raise ValueError('only one supported paired history segment may change')
    lower = before if old < new else after
    spec = lower['history_catalog']
    with open_history_catalog(spec['path'], max_segments=spec["max_segments"], guard=guard) as (pin, layout):
        if (pin != catalog_sha256 or len(layout['retained']) + 1 != spec['max_segments']
                or layout['retained'][0]['directory'] != spec['legacy_ledger']):
            raise ValueError('exact full predecessor catalog required')
        guard()
    return dict(previous=old, selected=new, catalog_sha256=pin)


def verify_membership_reselection(previous, selected, old_config_raw, new_config_raw, *,
                                  previous_capture, selected_capture, guard):
    """Allow an exact source to change only its qualified history archive selection."""
    from household.state_history_membership_pack import HistoryMembershipPack

    _verify_model_identity(previous,selected,old_config_raw,new_config_raw)
    if (previous['code_revision']!=selected['code_revision']
            or previous['source_manifest']!=selected['source_manifest']):
        raise ValueError('membership-only reselection requires the exact same source')
    if previous_capture is None or selected_capture is None or not callable(guard):
        raise ValueError('membership-only reselection requires both pinned captures')
    before, after = map(_capture_settings, (previous_capture, selected_capture))
    key = 'history_membership_archive'
    if (key not in before or before.keys()!=after.keys()
            or {name for name in before if before[name]!=after[name]}!={key}):
        raise ValueError('membership-only reselection must change only the archive binding')
    catalog = before['history_catalog']['path']
    old, new = [HistoryMembershipPack(settings[key]['directory'], catalog=catalog,
                                      manifest_sha256=settings[key]['sha256'])
                for settings in (before, after)]
    new.require_handoff_from(old, guard=guard)


def verify_observation_selection(previous,selected,old_config_raw,new_config_raw,*,observation_schedules,
                                 membership_captures=None,guard=None):
    """An explicit presence or archive selection change may reuse qualified sources."""
    import re
    _verify_model_identity(previous,selected,old_config_raw,new_config_raw)
    refs=observation_schedules
    if (not isinstance(refs,dict) or set(refs)!={'previous','selected'} or
            refs['previous'] is None and refs['selected'] is None):
        raise ValueError('paired source observation scope required')
    for reference in refs.values():
        if reference is not None and (not isinstance(reference,dict) or set(reference)!={'path','sha256'} or
                not isinstance(reference['path'],str) or not Path(reference['path']).is_absolute() or
                Path(reference['path']).name!='observation-schedule.json' or
                not isinstance(reference['sha256'],str) or re.fullmatch('[0-9a-f]{64}',reference['sha256']) is None):
            raise ValueError('pinned source observation reference required')
    if (refs['previous'] is None)!=(refs['selected'] is None):return
    if membership_captures is not None and previous['source_manifest']==selected['source_manifest']:
        before,after=membership_captures
        verify_membership_reselection(previous,selected,old_config_raw,new_config_raw,
                                      previous_capture=before,selected_capture=after,guard=guard)
        return
    # Preserving a schedule alone cannot disguise an otherwise empty upgrade.
    verify_same_model(previous,selected,old_config_raw,new_config_raw)


def verify_common_writer_revision(*,common_capture,code_revision,writer_state,stage=None,equivalent_writer_sources=None):
    """Bind the common writer to the capture revision, weather source and archive."""
    import re
    import shlex
    if common_capture is None:return
    command=writer_state.get('ExecStart') if isinstance(writer_state,dict) else None
    if not isinstance(code_revision,str) or re.fullmatch('[0-9a-f]{40}',code_revision) is None:
        raise ValueError('exact common capture source revision required')
    if not isinstance(command,str):raise ValueError('effective common writer command required')
    for flag in ('--shared-common-prepare','--shared-independent-capture'):
        if re.search(r'(?<!\S)'+flag+r'(?=\s|;|$)',command) is None:
            raise ValueError('paired common capture writer required before source selection')
    revisions=re.findall(r'(?<!\S)--shared-state-revision\s+([^\s;]+)',command)
    switches=re.findall(r'(?<!\S)--shared-state-revision(?=\s|=|;|$)',command)
    if revisions!=[code_revision] or len(switches)!=1:
        raise ValueError('paired common writer revision required before source selection')
    settings=_capture_settings(common_capture)
    _,marker,argv=command.partition('argv[]=')
    if not marker:raise ValueError('effective common writer argv required')
    tokens=shlex.split(argv.split(' ;',1)[0])
    option='--shared-weather-config'
    values=[]
    for index,token in enumerate(tokens):
        if token==option:values.append(tokens[index+1] if index+1<len(tokens) else None)
        elif token.startswith(option+'='):values.append(token[len(option)+1:])
    if values!=[settings['weather_config']]:
        raise ValueError('paired common writer weather configuration required before selection')
    _verify_archive_arguments(command,settings,'common writer')
    _verify_calibrated_receipt_arguments(command,settings,'common writer',
                                         required_switches=('--publish','--shared-extended-pv','--shared-multiday-candidates'))
    history=settings.get('history_catalog')
    expected={'--shared-history-catalog':[],'--shared-history-max-segments':[]}
    if history is not None:
        # The native writer and selected capture share one store. A mismatched
        # ceiling can strand either writer even when the other has space.
        maximum=settings.get('maximum_store_bytes')
        if type(maximum) is not int or maximum<=0:
            raise ValueError('paired common writer byte budget required')
        _verify_command_arguments(command,{'--shared-state-max-bytes':[str(maximum)]},
                                  'paired common writer byte budget required')
        expected={'--shared-state-store':[settings['shared_state_store']],
                  '--profile':[settings['profile_path']],
                  '--profile-sha256':[settings['profile_sha256']],
                  '--shared-history-store':[],'--shared-history-catalog':[history['path']],
                  '--shared-history-max-segments':[str(history['max_segments'])]}
        if stage is not None:
            workers=re.findall(r'(?<!\S)([^\s;]+/component_household_worker\.py)(?=\s|;|$)',command)
            if workers!=[str(Path(stage)/'sources/openhab/scripts/component_household_worker.py')]:
                if equivalent_writer_sources is None or len(workers)!=1:
                    raise ValueError('paired staged common history writer required')
                from household_cycle_deploy import verify_staged_writer_source
                worker=Path(workers[0])
                if (not worker.is_absolute()
                        or worker.parts[-4:]!=('sources','openhab','scripts','component_household_worker.py')):
                    raise ValueError('paired staged common history writer required')
                verify_staged_writer_source(worker.parents[3],code_revision=code_revision,
                                            source_manifest=equivalent_writer_sources)
    from household_native_common_capture import history_membership_arguments
    expected.update(history_membership_arguments(settings))
    _verify_command_arguments(command,expected,'paired common writer history selection required')


def _capture_settings(common_capture):
    if common_capture is None:return None
    if isinstance(common_capture,dict) and {'path','sha256'}<=common_capture.keys():
        from household_native_common_capture import read_config
        return read_config(common_capture['path'],common_capture['sha256'])[0]
    if (isinstance(common_capture,dict) and {'weather_config','shared_state_store'}<=common_capture.keys() and
            any(key in common_capture for key in ('packed_archive','history_catalog','calibrated_receipt_selection'))):
        # The profile transition passes already validated settings.
        return common_capture
    raise ValueError('pinned common capture configuration required')


def _verify_archive_arguments(command,settings,owner,*,store_flag='--shared-state-store'):
    packed=settings.get('packed_archive')
    options={'--shared-archive-journal':[],'--shared-archive-intent-sha256':[]}
    if packed is not None:
        options={store_flag:[settings['shared_state_store']],
                 '--shared-archive-journal':[packed['journal']],
                 '--shared-archive-intent-sha256':[packed['intent_sha256']]}
    _verify_command_arguments(command,options,f'paired {owner} archive selection required before source selection')


def _verify_command_arguments(command,options,message):
    import re
    if not isinstance(command,str):
        raise ValueError(message)
    for flag,expected in options.items():
        values=re.findall(r'(?<!\S)'+flag+r'\s+([^\s;]+)',command)
        selected=re.findall(r'(?<!\S)'+flag+r'(?=\s|=|;|$)',command)
        if values!=expected or len(selected)!=len(expected):
            raise ValueError(message)


def _verify_calibrated_receipt_arguments(command,settings,owner,*,required_switches):
    import re
    selection=settings.get('calibrated_receipt_selection')
    options={'--multiday-receipt-selection':[],'--multiday-receipt-selection-sha256':[]}
    message=f'paired {owner} calibrated receipt selection required before source selection'
    if selection is not None:
        options={'--multiday-receipt-selection':[selection['path']],
                 '--multiday-receipt-selection-sha256':[selection['sha256']],
                 '--shared-state-store':[settings['shared_state_store']]}
        if not isinstance(command,str):
            raise ValueError(message)
        for flag in required_switches:
            suffixes=re.findall(r'(?<!\S)'+flag+r'(?=\s|=|;|$)(=?)',command)
            if suffixes!=['']:
                raise ValueError(message)
        default_state=Path.home()/'.local/state/household-intel/calibrated-energy'
        explicit_state=re.search(r'(?<!\S)--state(?=\s|=|;|$)',command) is not None
        if explicit_state:
            options['--state']=[settings['state']]
        elif Path(settings['state'])!=default_state:
            raise ValueError(message)
    _verify_command_arguments(command,options,message)


def verify_independent_score_archives(*,common_capture,read_unit):
    """Require the independent score commands to select the same packed generation."""
    settings=_capture_settings(common_capture)
    if settings is None:
        return
    for name,store_flag in (
            ('household-calibrated-score.service','--shared-state-store'),
            ('daily-pv-score.service','--shared-state-store'),
            ('weathernext-evaluate.service','--shared-weather-store'),
    ):
        check_receipts=(name=='household-calibrated-score.service' and
                        'calibrated_receipt_selection' in settings)
        if 'packed_archive' in settings or check_receipts:
            command=read_unit(Path(name)).get('ExecStart')
            if 'packed_archive' in settings:
                _verify_archive_arguments(command,settings,name,store_flag=store_flag)
            if check_receipts:
                _verify_calibrated_receipt_arguments(command,settings,name,required_switches=('--multiday-candidates',))


def verify_intake_selection(previous,selected,old_config_raw,new_config_raw,*,old_cycle,new_cycle,transition):
    from household_native_handoff import verify_intake_transition
    verify_intake_transition(new_cycle,old_cycle,transition=transition)
    _verify_model_identity(previous,selected,old_config_raw,new_config_raw)


def verify_source_calendar(cycle,prepared,*,stage,deployment_sha256,guard):
    """New intake cycles require their actual calendar before selecting units."""
    if cycle.get('schema') not in ('earthship-household-cycle-config/v2','earthship-household-cycle-config/v3'):return
    calendar=prepared.get('calendar_geometry')
    if (not isinstance(calendar,dict) or calendar.get('status')!='ready'
            or not isinstance(calendar.get('days'),list) or len(calendar['days'])!=10
            or any(not isinstance(row,dict) or row.get('status')!='ready' for row in calendar['days'])):
        raise ValueError('complete source-cycle calendar required before selection')
    from site_daylight import read_selected_day
    guard()
    view=read_selected_day(Path(stage)/'sources/openhab/household-solar-horizon.json',datetime.now(timezone.utc),
        selection_reader=lambda:(str(stage),deployment_sha256))
    if view.get('automatic_actuation') is not False:raise ValueError('observational calendar projection required')
    guard()


def refresh_source_history(run,*,assessed_at,guard):
    """Derive current index custody without changing the staged proof.

    The caller's reservation has drained/paused scoring. The ordinary history
    refresher still preserves immutable originals and refuses new dependencies
    on retired stages; handoff independently revalidates the derived proof.
    """
    from uuid import uuid4
    from thermal_model.runtime_bundle import _owned_bytes
    from household.codec import loads
    from household_native_history import refresh
    from household_native_training import save
    guard();original=Path(run)/'score-history-window.json'
    if not original.exists() and not original.is_symlink():return None
    raw=_owned_bytes(original,32000000)
    proof=refresh(loads(raw),now=assessed_at,guard=guard)
    guard()
    if _owned_bytes(original,32000000)!=raw:raise ValueError('staged source history proof changed')
    derived=Path(run)/('source-score-history-'+uuid4().hex+'.json')
    save(derived,proof);guard()
    return derived


def source_observation_options(context,reservation,*,previous,selection,guard):
    """Bind explicit source-transition scope; full validators remain mandatory.

    These are small original-byte checks. The existing admitted verifier and v5
    handoff still reconstruct/verify complete families, units and installed state.
    """
    guard();managed=reservation.data.get('manage_observations',False)
    if type(managed) is not bool or managed!=('observation_schedules' in context):
        raise ValueError('source observation reservation scope differs')
    if not managed:return {},{}
    from hashlib import sha256
    from household_cycle_deploy import _bytes
    from household_native_lifecycle import _observation_manifest
    refs=context['observation_schedules']
    if (not isinstance(refs,dict) or set(refs)!={'previous','selected'} or
            refs['previous'] is None and refs['selected'] is None):
        raise ValueError('explicit paired source observation transition required')
    if reservation.data.get('previous_observation_schedule')!=refs['previous']:
        raise ValueError('source observation reservation original differs')
    if reservation.data.get('phase')=='handoff' and reservation.data.get('observation_schedule')!=refs['selected']:
        raise ValueError('source observation reservation target differs')
    paths={}
    for role,owner in (('previous',previous),('selected',selection)):
        reference=refs[role]
        if reference is None:paths[role]=None;continue
        guard();family=Path(owner['stage']).parent/'family'
        manifest=_observation_manifest(reference,family)
        raw=_bytes(family/'family.json',private=True)
        native=json.loads(raw)
        if (sha256(raw).hexdigest()!=manifest['family_sha256'] or
                any(native.get(key)!=owner[key] for key in ('stage','deployment_sha256'))):
            raise ValueError('source observation native family differs')
        paths[role]=Path(reference['path']).parent
    guard()
    return dict(observation_schedule=paths['selected']),dict(observation_schedule=paths['selected'],
        previous_observation_schedule=paths['previous'])


def _protected_handoff_lead(protected_issue, admitted_at, *, now):
    if admitted_at is None:
        return 195
    from thermal_model.native_operational_io import _next_issue

    if (protected_issue is None or admitted_at > now or _next_issue(admitted_at) != protected_issue
            or protected_issue - admitted_at < timedelta(seconds=195)):
        raise ValueError('original managed serving admission required')
    return 150


HALLWAY_FROM='4ed6ebed3ef721b0eb7a1af0018258635bfa1927edc4cb3d937b8e0b38184368'
HALLWAY_TO='7a5b7ea4ebb7ada90ce00a59f5c598677a2ee3e121e5f33b235fb29de68fd8e8'
HALLWAY_PREVIOUS='47202737240c6ad141b3b6f6640899ca7bd00dec3e573c5c1688fc8e67f8ee6c'
HALLWAY_RECEIPT='4543567df1dd3f49572c7f6ea0339fe06af9349dc8b8013b9f720f3336414f2f'
HALLWAY_END='2026-12-13T13:00:00+00:00'


def verify_hallway_transition(previous, selected, old_config_raw, new_config_raw):
    """Only the reviewed pair on identical final observations and policy."""
    from thermal_model.runtime_bundle import _owned_bytes
    before, after = map(json.loads,(old_config_raw,new_config_raw))
    changed = {'candidate_path','artifact_sha256','runtime_sha256','model_receipt_path',
               'model_receipt_sha256','geometry_directory'}
    if (before.keys()!=after.keys() or {k for k in before if before[k]!=after[k]}!=changed
        or after['model_receipt_sha256']!=HALLWAY_RECEIPT
        or Path(after['geometry_directory'])!=Path(selected['stage']).parent/'geometry-live'
        or any(previous['native_originals'][k]!=selected['native_originals'][k]
               for k in ('geometry','snapshot'))):
        raise ValueError('hallway transition policy or source changed')
    fits=[]
    for deployment,settings,pin,rule in (
            (previous,before,HALLWAY_FROM,'earthship-native-irradiance-shade-dynamics/v4'),
            (selected,after,HALLWAY_TO,'observed-hallway-hourly-response/v1')):
        model=json.loads(_owned_bytes(Path(settings['candidate_path']),131072))
        fit=model['fit']
        if (not deployment['artifact_sha256']==settings['artifact_sha256']==model['artifact_sha256']==pin
            or not deployment['runtime_sha256']==settings['runtime_sha256']==model['runtime_sha256']
            or deployment['model_verification']['receipt']!=dict(path=settings['model_receipt_path'],
                                                                  sha256=settings['model_receipt_sha256'])
            or fit['training_end']!=HALLWAY_END or fit['model_rule']!=rule
            or fit['automatic_actuation'] is not False or deployment['automatic_actuation'] is not False):
            raise ValueError('unreviewed hallway transition')
        fits.append(fit)
    if any(fits[0][k]!=fits[1][k] for k in ('source_snapshot_sha256','geometry_series_sha256','sensor_epochs')):
        raise ValueError('hallway transition evidence changed')


def activate_source(run, *, protected_issue=None, admitted_at=None):
    return _activate_pair(run, protected_issue=protected_issue, admitted_at=admitted_at, hallway=False)


def _activate_pair(run, *, protected_issue, admitted_at, hallway):
    from household_native_training import read,save,RamGuard,effective_selection,wait_for_handoff_window,selected_family_interpreter
    from household_native_lifecycle import attach
    from household_cycle_deploy import verify_stage,_qualify,_inactive_capped,_service_state
    from thermal_model.capture_guard import SharedScoreLock
    from thermal_model.runtime_bundle import _owned_bytes
    import household_native_handoff as handoff
    import household_native_install as install
    from household_dispatch_validation import installation_dispatch_validation
    run=Path(run);context=read(run/'activation-input.json')
    if (not isinstance(context,dict) or not {'selection','previous'}<=set(context) or
            set(context)-{'selection','previous','intake_transition','observation_schedules','capacity_catalog_sha256'}):
        raise ValueError('closed source activation context required')
    capacity=context.get('capacity_catalog_sha256')
    if 'capacity_catalog_sha256' in context:
        if (hallway or capacity is None or 'intake_transition' in context
                or set(context.get('observation_schedules', {})) != {'previous','selected'}
                or not all(context['observation_schedules'].values())):
            raise ValueError('exclusive paired capacity activation required')
    transition=context.get('intake_transition')
    if 'intake_transition' in context and transition not in ('enable','disable'):
        raise ValueError('explicit intake transition required')
    context_raw=_owned_bytes(run/'activation-input.json',131072)
    if json.loads(context_raw)!=context:raise ValueError('source activation context changed')
    selection,previous=context['selection'],context['previous'];stage=Path(selection['stage'])
    if Path(__file__).resolve()!=stage/'sources/openhab/scripts/household_native_source_upgrade.py':
        raise ValueError('exact staged source upgrade execution required')
    resource_guard=RamGuard(seconds=540)
    reservation=attach(Path(os.environ['EARTHSHIP_NATIVE_RESERVATION']),guard=resource_guard)
    if reservation.data['run']!=str(run) or reservation.data['previous']!=previous:
        raise ValueError('source upgrade reservation differs')
    guard=reservation.check
    def observation_options():
        guard()
        if _owned_bytes(run/'activation-input.json',131072)!=context_raw:
            raise ValueError('source activation context changed')
        return source_observation_options(context,reservation,previous=previous,selection=selection,guard=guard)
    observation_options()
    current=verify_stage(Path(previous['stage']),expected_deployment_sha256=previous['deployment_sha256'])
    target=verify_stage(stage,expected_deployment_sha256=selection['deployment_sha256'])
    old_cycle=read(Path(previous['stage'])/'cycle.json');cycle=read(stage/'cycle.json')
    old_raw=_owned_bytes(Path(old_cycle['forecast_config']),8192)
    new_raw=_owned_bytes(Path(cycle['forecast_config']),8192)
    from household_native_family import selected_common_capture
    common_capture=selected_common_capture(stage,deployment_sha256=selection['deployment_sha256'],guard=guard)
    def verify_writer():
        if common_capture is not None:
            verify_common_writer_revision(common_capture=common_capture,code_revision=target['code_revision'],
                writer_state=_service_state(Path('household-calibrated-energy.service')),stage=stage)
            verify_independent_score_archives(common_capture=common_capture,read_unit=_service_state)
    def verify_selection(current,target,old_raw,new_raw):
        if hallway:
            if (set(context)!={'selection','previous','observation_schedules'}
                or previous['deployment_sha256']!=HALLWAY_PREVIOUS
                or selection['trained_through']!=HALLWAY_END or selection['artifact_sha256']!=HALLWAY_TO
                or protected_issue is None or admitted_at is None
                or set(context['observation_schedules'])!={'previous','selected'}
                or not all(context['observation_schedules'].values())):
                raise ValueError('exact scheduled hallway transition required')
            observation_options()
            return verify_hallway_transition(current,target,old_raw,new_raw)
        if transition is not None:
            return verify_intake_selection(current,target,old_raw,new_raw,old_cycle=old_cycle,new_cycle=cycle,transition=transition)
        if 'observation_schedules' in context:
            if capacity is not None:
                prior=selected_common_capture(Path(previous['stage']),
                    deployment_sha256=previous['deployment_sha256'],guard=guard)
                return verify_capacity_reselection(current,target,old_raw,new_raw,
                    previous_capture=prior,selected_capture=common_capture,catalog_sha256=capacity,guard=guard)
            captures=None
            if current['source_manifest']==target['source_manifest']:
                prior_capture=selected_common_capture(Path(previous['stage']),
                    deployment_sha256=previous['deployment_sha256'],guard=guard)
                captures=(prior_capture,common_capture)
            return verify_observation_selection(current,target,old_raw,new_raw,
                observation_schedules=context['observation_schedules'],membership_captures=captures,guard=guard)
        return verify_same_model(current,target,old_raw,new_raw)
    verify_selection(current,target,old_raw,new_raw)
    verify_writer()
    units=('thermal-provisional-forecast.service','thermal-provisional-score.service','thermal-native-geometry-prepare.service')
    import subprocess
    deadline=time.monotonic()+240
    minimum_lead=_protected_handoff_lead(protected_issue,admitted_at,now=datetime.now(timezone.utc))
    opportunity=wait_for_handoff_window(guard=guard,minimum_lead=minimum_lead,protected_issue=protected_issue,read_pids=lambda:[
        subprocess.check_output(['systemctl','--user','show',unit,'-p','MainPID','--value'],text=True,timeout=10).strip() for unit in units])
    if admitted_at is not None:
        # The outer 195-second check precedes the reservation. Charge all
        # elapsed startup and qualification time against the same 150-second
        # geometry boundary, including the runtime qualification subprocess.
        remaining=(opportunity-datetime.now(timezone.utc)).total_seconds()-150
        deadline=min(deadline,time.monotonic()+remaining)
    _qualify(stage, deployment_sha256=selection['deployment_sha256'],
             interpreter=selected_family_interpreter(selection, guard=guard), source_handoff=True,
             **({'qualification_deadline':deadline} if admitted_at is not None else {}))
    if time.monotonic()>=deadline or opportunity-datetime.now(timezone.utc)<timedelta(seconds=150):
        raise TimeoutError('qualified source handoff opportunity elapsed')
    from household_native_geometry_prepare import run as prepare_geometry
    from native_thermal_live import geometry_path,read_geometry,GEOMETRY_MAX
    from thermal_model.native_operational_io import _next_issue
    settings=json.loads(new_raw)
    prepared=prepare_geometry(run/'final-config.json',run/'geometry-libraries.json',stage=stage,
        deployment_sha256=selection['deployment_sha256'],previous=previous)
    issue=_next_issue(datetime.now(timezone.utc));geometry=geometry_path(settings,issue)
    if protected_issue is not None and issue != protected_issue:
        raise TimeoutError('protected serving window elapsed')
    if prepared.get('status')!='prepared' or prepared.get('path')!=str(geometry):
        raise ValueError('next issue model-bound geometry required')
    geometry_raw=_owned_bytes(geometry,GEOMETRY_MAX)
    install_deadline=source_install_deadline(issue,common_capture=common_capture)
    with SharedScoreLock(settings['shared_lock']) as lock:
        def check():
            lock.verify();guard()
            if _owned_bytes(run/'activation-input.json',131072)!=context_raw:
                raise ValueError('source activation context changed')
            if datetime.now(timezone.utc)>=install_deadline:
                raise ValueError('source geometry handoff window elapsed')
            if _owned_bytes(geometry,GEOMETRY_MAX)!=geometry_raw:
                raise ValueError('source handoff geometry changed')
        verify_source_calendar(cycle,prepared,stage=stage,deployment_sha256=selection['deployment_sha256'],guard=check)
        read_geometry(settings,issue=issue,guard=check)
        observation_quiesce,observation_handoff=observation_options()
        reservation.quiesce(run/'family',**observation_quiesce)
        observation_options()
        root=Path(target['service_file']).parent
        install._services_inactive(root)
        _inactive_capped(_service_state(root/'thermal-native-geometry-prepare.service'))
        if effective_selection()!=previous:
            raise ValueError('native selection changed during source upgrade')
        # Recheck immutable model/config pins after quiescence, before any file replacement.
        verify_selection(verify_stage(Path(previous['stage']),expected_deployment_sha256=previous['deployment_sha256']),
            verify_stage(stage,expected_deployment_sha256=selection['deployment_sha256']),
            _owned_bytes(Path(old_cycle['forecast_config']),8192),_owned_bytes(Path(cycle['forecast_config']),8192))
        history_proof=refresh_source_history(run,assessed_at=datetime.now(timezone.utc),guard=check)
        with installation_dispatch_validation(check):
            handoff.prepare(run/'family',previous_forecast_stage=Path(previous['stage']),
                previous_score_stage=Path(previous['stage']),previous_family=Path(previous['stage']).parent/'family',
                previous_deployment_sha256=previous['deployment_sha256'],output=run/'handoff',guard=check,
                history_proof=history_proof,
                **observation_handoff,
                **({} if capacity is None else dict(capacity_catalog_sha256=capacity)),
                **({} if transition is None else dict(intake_transition=transition)))
            verify_writer()
            observation_options()
            result=install._activate_handoff(run/'handoff',guard=check,_reservation=reservation)
    if hallway:save(run/'activation-result.json',result)
    save(run/'source-activation-result.json',result)
    return result


def main():
    import argparse
    from household.state_fields import clock
    from household_native_lifecycle import activation_lock,cancellation_boundary
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--activate',required=True,type=Path)
    parser.add_argument('--observed-hallway-pair',action='store_true')
    parser.add_argument('--protected-issue',type=clock)
    parser.add_argument('--admitted-at',type=clock)
    args=parser.parse_args()
    try:
        with activation_lock(args.activate),cancellation_boundary():
            if args.observed_hallway_pair:
                result=_activate_pair(args.activate,protected_issue=args.protected_issue,admitted_at=args.admitted_at,hallway=True)
            else:
                result=activate_source(args.activate,protected_issue=args.protected_issue,admitted_at=args.admitted_at)
    except Exception as error:
        # Preserve private diagnostic evidence without printing endpoint/config data.
        try:
            import traceback,re
            from household_native_training import read,save
            trusted=read(Path('/home/sat/.local/state/earthship-weather/audit-rollout-8f3747-20261020-native/native-config.json'))
            nonce=Path(os.environ['EARTHSHIP_NATIVE_RESERVATION']).name
            if args.activate.resolve()==args.activate and args.activate.parent==Path(trusted['state_directory']) and re.fullmatch('[0-9a-f]{32}',nonce):
                save(args.activate/('source-upgrade-failure-'+nonce+'.json'),dict(error=type(error).__name__,traceback=traceback.format_exc(),automatic_actuation=False))
        except (OSError,ValueError,KeyError):pass
        print(json.dumps(dict(status='native_source_upgrade_refused',error=type(error).__name__,automatic_actuation=False)))
        return 1
    print(json.dumps(result));return 0


if __name__=='__main__':raise SystemExit(main())
