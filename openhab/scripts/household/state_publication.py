"""Immutable state objects, serialized predecessor check and atomic read pointer."""
from .state_storage import MAX_ARCHIVE_BYTES, MAX_READER_DRAIN_SECONDS, acquire_publication_lock as _acquire_publication_lock
from pathlib import Path
from contextlib import ExitStack
from hashlib import sha256
import os,re,secrets,fcntl,shutil
from .codec import canonical,identity,loads
from .state_contracts import SCHEMA,MAX_STATE_BYTES,seal,validate_household_state
from .state_fields import DIGEST,clock
from .state_storage import recover_pending_links,entries
from .state_outcome_checkpoint import STATUS as OUTCOME_STATUS, OutcomeAttachmentUnavailable, OutcomeUpdate, read_checkpoint
from household_observation import _private_file,_directory,_move_no_replace

# One archive-charged staging slot under the common publication lock.
# Only the publication lock holder may recycle this scratch copy. The
# immutable candidate already exists in objects before this write starts.
_POINTER_STAGE = '.state-current.next'
_ADVICE_PARENT_STAGE='.state-'+sha256(b'earthship advice state parent').hexdigest()[:32]

# Apply the current reader's status contract only to new publications. Retained
# originals must remain readable under the contract they were issued with.
def _public_statuses(statuses):
    if not isinstance(statuses, dict):
        raise ValueError('public status map required')
    for name, status in statuses.items():
        if (not _reason_code(name) or not isinstance(status, dict)
                or set(status) != {'available', 'reason'} or type(status['available']) is not bool
                or (status['reason'] is not None if status['available'] else not _reason_code(status['reason']))):
            raise ValueError('public status requires availability and a stable reason')


def _reason_code(value):
    return isinstance(value, str) and re.fullmatch(r'[a-z][a-z0-9_]{0,95}', value) is not None


def _public_reference(value):
    # String.length in the installed JS reader counts UTF-16 code units.
    return isinstance(value, str) and 0 < len(value.encode('utf-16-le')) <= 256


def _public_forecast(bundle):
    _public_statuses(bundle['component_status'])
    if not _public_reference(bundle['scenario_id']):
        raise ValueError('public status requires a bounded scenario reference')
    for product in bundle['products']:
        if (product['schema'] != 'earthship-forecast-product/v1'
                or any(not _public_reference(product[k]) for k in
                       ('target', 'entity_id', 'physical_scope', 'unit', 'model_id'))
                or product['reason'] is not None and not _reason_code(product['reason'])):
            raise ValueError('public status requires bounded product metadata')
        uncertainty = product['uncertainty']
        assumptions = uncertainty['assumptions']
        if (not _public_reference(uncertainty['qualification'])
                or not isinstance(assumptions, dict)
                or not isinstance(assumptions.get('charge_completion_modeled', False), bool)
                or (assumptions.get('bank_epoch_id') is not None
                    and not _public_reference(assumptions['bank_epoch_id']))):
            raise ValueError('public status requires typed product assumptions')


def _publication_state(state, now):
    v = validate_household_state(state, now=now)
    links = v['applicability']
    _public_statuses(v['component_status'])
    _public_statuses(links.get('products', {}))
    if v['forecast'] is not None:
        _public_forecast(v['forecast'])
    bank = v['snapshot']['operating_context'].get('bank_configuration')
    if bank and bank['status'] == 'unavailable' and not _reason_code(bank['reason']):
        raise ValueError('public status requires a bank reason code')
    if ('same_snapshot' in links and type(links['same_snapshot']) is not bool
            or any(k in links and (not isinstance(links[k], str) or not DIGEST.fullmatch(links[k]))
                   for k in ('current_snapshot_id', 'forecast_input_snapshot_id'))):
        raise ValueError('public status requires typed snapshot links')
    if not _reason_code(v['learning_status']['reason']):
        raise ValueError('public status requires a stable learning reason')
    # The receiving JSON reader cannot represent larger integer counters exactly.
    if v['generation_sequence'] >= 2**53 or any(
            value >= 2**53 for key, value in v['history'].items() if key.endswith('_count')):
        raise ValueError('public status counters must be safe integers')
    return v


