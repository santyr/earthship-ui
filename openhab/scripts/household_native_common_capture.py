"""Pinned capture-only entry for the existing native forecast service.

The component owner's established preissue path performs all acquisition. This
adapter adds no publisher, numerical run, model selection or equipment action.
"""
from household.state_storage import MAX_ARCHIVE_BYTES
from pathlib import Path
from hashlib import sha256
from household.codec import loads

SCHEMA='earthship-native-common-capture-config/v1'
PACKED_SCHEMA='earthship-native-common-capture-config/v2'
HISTORY_SCHEMA='earthship-native-common-capture-config/v3'
RECEIPT_SCHEMA='earthship-native-common-capture-config/v4'
MEMBERSHIP_SCHEMA='earthship-native-common-capture-config/v5'
CLOCK='*-*-* *:04/5:18 UTC'
WARM_LEAD_SECONDS = 57
# The five seconds before the warm target are available for unreserved
# launcher admission. Actual issue and query windows remain authoritative.
CAPTURE_ADMISSION_WAIT_SECONDS = 5
PATHS=('profile_path','weather_config','conditioning_selection','state','view','observation_path','shared_state_store','source_handoff_store')


def read_config(path,pin):
    return _read_config(path,pin,None)


def _read_config(path,pin,checked_paths):
    import household_cycle_deploy as deploy
    from thermal_model.graduation_policy import _sha
    path=deploy._path(path);raw=deploy._bytes(path,private=True,maximum=8192)
    if sha256(raw).hexdigest()!=_sha(pin):raise ValueError('original common capture configuration differs')
    value=loads(raw)
    schema=value.get('schema') if isinstance(value,dict) else None
    fields={'schema',*PATHS,'profile_sha256','maximum_store_bytes','extended_pv'}
    history_schema=schema in (HISTORY_SCHEMA,RECEIPT_SCHEMA,MEMBERSHIP_SCHEMA)
    receipt_schema=schema==RECEIPT_SCHEMA or schema==MEMBERSHIP_SCHEMA and 'calibrated_receipt_selection' in value
    if schema==PACKED_SCHEMA or history_schema and 'packed_archive' in value:fields.add('packed_archive')
    if history_schema:fields.add('history_catalog')
    if receipt_schema:fields.add('calibrated_receipt_selection')
    if schema==MEMBERSHIP_SCHEMA:fields.add('history_membership_archive')
    if (schema not in (SCHEMA,PACKED_SCHEMA,HISTORY_SCHEMA,RECEIPT_SCHEMA,MEMBERSHIP_SCHEMA) or set(value)!=fields or
            type(value['maximum_store_bytes']) is not int or not 1<=value['maximum_store_bytes']<=MAX_ARCHIVE_BYTES or
            type(value['extended_pv']) is not bool):raise ValueError('closed bounded common capture configuration required')
    _sha(value['profile_sha256'])
    def reference(name):
        resolved=deploy._path(name)
        if checked_paths is not None:checked_paths.append((name,resolved))
        return resolved
    for key in PATHS:reference(value[key])
    if len({value[k] for k in ('state','view','shared_state_store','source_handoff_store')})!=4:
        raise ValueError('distinct common capture owner outputs required')
    if 'packed_archive' in fields:
        archive=value['packed_archive']
        if (not isinstance(archive,dict) or set(archive)!={'journal','intent_sha256'}
                or not isinstance(archive['journal'],str) or not Path(archive['journal']).is_absolute()):
            raise ValueError('explicit pinned packed archive capture selection required')
        journal=reference(archive['journal'])
        store=Path(value['shared_state_store'])
        if journal.is_relative_to(store) or store.is_relative_to(journal):
            raise ValueError('distinct packed archive capture journal required')
        _sha(archive['intent_sha256'])
    if history_schema:
        history=value['history_catalog']
        if (not isinstance(history,dict) or set(history)!={'path','max_segments','legacy_ledger'}
                or type(history['max_segments']) is not int or history['max_segments']<1
                or any(not isinstance(history[key],str) or not Path(history[key]).is_absolute()
                       for key in ('path','legacy_ledger'))):
            raise ValueError('closed bounded common history catalog required')
        paths=[reference(history[key]) for key in ('path','legacy_ledger')]
        paths.append(Path(value['shared_state_store']))
        if any(a.is_relative_to(b) or b.is_relative_to(a) for i,a in enumerate(paths) for b in paths[:i]):
            raise ValueError('distinct common history and publication stores required')
    if schema==MEMBERSHIP_SCHEMA:
        selection=value['history_membership_archive']
        if (not isinstance(selection,dict) or set(selection)!={'directory','sha256'}
                or not isinstance(selection['directory'],str) or not Path(selection['directory']).is_absolute()):
            raise ValueError('explicit pinned history membership archive required')
        directory=reference(selection['directory'])
        if any(directory.is_relative_to(path) or path.is_relative_to(directory) for path in paths):
            raise ValueError('distinct membership archive and live owner directories required')
        _sha(selection['sha256'])
    if receipt_schema:
        selection=value['calibrated_receipt_selection']
        if (not value['extended_pv'] or not isinstance(selection,dict) or set(selection)!={'path','sha256'}
                or not isinstance(selection['path'],str) or not Path(selection['path']).is_absolute()):
            raise ValueError('explicit pinned calibrated receipt selection required')
        manifest=reference(selection['path'])
        if any(manifest.is_relative_to(Path(value[key])) for key in ('state','shared_state_store','source_handoff_store')):
            raise ValueError('calibrated receipt selection requires an external manifest')
        _sha(selection['sha256'])
    return value,raw


