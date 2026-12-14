"""Carry installed observation definitions through the existing native owner.

Capture and reconstruction are read-only with respect to installed units. Only
the existing reservation, v5 handoff and installer may change their lifecycle.
"""
from pathlib import Path
import shlex

import household_cycle_deploy as deploy
import household_native_family as family
from household.codec import loads

TRANSITION='observation-transition.json'
SCHEMA='earthship-native-training-observation-transition/v1'


def _selection(value):return {k:value[k] for k in ('stage','deployment_sha256')}


def _absent_definition(state):
    return (state.get('LoadState')=='not-found' and state.get('ActiveState')=='inactive'
        and not state.get('FragmentPath','') and not state.get('DropInPaths',''))


def _root(previous):
    record=family._stage_record(deploy._path(previous['stage']),previous['deployment_sha256'])
    return deploy._path(record['service_file']).parent


def _schedule(path,selection,*,guard):
    from household_native_lifecycle import _observation_reference
    path=deploy._directory(path);value=family.verify_observation_schedule(path,guard=guard)
    expected=Path(selection['stage']).parent/'family'
    if value['family_path']!=str(expected):raise ValueError('training observation family differs')
    native=family.verify(expected,guard=guard)
    if _selection(native)!=_selection(selection):raise ValueError('training observation deployment differs')
    return value,_observation_reference(path)


def capture_installed_schedule(previous,output,*,guard):
    """Freeze only complete, reconstructible definitions of the selected family."""
    from household_native_handoff import _observation_enablement
    from household_native_install import _effective_state,_verify_observation_definition
    from household_native_lifecycle import fingerprint
    from household_dispatch_validation import readback_dispatch_validation
    guard();root=_root(previous);output=deploy._path(output)
    paths=[root/name for name in family.OBSERVATION_FILES.values()]
    present=[p.exists() or p.is_symlink() for p in paths]
    links=_observation_enablement(root)
    states={}
    for path in paths:
        guard();states[path.name]=_effective_state(path.name)
    if not any(present):
        if any(v is not None for v in links.values()) or any(not _absent_definition(s) for s in states.values()):
            raise ValueError('unowned observation namespace requires reconciliation')
        # A transient or cached manager unit need not create a source file or
        # enable link. Recheck the manager too before taking the native-only path.
        for path in paths:
            guard()
            if not _absent_definition(_effective_state(path.name)):
                raise ValueError('observation namespace changed during capture')
        guard()
        if any(p.exists() or p.is_symlink() for p in paths) or _observation_enablement(root)!=links:
            raise ValueError('observation namespace changed during capture')
        return None
    if not all(present):raise ValueError('complete installed observation definitions required')
    for name,state in states.items():
        allowed={'active','inactive','activating','deactivating'} if name.endswith('.service') else {'active','inactive'}
        if state.get('ActiveState') not in allowed:raise ValueError('known original observation actor state required')
    originals={p.name:(fingerprint(p),deploy._bytes(p,private=True)) for p in paths}
    with readback_dispatch_validation(guard):
        selected_family=Path(previous['stage']).parent/'family'
        native=family.verify(selected_family,guard=guard)
        if _selection(native)!=_selection(previous):raise ValueError('original observation native selection differs')
        delivery=originals['household-observation-delivery.service'][1].decode()
        commands=[shlex.split(row[10:]) for row in delivery.splitlines() if row.startswith('ExecStart=')]
        if len(commands)!=1:raise ValueError('one original observation delivery command required')
        args=commands[0];options={}
        for flag,name in (('--shared-baseline-advice','baseline_advice'),('--shared-openhab-projection','openhab_projection')):
            if args.count(flag)>1:raise ValueError('unique original observation flags required')
            options[name]=flag in args
        for flag,name in (('--shared-history-store','history_store'),
                          ('--shared-history-catalog','history_catalog'),
                          ('--shared-history-max-segments','history_max_segments')):
            if args.count(flag)>1 or flag in args and args.index(flag)+1>=len(args):
                raise ValueError('unique original observation history options required')
            if flag in args:
                value=args[args.index(flag)+1]
                options[name]=int(value) if name=='history_max_segments' else value
        options.setdefault('history_store',None)
        timer=originals['household-observation-capture.timer'][1]
        if family.observation_calendar(timer)==family.OBSERVATION_SLOT:
            options['single_slot']=True
        expected=family._observation_schedule_files(native,**options)
        if expected!={name:raw for name,(_,raw) in originals.items()}:
            raise ValueError('installed observation definitions differ from selected family')
        for name,(_,raw) in originals.items():
            guard();_verify_observation_definition(states[name],name,root,raw)
        def unchanged():
            guard()
            if (_root(previous)!=root or family.verify(selected_family,guard=guard)!=native or
                    _observation_enablement(root)!=links or
                    any(fingerprint(root/name)!=saved or deploy._bytes(root/name,private=True)!=raw
                        for name,(saved,raw) in originals.items())):
                raise ValueError('installed observation originals changed during capture')
            for name,(_,raw) in originals.items():
                _verify_observation_definition(_effective_state(name),name,root,raw)
        # A family verifier calls guard repeatedly. Reread the installed
        # definitions at boundaries, not from inside each verification.
        unchanged()
        family.prepare_observation_schedule(selected_family,output,guard=guard,**options)
        unchanged();_schedule(output,previous,guard=guard);unchanged()
        return output