def assemble_household_state(*,snapshot,forecast,advisories,history,applicability,previous_state,now,producer_revision=None,history_checkpoint=False,outcome_update=None,withdraw_outcome_checkpoint=False):
    if type(history_checkpoint) is not bool:raise ValueError('explicit history checkpoint status required')
    if hasattr(snapshot,'to_dict'):snapshot=snapshot.to_dict()
    if (previous_state is not None and history==previous_state['history']
            and 'history_checkpoint' in previous_state['component_status']):
        history_checkpoint=True
    if type(withdraw_outcome_checkpoint) is not bool or (withdraw_outcome_checkpoint and outcome_update is not None):
        raise ValueError('explicit outcome checkpoint update or withdrawal required')
    if outcome_update is not None and type(outcome_update) is not OutcomeUpdate:
        raise ValueError('typed outcome update required')
    prior_outcomes=previous_state is not None and OUTCOME_STATUS in previous_state['component_status']
    outcome_bound=not withdraw_outcome_checkpoint and (prior_outcomes or outcome_update is not None)
    if prior_outcomes and not history_checkpoint:
        history=previous_state['history'];history_checkpoint=True
    if withdraw_outcome_checkpoint and history_checkpoint:
        history={**history,'outcome_count':0,'outcome_watermark':None}
    if outcome_bound:
        summary=outcome_update.summary() if outcome_update is not None else {
            key:previous_state['history'][key] for key in ('outcome_count','outcome_watermark')}
        history={**history,**summary}
    history_status={'history_checkpoint':{'available':True,'reason':None}} if history_checkpoint else {}
    if outcome_bound:history_status[OUTCOME_STATUS]={'available':True,'reason':None}
    if forecast is not None:
        # A current snapshot is allowed to be newer, but forecast inputs stay frozen.
        _public_statuses(applicability.get('products', {}))
        product_applicability=dict(applicability.get('products',{}));bank=snapshot['operating_context'].get('bank_configuration',{})
        if bank.get('status')=='declared':
            for p in forecast['products']:
                if p['target'] not in ('reported_soc','captured_pv'):continue
                assumptions=p['uncertainty']['assumptions']
                if assumptions.get('bank_epoch_id')!=bank['epoch_id'] or assumptions.get('nominal_bank_kwh')!=bank['nominal_bank_kwh']:
                    product_applicability[p['target']]={'available':False,'reason':'bank_configuration_changed_or_unbound'}
                    product_applicability['advisories']={'available':False,'reason':'bank_configuration_changed_or_unbound'}
        applicability={**applicability,'products':product_applicability,'forecast_input_snapshot_id':forecast['input_snapshot_id'],
          'current_snapshot_id':snapshot['snapshot_id'],'same_snapshot':forecast['input_snapshot_id']==snapshot['snapshot_id']}
    v=seal(dict(schema=SCHEMA,previous_state_id=None if previous_state is None else previous_state['state_id'],
      generation_sequence=1 if previous_state is None else previous_state['generation_sequence']+1,published_at=now,assembled_at=now,
      producer_revision=snapshot['code_revision'] if producer_revision is None else producer_revision,snapshot=snapshot,forecast=forecast,advisories=advisories,applicability=applicability,
      history=history,learning_status={'promotion_allowed':False,'reason':'explicit_evaluation_policy_required'},
      component_status={'forecast':{'available':forecast is not None,'reason':None if forecast else 'not_available'},
                        'advisories':{'available':advisories is not None,'reason':None if advisories else 'not_available'},
                        'history':{'available':bool(history),'reason':None if history else 'history_references_not_bound'},**history_status},
      model_actuation_authority='none',automatic_actuation=False),'state_id')
    if (previous_state is not None and snapshot['snapshot_id']==previous_state['snapshot']['snapshot_id']
            and previous_state['component_status'].get('observation_original') is not None):
        v['component_status']['observation_original']=previous_state['component_status']['observation_original']
        v=seal({k:x for k,x in v.items() if k!='state_id'},'state_id')
    return _publication_state(v, now)

def read_current(store):
    p=Path(store)/'current.json'
    try:
        before = p.lstat()
    except FileNotFoundError:
        return None
    try:
        raw = _private_file(p, MAX_STATE_BYTES)[0]
    except ValueError:
        # A rename unlinks an open reader's old inode and changes its ctime.
        # Retry once only across an actual replacement, never for in-place
        # mutation or for malformed content in a successfully read file.
        if os.path.samestat(before, p.lstat()):
            raise
        raw = _private_file(p, MAX_STATE_BYTES)[0]
    v=loads(raw)
    return validate_household_state(v,now=v['published_at'])

def _write(path,encoded):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(encoded);stream.flush();os.fsync(stream.fileno())