def _configuration_guard(path,pin,settings,raw):
    """Recheck one immutable configuration throughout an acquisition.

    Only the pure schema checks are shared. Re-read the owned file and
    check every configured path at each checkpoint. Many paths share
    ancestors, so inspect each component just once per call.
    """
    import os
    import stat
    import household_cycle_deploy as deploy
    paths=[]
    if _read_config(path,pin,paths)!=(settings,raw):
        raise ValueError('common capture selection changed')
    # Non-absolute inputs need fresh cwd resolution. Preserve the general
    # reader for those and for filesystems with unusual path semantics.
    def full():
        if read_config(path,pin)!=(settings,raw):
            raise ValueError('common capture selection changed')
    if not Path(path).is_absolute() or any(not Path(name).is_absolute() for name,_ in paths):
        return full
    prefixes=tuple(dict.fromkeys(str(p) for _,resolved in paths
                                 for p in (*reversed(resolved.parents),resolved)))
    def verify():
        current=deploy._bytes(path,private=True,maximum=8192)
        if current!=raw:
            raise ValueError('original common capture configuration differs')
        if loads(current)!=settings:
            raise ValueError('common capture selection changed')
        for prefix in prefixes:
            try:
                mode=os.lstat(prefix).st_mode
            except FileNotFoundError:
                # As in Path.resolve(strict=False), future outputs may not exist.
                continue
            except OSError:
                return full()
            if stat.S_ISLNK(mode):return full()
    return verify


def history_membership_arguments(settings):
    archive = settings.get('history_membership_archive')
    return {
        '--shared-history-membership-pack': [] if archive is None else [archive['directory']],
        '--shared-history-membership-sha256': [] if archive is None else [archive['sha256']],
    }


def common_history_lease(settings, *, guard):
    from contextlib import nullcontext
    history=settings.get('history_catalog')
    if history is None:
        return nullcontext()
    from household.state_history_catalog import open_history_catalog
    return open_history_catalog(history['path'],max_segments=history['max_segments'],guard=guard)


def verify_forecast_profiles(stage, *, deployment_sha256, guard, clock, qualified_family_sha256=None):
    """Exercise both selected owners on the staged interpreter without issuing a forecast."""
    from household_native_family import selected_common_capture
    if qualified_family_sha256 is None:
        reference = selected_common_capture(stage, deployment_sha256=deployment_sha256, guard=guard)
    else:
        # The admitting parent verified the whole family, including historical
        # dispatch. Bind its exact bytes across the separate capped interpreter.
        from household_cycle_deploy import _bytes
        path = stage.parent / 'family/family.json'
        guard()
        family_bytes = _bytes(path, private=True)
        if sha256(family_bytes).hexdigest() != qualified_family_sha256:
            raise ValueError('staged forecast family digest differs')
        family = loads(family_bytes)
        if family['stage'] != str(stage) or family['deployment_sha256'] != deployment_sha256:
            raise ValueError('staged forecast family selection differs')
        reference = family.get('common_capture')
    if reference is None:
        return
    from household.cycle_weather import CycleWeather
    from weather_learning.production_pv_runtime import ComponentOwner
    settings, original = read_config(reference['path'], reference['sha256'])
    archive = settings.get('history_membership_archive')
    if archive is not None:
        from household.state_history_membership_pack import HistoryMembershipPack
        catalog = Path(settings['history_catalog']['path'])
        pack = HistoryMembershipPack(archive['directory'], catalog=catalog, manifest_sha256=archive['sha256'])
        pack.storage_bytes(catalog/'membership', guard=guard)
    selection = settings.get('calibrated_receipt_selection')
    receipts = None
    if selection is not None:
        from household.calibrated_receipt_selection import ReceiptSelection
        guard()
        receipts = ReceiptSelection(selection['path'], manifest_sha256=selection['sha256'],
                                    owner_store=settings['state'])
    weather = CycleWeather(Path(settings['weather_config']), clock=clock, guard=guard)
    component = ComponentOwner(Path(settings['profile_path']), expected_sha256=settings['profile_sha256'],
                               clock=clock, guard=guard)
    weather.verify()
    component.verify()
    with common_history_lease(settings,guard=guard):
        guard()
    if receipts is not None:
        receipts.verify()
    if read_config(reference['path'], reference['sha256'])[1] != original:
        raise ValueError('common capture configuration changed during qualification')