def prepare_successor(previous_schedule,successor_family,*,previous,selection,guard):
    """Reconstruct the same options against the newly prepared native family."""
    from household_native_training import save
    old,reference=_schedule(previous_schedule,previous,guard=guard)
    successor_family=deploy._directory(successor_family)
    if successor_family!=Path(selection['stage']).parent/'family':
        raise ValueError('canonical successor observation family required')
    output=successor_family.parent/'observation-schedule'
    family.prepare_observation_schedule(successor_family,output,guard=guard,**old['options'])
    new,selected=_schedule(output,selection,guard=guard)
    if new['options']!=old['options']:raise ValueError('original observation options must be preserved')
    body=dict(schema=SCHEMA,previous_selection=_selection(previous),selected_selection=_selection(selection),
        previous=reference,selected=selected,automatic_actuation=False)
    path=successor_family.parent/TRANSITION
    if path.exists() or path.is_symlink():raise ValueError('distinct training observation transition required')
    save(path,body);guard()
    if read_transition(successor_family.parent,previous=previous,selection=selection,guard=guard)!=body:
        raise ValueError('original training observation transition differs')
    return selected


def read_transition(run,*,previous,selection,guard):
    path=Path(run)/TRANSITION
    if not path.exists() and not path.is_symlink():return None
    guard();raw=deploy._bytes(path,private=True,maximum=65536);body=loads(raw)
    if (set(body)!={'schema','previous_selection','selected_selection','previous','selected','automatic_actuation'} or
            body['schema']!=SCHEMA or body['automatic_actuation'] is not False or
            body['previous_selection']!=_selection(previous) or body['selected_selection']!=_selection(selection)):
        raise ValueError('closed original training observation transition required')
    options=[]
    for role,owner in (('previous',previous),('selected',selection)):
        ref=body[role]
        if not isinstance(ref,dict) or set(ref)!={'path','sha256'}:
            raise ValueError('original training observation reference required')
        source=deploy._path(ref['path'])
        if source.name!='observation-schedule.json':raise ValueError('original observation manifest required')
        value,current=_schedule(source.parent,owner,guard=guard)
        if current!=ref:raise ValueError('training observation source changed')
        options.append(value['options'])
    if options[0]!=options[1]:raise ValueError('original observation options differ')
    guard()
    if deploy._bytes(path,private=True,maximum=65536)!=raw:raise ValueError('training observation transition changed')
    return body


def activation_options(run,reservation,*,previous,selection,guard):
    """Require the exact captured previous schedule in the existing reservation."""
    body=read_transition(run,previous=previous,selection=selection,guard=guard)
    managed=reservation.data.get('manage_observations') is True
    if managed!=(body is not None):raise ValueError('original training observation reservation scope differs')
    if body is None:return {},{}
    if reservation.data.get('previous_observation_schedule')!=body['previous']:
        raise ValueError('original training observation reservation source differs')
    selected=Path(body['selected']['path']).parent;old=Path(body['previous']['path']).parent
    return dict(observation_schedule=selected),dict(observation_schedule=selected,previous_observation_schedule=old)