def _sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _stage_advice_parent(objects, advice_directory, encoded):
    try:
        advice_directory.mkdir(mode=0o700)
    except FileExistsError:
        _directory(advice_directory)
    else:
        _sync_directory(advice_directory.parent)
    temp = objects / ('.pending-' + secrets.token_hex(16))
    fd = os.open(objects, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        _write(temp, encoded)
        _move_no_replace(fd, temp.name, _ADVICE_PARENT_STAGE)
        os.fsync(fd)
    finally:
        temp.unlink(missing_ok=True)
        os.close(fd)


def _install_advice_parent(target, encoded):
    fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            _move_no_replace(fd, _ADVICE_PARENT_STAGE, target.name)
        except FileExistsError:
            if _private_file(target, MAX_STATE_BYTES)[0] != encoded:
                raise ValueError('immutable staged advice state differs')
            os.unlink(_ADVICE_PARENT_STAGE, dir_fd=fd)
        os.fsync(fd)
    finally:
        os.close(fd)


def _recover_advice_parent(root, objects, *, guard):
    """Complete archival custody without replacing the current pointer."""
    stage = objects / _ADVICE_PARENT_STAGE
    try:
        encoded = _private_file(stage, MAX_STATE_BYTES)[0]
    except FileNotFoundError:
        return
    state = loads(encoded)
    validate_household_state(state, now=state['published_at'])
    if canonical(state) != encoded or state['advisories'] is None or state['forecast'] is None:
        raise ValueError('canonical staged advice state required')
    from .state_advice_originals import FIELDS, MAX_BYTES

    target = objects / (state['state_id'] + '.json')
    advice_directory = root / 'advice-originals'
    _directory(advice_directory)
    try:
        original = _private_file(advice_directory / target.name, MAX_BYTES)[0]
    except FileNotFoundError:
        # The transaction stopped before it retained an advice original.
        guard()
        stage.unlink()
        _sync_directory(objects)
        return
    value = loads(original)
    if (not isinstance(value, dict) or set(value) != FIELDS or canonical(value) != original or
            value['schema'] not in ('earthship-household-advice-original/v2', 'earthship-household-advice-original/v3') or
            value['issued'] is not False or value['automatic_actuation'] is not False or
            value['evidence_id'] != identity({key: item for key, item in value.items() if key != 'evidence_id'})):
        raise ValueError('sealed retained advice original required')
    binding = {
        'state_id': state['state_id'],
        'state_bytes_sha256': sha256(encoded).hexdigest(),
        'producer_revision': state['producer_revision'],
        'bundle_id': state['forecast']['bundle_id'],
        'input_snapshot_id': state['forecast']['input_snapshot_id'],
        'advisory_id': state['advisories']['advisory_id'],
    }
    if any(value[key] != item for key, item in binding.items()):
        raise ValueError('retained advice differs from staged state parent')
    guard()
    _install_advice_parent(target, encoded)


def publish_household_state(state,*,store,expected_current_id,guard,maximum_store_bytes=16*1024*1024,weather_evidence=None,forecast_evidence=None,advice_context=None,advice_scenarios=None,advice_capabilities=None,advice_baseline_enabled=True,before_pointer=None,advice_forecast_snapshot=None,confirm_publication=False,clock_now=None,observation_retention=None,observation_predecessor=None,outcome_update=None,withdraw_outcome_checkpoint=False):
    if type(confirm_publication) is not bool or confirm_publication and not callable(clock_now):raise ValueError('explicit owner confirmation clock required')
    if before_pointer is not None and not callable(before_pointer):raise ValueError('explicit owner checkpoint callback required')
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:raise ValueError('bounded state retention budget required')
    v = _publication_state(state, state['published_at'])
    encoded = canonical(v)
    outcome_bound=OUTCOME_STATUS in v['component_status']
    if type(withdraw_outcome_checkpoint) is not bool or (withdraw_outcome_checkpoint and outcome_bound):
        raise ValueError('explicit outcome checkpoint withdrawal requires event-only state')
    if outcome_update is not None and (type(outcome_update) is not OutcomeUpdate or not outcome_bound):
        raise ValueError('typed outcome update requires a bound checkpoint')
    observation_bound='observation_original' in v['component_status']
    if (observation_retention is not None or observation_predecessor is not None) and not observation_bound:
        raise ValueError('retained observations require a declared original dependency')
    from .weather_originals import validate_weather_original,read_weather_original,archive_size,retain_under_lock,MAX_ORIGINAL
    from .weather_originals import read_weather_blob_for_retention
    from .weather_blob_storage import encode as encode_weather_storage
    weather=None if v['forecast'] is None else v['forecast'].get('weather')
    from .forecast_originals import STATUS,encode_original,read_original
    independent=v['forecast'] is not None and STATUS in v['forecast']['component_status']
    if advice_forecast_snapshot is not None and (not independent or advice_context is None):
        raise ValueError('retained independent forecast and advice context required')
    if forecast_evidence is not None and not independent:raise ValueError('numerical original requires its selected independent bundle')
    if weather_evidence is not None and weather is None:raise ValueError('weather original requires the selected weather view')
    if advice_context is None and v['advisories'] is not None and 'retained_baseline_comfort_comparison' in v['advisories']['reasons']:
        raise ValueError('original advice context required for retained baseline')
    weather_raw=None;weather_blobs={}
    if weather_evidence is not None:
        validate_weather_original(weather_evidence,weather)
        weather_raw,weather_blobs=encode_weather_storage(weather_evidence)
    root=Path(store);root.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(root)
    objects=root/'objects';objects.mkdir(mode=0o700,exist_ok=True);_directory(objects)
    lockfd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    temp = None
    outcome_locks=ExitStack()
    try:
        _acquire_publication_lock(lockfd,guard=guard)
        recover_pending_links(objects,maximum=MAX_STATE_BYTES)
        for name in ('weather-originals','weather-emissions','weather-blobs','advice-originals','state-emissions','observation-originals'):
            if (root/name).exists():recover_pending_links(root/name,maximum=MAX_ORIGINAL)
        _recover_advice_parent(root,objects,guard=guard)
        previous=read_current(root)
        forecast_blob=None
        if independent:
            if forecast_evidence is None:original_preparation=read_original(root,v['forecast'])
            else:
                original_preparation=forecast_evidence
                from .weather_originals import read_forecast_inputs
                frozen=read_forecast_inputs(root,forecast_evidence['input_retention'])
                if weather is not None:
                    original=weather_evidence if weather_evidence is not None else read_weather_original(root,weather)
                    if original['evidence_id']!=forecast_evidence['weather_evidence_id']:raise ValueError('numerical and weather originals differ')
                forecast_blob=encode_original(forecast_evidence,frozen,store=root,expected_bundle=v['forecast'])
            if advice_forecast_snapshot is not None:
                from .weather_originals import read_forecast_inputs
                original_inputs=read_forecast_inputs(root,original_preparation['input_retention'])
                if original_inputs.to_dict()['input_snapshot']!=advice_forecast_snapshot:
                    raise ValueError('advice differs from retained original forecast snapshot')
        if weather_evidence is not None and weather_evidence.get('schema')=='earthship-cycle-weather-original/v2':
            from .weather_originals import read_weather_inputs
            retained=read_weather_inputs(root,weather_evidence['input_retention'])
            if retained.to_dict()!=weather_evidence['frozen_inputs']:raise ValueError('retained weather inputs differ from publication')
        if (None if previous is None else previous['state_id'])!=expected_current_id or v['previous_state_id']!=expected_current_id:raise ValueError('state predecessor changed')
        if v['generation_sequence']!=(1 if previous is None else previous['generation_sequence']+1) or previous and clock(v['published_at'])<clock(previous['published_at']):raise ValueError('late job refused')
        if previous and clock(v['snapshot']['as_of'])<clock(previous['snapshot']['as_of']):raise ValueError('older input snapshot refused')
        if previous and previous['forecast'] and v['forecast'] and clock(v['forecast']['origin'])<clock(previous['forecast']['origin']):raise ValueError('older forecast issue refused')
        if (previous and previous['snapshot']['snapshot_id']==v['snapshot']['snapshot_id']
                and 'observation_original' in previous['component_status'] and not observation_bound):
            raise ValueError('unchanged snapshot cannot drop its observation original dependency')
        outcome_blobs={}
        verify_outcome_owner=None
        prior_outcome=previous is not None and OUTCOME_STATUS in previous['component_status']
        if prior_outcome and not outcome_bound and not withdraw_outcome_checkpoint:
            raise ValueError('selected outcome checkpoint cannot disappear without withdrawal')
        if outcome_bound:
            same_outcome=prior_outcome and all(v['history'][key]==previous['history'][key]
                                             for key in ('outcome_count','outcome_watermark'))
            if not same_outcome and outcome_update is None:
                raise ValueError('new outcome checkpoint requires qualified score owner retention')
            if outcome_update is not None:
                predecessor_reports=[]
                if prior_outcome:
                    prior_checkpoint,predecessor_reports=read_checkpoint(root,previous['history']['outcome_watermark'],
                        count=previous['history']['outcome_count'],known_at=previous['published_at'],guard=guard)
                    if not same_outcome and clock(outcome_update.captured_at)<=clock(prior_checkpoint['captured_at']):
                        raise ValueError('new outcome checkpoint must advance its capture clock')
                try:
                    outcome_blobs,verify_outcome_owner=outcome_update.prepare(root,history=v['history'],
                        known_at=v['published_at'],predecessor_reports=predecessor_reports,
                        lock_stack=outcome_locks,guard=guard)
                except (OSError,ValueError,TimeoutError) as error:
                    raise OutcomeAttachmentUnavailable(str(error)) from error
        observation_raw=None;observation_path=None;prior_observation=None
        if observation_bound:
            from .observation_originals import publication_original,BUCKET as OBSERVATION_BUCKET
            observation_raw=publication_original(v,previous=previous,store=root,reference=observation_retention,guard=guard,predecessor=observation_predecessor)
            observation_path=root/OBSERVATION_BUCKET/(v['snapshot']['snapshot_id']+'.json')
            try:prior_observation=_private_file(observation_path,8192)[0]
            except FileNotFoundError:pass
            if prior_observation is not None and prior_observation!=observation_raw:
                raise ValueError('immutable observation snapshot original differs')
        advice_raw=None;advice_path=None;prior_advice=None;confirmation_raw=None;confirmation_path=None;prior_confirmation=None
        if advice_context is not None:
            from .state_advice_originals import prepare_advice_original,advice_confirmation
            advice_original=prepare_advice_original(v,policy_context=advice_context,previous_state=previous,
                candidate_scenarios=advice_scenarios,capability_registry=advice_capabilities,baseline_thermal_enabled=advice_baseline_enabled,forecast_snapshot=advice_forecast_snapshot)
            advice_raw=canonical(advice_original);advice_path=root/'advice-originals'/(v['state_id']+'.json')
            try:prior_advice=_private_file(advice_path,128*1024)[0]
            except FileNotFoundError:pass
            if prior_advice is not None and prior_advice!=advice_raw:raise ValueError('immutable original advice differs')
            confirmation_raw=canonical(advice_confirmation(advice_original,state=v))
            confirmation_path=root/'advice-originals'/(loads(confirmation_raw)['confirmation_id']+'.json')
            try:prior_confirmation=_private_file(confirmation_path,4096)[0]
            except FileNotFoundError:pass
            if prior_confirmation is not None and prior_confirmation!=confirmation_raw:raise ValueError('immutable advice confirmation differs')
        guard()
        if shutil.disk_usage(root).free<2*len(encoded)+(0 if weather_raw is None else len(weather_raw))+sum(map(len,weather_blobs.values()))+sum(map(len,outcome_blobs.values()))+(0 if forecast_blob is None else len(forecast_blob[1]))+(0 if advice_raw is None else len(advice_raw)+len(confirmation_raw))+(0 if observation_raw is None else len(observation_raw))+(4096 if confirm_publication else 0)+32*1024**2:raise (OutcomeAttachmentUnavailable if outcome_blobs else ValueError)('state publication disk reserve exhausted')
        target=objects/(v['state_id']+'.json')
        try:old=_private_file(target,MAX_STATE_BYTES)[0]
        except FileNotFoundError:old=None
        if old is not None and old!=encoded:raise ValueError('immutable state differs')
        weather_path=None if weather_raw is None else root/'weather-originals'/(weather['weather_id']+'.json')
        prior_weather=None
        if weather_path is not None:
            try:prior_weather=_private_file(weather_path,MAX_ORIGINAL)[0]
            except FileNotFoundError:pass
            if prior_weather is not None:
                # Preserve existing v1 or v2 bytes rather than rewriting immutable custody.
                if read_weather_original(root,weather)!=weather_evidence:raise ValueError('immutable weather custody already differs')
                weather_raw=prior_weather;weather_blobs={}
        if forecast_blob is not None:weather_blobs[forecast_blob[0]]=forecast_blob[1]
        for pin,raw in outcome_blobs.items():
            if pin in weather_blobs and weather_blobs[pin]!=raw:raise ValueError('immutable outcome blob collision')
        pending_blobs=[]
        for pin,blob_raw in (weather_blobs | outcome_blobs).items():
            path=root/'weather-blobs'/(pin+'.json')
            try:prior_blob=read_weather_blob_for_retention(root,pin,MAX_ORIGINAL)
            except FileNotFoundError:prior_blob=None
            if prior_blob is not None and prior_blob!=blob_raw:raise ValueError('immutable weather blob differs')
            if prior_blob is None:pending_blobs.append((path,blob_raw))
        reserve=int(old is None)+int(weather_raw is not None and prior_weather is None)+len(pending_blobs)+int(advice_raw is not None and prior_advice is None)+int(confirmation_raw is not None and prior_confirmation is None)
        needed=(len(encoded) if old is None else 0)+(len(weather_raw) if weather_raw is not None and prior_weather is None else 0)
        needed+=sum(len(raw) for _,raw in pending_blobs)+(len(advice_raw) if advice_raw is not None and prior_advice is None else 0)+(len(confirmation_raw) if confirmation_raw is not None and prior_confirmation is None else 0)
        if observation_raw is not None and prior_observation is None:reserve+=1;needed+=len(observation_raw)
        if confirm_publication:reserve+=1;needed+=4096
        try:
            archive_bytes=archive_size(root,reserve=reserve)
        except (OSError,ValueError,TimeoutError) as error:
            if outcome_blobs:raise OutcomeAttachmentUnavailable(str(error)) from error
            raise
        if archive_bytes+needed>maximum_store_bytes:
            raise (OutcomeAttachmentUnavailable if outcome_blobs else ValueError)('state retention budget exhausted; retain replay originals')
        for path,raw in pending_blobs:
            guard();retain_under_lock(path,raw)
        if weather_raw is not None:
            retain_under_lock(weather_path,weather_raw);guard()
        if observation_raw is not None:
            retain_under_lock(observation_path,observation_raw);guard()
        if advice_raw is not None:
            if old is None:
                _stage_advice_parent(objects, advice_path.parent, encoded)
            retain_under_lock(advice_path,advice_raw);guard()
            if old is None:
                _install_advice_parent(target, encoded)
        elif old is None:
            object_temp=objects/('.pending-'+secrets.token_hex(16))
            try:
                _write(object_temp,encoded);os.link(object_temp,target)
                fd=os.open(objects,os.O_RDONLY|os.O_DIRECTORY)
                try:os.fsync(fd)
                finally:os.close(fd)
            finally:object_temp.unlink(missing_ok=True)
        stage = root / _POINTER_STAGE
        try:
            _private_file(stage, MAX_STATE_BYTES)
        except FileNotFoundError:
            pass
        else:
            # A prior writer exited before rename, possibly mid-write.
            stage.unlink()
        _write(stage, encoded)
        temp = stage
        guard()
        if independent:read_original(root,v['forecast'])
        guard()
        if advice_raw is not None:
            from .state_advice_originals import replay_advice_original
            replay_advice_original(loads(advice_raw),state=v)
        if before_pointer is not None:before_pointer(v)
        if observation_bound:
            from .observation_originals import read_snapshot_original
            marker,update=read_snapshot_original(root,v['snapshot']['snapshot_id'],guard=guard)
            if canonical(marker)!=observation_raw or update.to_dict()['snapshot']!=v['snapshot']:
                raise ValueError('observation original changed before pointer exposure')
        if outcome_bound:
            read_checkpoint(root,v['history']['outcome_watermark'],count=v['history']['outcome_count'],
                known_at=v['published_at'],guard=guard)
        if verify_outcome_owner is not None:
            try:verify_outcome_owner()
            except (OSError,ValueError,TimeoutError) as error:raise OutcomeAttachmentUnavailable(str(error)) from error
        guard()
        os.replace(temp,root/'current.json')
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        if read_current(root)!=v:raise ValueError('state readback differs')
        if confirmation_raw is not None:
            # This pointer is already published. Missing confirmation must not
            # relabel it as never published; the owner reports retention separately.
            try:guard();retain_under_lock(confirmation_path,confirmation_raw)
            except (OSError,ValueError,TimeoutError):pass
        if confirm_publication:
            from .state_confirmation import confirm_committed_state
            try:confirm_committed_state(root,v,clock_now=clock_now,guard=guard,maximum_store_bytes=maximum_store_bytes,under_lock=True)
            except (OSError,ValueError,TimeoutError):pass
        return v
    finally:
        try:outcome_locks.close()
        finally:
            try:
                if temp is not None:
                    temp.unlink(missing_ok=True)
            finally:
                os.close(lockfd)