def wait_for_capture_window(*,guard,clock=None,sleep=None,monotonic=None):
    """Align the owned warm start with acquisition without shifting issue time."""
    from datetime import datetime,timezone,timedelta
    import time
    from thermal_model.native_operational_io import _next_issue
    clock=clock or (lambda:datetime.now(timezone.utc))
    sleep=sleep or time.sleep;monotonic=monotonic or time.monotonic
    started=monotonic();now=clock();issue=_next_issue(now)
    earliest=issue-timedelta(seconds=WARM_LEAD_SECONDS);target=issue-timedelta(seconds=52)
    latest=issue-timedelta(seconds=46)
    while True:
        guard();now=clock()
        if not earliest<=now<=latest or monotonic()-started>6:
            raise ValueError('original bounded common capture warm window required')
        if now>=target:return
        sleep(min(.1,(target-now).total_seconds()))


def run(config_path,config_sha256,*,stage,deployment_sha256,cycle_config,forecast_config,code_revision):
    import household_cycle_deploy as deploy
    from household.native_selection_reader import NativeSelectionReader
    from household.packed_archive_rollover import selected_packed_publication
    from component_household_worker import run as capture
    stage=deploy._path(stage);settings,raw=read_config(config_path,config_sha256)
    deployment=deploy._bytes(stage/'deployment.json',private=True,maximum=262144)
    if sha256(deployment).hexdigest()!=deployment_sha256:raise ValueError('original common capture stage pin differs')
    record=loads(deployment);cycle_raw=deploy._bytes(stage/'cycle.json',private=True,maximum=8192);cycle=loads(cycle_raw)
    own=Path(__file__).resolve();source='openhab/scripts/household_native_common_capture.py'
    if (own!=stage/'sources'/source or record['source_manifest'].get(source)!=sha256(deploy._bytes(own)).hexdigest() or
            record['code_revision']!=code_revision or deploy._path(cycle_config)!=stage/'cycle.json' or
            cycle['forecast_config']!=str(deploy._path(forecast_config)) or sha256(cycle_raw).hexdigest()!=record['cycle_sha256']):
        raise ValueError('same staged common capture owner required')
    expected=dict(stage=str(stage),deployment_sha256=deployment_sha256)
    # Keep each selection check fresh without spawning systemctl per source checkpoint.
    with NativeSelectionReader(expected=expected) as read_selection:
        check_config=_configuration_guard(config_path,config_sha256,settings,raw)
        def guard():
            check_config()
            if read_selection()!=expected:raise ValueError('effective common capture stage differs')
        if read_selection()!=expected:raise ValueError('effective common capture stage differs')
        wait_for_capture_window(guard=guard)
        packed=settings.get('packed_archive',{})
        # The worker checks the capture configuration at its normal phase
        # boundaries. Standby quota scans must not reread it for every file.
        with selected_packed_publication(settings['shared_state_store'],packed.get('journal'),
                intent_sha256=packed.get('intent_sha256')), common_history_lease(settings,guard=guard):
            result=capture(state=Path(settings['state']),view=Path(settings['view']),
                observation_path=Path(settings['observation_path']),profile_path=Path(settings['profile_path']),profile_sha256=settings['profile_sha256'],
                publish=True,shared_state_store=Path(settings['shared_state_store']),shared_state_revision=code_revision,
                shared_state_max_bytes=settings['maximum_store_bytes'],shared_weather_config=Path(settings['weather_config']),
                shared_extended_pv=settings['extended_pv'],source_handoff_store=Path(settings['source_handoff_store']),
                shared_independent_capture=True,shared_common_capture=True,shared_thermal_weather_selection=Path(settings['conditioning_selection']),guard=guard)
        guard()
        if read_selection()!=expected:raise ValueError('common capture owner changed')
        return result
