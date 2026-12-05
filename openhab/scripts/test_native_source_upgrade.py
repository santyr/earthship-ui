from copy import deepcopy
from datetime import datetime, timedelta, timezone
import pytest
from household_native_source_upgrade import verify_same_model


def test_protected_handoff_reuses_the_original_admission_with_same_issue_only():
    from household_native_source_upgrade import _protected_handoff_lead

    issue = datetime(2026, 12, 5, 19, 20, 15, tzinfo=timezone.utc)
    admitted = issue - timedelta(seconds=205)
    during_startup = admitted + timedelta(seconds=17)
    assert _protected_handoff_lead(issue, admitted, now=during_startup) == 150
    assert _protected_handoff_lead(issue, None, now=during_startup) == 195
    for requested_issue, origin_clock in (
        (None, admitted), (issue + timedelta(minutes=5), admitted),
        (issue, issue - timedelta(seconds=194)), (issue, during_startup + timedelta(seconds=1)),
    ):
        with pytest.raises(ValueError, match='original managed serving admission required'):
            _protected_handoff_lead(requested_issue, origin_clock, now=during_startup)


@pytest.mark.parametrize('packed',[False,True])
def test_common_capture_accepts_only_matching_effective_writer_revision(tmp_path,packed):
    from household_native_source_upgrade import verify_common_writer_revision
    import json
    from hashlib import sha256
    from household_native_common_capture import PACKED_SCHEMA,PATHS,SCHEMA
    capture=dict(schema=PACKED_SCHEMA if packed else SCHEMA,profile_sha256='c'*64,maximum_store_bytes=1024,extended_pv=False)
    capture.update({key:str(tmp_path/key) for key in PATHS})
    archive_flags=''
    if packed:
        capture['packed_archive']={'journal':str(tmp_path/'journal'),'intent_sha256':'e'*64}
        archive_flags=(f" --shared-state-store {capture['shared_state_store']}"
                       f" --shared-archive-journal {capture['packed_archive']['journal']}"
                       f" --shared-archive-intent-sha256 {capture['packed_archive']['intent_sha256']}")
    path=tmp_path/'capture.json'
    raw=json.dumps(capture).encode()
    path.write_bytes(raw)
    path.chmod(0o600)
    ref={'path':str(path),'sha256':sha256(raw).hexdigest()}
    weather='--shared-weather-config '+capture['weather_config']
    command='{ path=/python ; argv[]=/python worker '+weather+' --shared-common-prepare --shared-independent-capture --shared-state-revision '+'a'*40+archive_flags+' ; }'
    assert verify_common_writer_revision(common_capture=ref,code_revision='a'*40,
        writer_state={'ExecStart':command}) is None
    assert verify_common_writer_revision(common_capture=ref,code_revision='a'*40,
        writer_state={'ExecStart':command.replace(weather,weather.replace(' ','='))}) is None
    with pytest.raises(ValueError,match='capture configuration differs'):
        verify_common_writer_revision(common_capture={**ref,'sha256':'d'*64},code_revision='a'*40,
            writer_state={'ExecStart':command})
    if packed:
        with pytest.raises(ValueError,match='paired common writer archive selection'):
            verify_common_writer_revision(common_capture=ref,code_revision='a'*40,
                writer_state={'ExecStart':command.replace('e'*64,'f'*64)})
    for wrong in (command.replace(weather,''),command.replace(weather,weather+'-previous'),
                  command.replace(weather,weather+' '+weather.replace(' ','=')),command.replace('a'*40,'b'*40),command+' --shared-state-revision '+'a'*40,
                  command+' --shared-state-revision='+'b'*40,
                  command.replace('--shared-common-prepare','--shared-common-prepare-disabled'),
                  command.replace('--shared-independent-capture',''),'',None):
        with pytest.raises(ValueError):verify_common_writer_revision(common_capture=ref,
            code_revision='a'*40,writer_state={'ExecStart':wrong})


def test_legacy_source_upgrade_does_not_require_a_common_writer():
    from household_native_source_upgrade import verify_common_writer_revision
    assert verify_common_writer_revision(common_capture=None,code_revision=None,writer_state=None) is None


def original():
    return dict(artifact_sha256='a'*64,runtime_sha256='b'*64,
        protected_runtime_sources={'model.py':'c'*64},native_runtime_sources={'native.py':'d'*64},
        native_originals={'fit':{'path':'/original/fit','sha256':'e'*64}},
        model_verification={'receipt':{'path':'/original/receipt','sha256':'f'*64}},
        source_manifest={'wrapper.py':'1'*64})


def test_same_model_source_upgrade_preserves_original_clocks_and_configuration():
    old=original();new=deepcopy(old);new['source_manifest']['wrapper.py']='2'*64
    assert verify_same_model(old,new,b'original private config',b'original private config') is None


@pytest.mark.parametrize('key',['artifact_sha256','runtime_sha256','protected_runtime_sources','native_runtime_sources','native_originals','model_verification'])
def test_source_upgrade_cannot_bypass_training_or_model_gates(key):
    old=original();new=deepcopy(old);new['source_manifest']['wrapper.py']='2'*64
    new[key]='changed' if key!='model_verification' else {'receipt':{'sha256':'9'*64}}
    with pytest.raises(ValueError):verify_same_model(old,new,b'config',b'config')


def test_source_upgrade_cannot_change_configuration_or_hide_noop():
    old=original();new=deepcopy(old);new['source_manifest']['wrapper.py']='2'*64
    with pytest.raises(ValueError):verify_same_model(old,new,b'old config',b'new config')
    with pytest.raises(ValueError):verify_same_model(old,old,b'config',b'config')


def intake_cycles():
    old=dict(schema='earthship-household-cycle-config/v1',forecast_config='/private/old.json',
        retained_energy_parameters='/private/parameters.json',parameters_sha256='a'*64,
        evidence_directory='/private/old-evidence',observation_cache='/private/observation.json')
    new=dict(old,schema='earthship-household-cycle-config/v3',forecast_config='/private/new.json',
        evidence_directory='/private/new-evidence',source_handoff_store='/private/source-handoff',
        source_handoff_storage=dict(encoding='gzip',maximum_store_bytes=1024**3))
    return old,new


@pytest.mark.parametrize('transition',['enable','disable'])
def test_intake_toggle_can_preserve_identical_operational_sources(transition):
    from household_native_source_upgrade import verify_intake_selection
    old,new=intake_cycles()
    if transition=='disable':old,new=new,old
    model=original()
    assert verify_intake_selection(model,model,b'config',b'config',old_cycle=old,new_cycle=new,transition=transition) is None
    with pytest.raises(ValueError):verify_same_model(model,model,b'config',b'config')


@pytest.mark.parametrize('damage',['artifact_sha256','runtime_sha256','protected_runtime_sources','native_runtime_sources','native_originals','model_verification','config'])
def test_explicit_intake_toggle_cannot_promote_a_model_or_change_forecast_config(damage):
    from household_native_source_upgrade import verify_intake_selection
    old,new=intake_cycles();before=original();after=deepcopy(before)
    if damage!='config':after[damage]='changed' if damage!='model_verification' else {'receipt':{'sha256':'0'*64}}
    with pytest.raises(ValueError):verify_intake_selection(before,after,b'config',b'changed' if damage=='config' else b'config',old_cycle=old,new_cycle=new,transition='enable')


@pytest.mark.parametrize('damage',['direction','noop','cache','parameters','digest','owner','collision','unknown','extra','missing'])
def test_intake_toggle_is_closed_and_preserves_original_source_selection(damage):
    from household_native_handoff import verify_intake_transition
    old,new=intake_cycles();transition='enable'
    if damage=='direction':transition='disable'
    elif damage=='noop':old=deepcopy(new)
    elif damage=='cache':new['observation_cache']='/private/other.json'
    elif damage=='parameters':new['retained_energy_parameters']='/private/other-parameters.json'
    elif damage=='digest':new['parameters_sha256']='b'*64
    elif damage=='owner':new['source_handoff_store']='/different-owner/source-handoff'
    elif damage=='collision':new['source_handoff_store']=new['observation_cache']
    elif damage=='unknown':new['schema']='earthship-household-cycle-config/v4'
    elif damage=='extra':new['new_policy']='unqualified'
    else:new.pop('source_handoff_storage')
    with pytest.raises(ValueError):verify_intake_transition(new,old,transition=transition)


@pytest.mark.parametrize('extra',[{'intake_transition':None},{'intake_transition':True},{'intake_transition':'unknown'},{'unrecognized':False}])
def test_source_activation_refuses_open_or_ambiguous_context_before_reservation(tmp_path,monkeypatch,extra):
    import household_native_training as training
    from household_native_source_upgrade import activate_source
    context=dict(selection={},previous={},**extra)
    monkeypatch.setattr(training,'read',lambda path:deepcopy(context))
    with pytest.raises(ValueError):activate_source(tmp_path)

@pytest.mark.parametrize('calendar',[None,{'status':'partial','days':[]},{'status':'ready','days':[]}])
def test_v3_upgrade_requires_complete_calendar_before_selection(tmp_path,calendar):
    from household_native_source_upgrade import verify_source_calendar
    prepared={} if calendar is None else {'calendar_geometry':calendar}
    with pytest.raises(ValueError):verify_source_calendar({'schema':'earthship-household-cycle-config/v3'},prepared,
        stage=tmp_path,deployment_sha256='a'*64,guard=lambda:None)

def test_v3_upgrade_replays_current_cache_with_the_exact_proposed_selection(tmp_path,monkeypatch):
    import site_daylight
    from household_native_source_upgrade import verify_source_calendar
    calls=[]
    def project(horizon,now,*,selection_reader):
        assert selection_reader()==(str(tmp_path),'a'*64)
        assert horizon==tmp_path/'sources/openhab/household-solar-horizon.json'
        calls.append(now);return {'automatic_actuation':False}
    monkeypatch.setattr(site_daylight,'read_selected_day',project)
    prepared={'calendar_geometry':{'status':'ready','days':[{'status':'ready'} for _ in range(10)]}}
    verify_source_calendar({'schema':'earthship-household-cycle-config/v3'},prepared,
        stage=tmp_path,deployment_sha256='a'*64,guard=lambda:None)
    assert len(calls)==1

def test_legacy_upgrade_does_not_invent_new_calendar_requirements(tmp_path):
    from household_native_source_upgrade import verify_source_calendar
    assert verify_source_calendar({'schema':'earthship-household-cycle-config/v1'},{},
        stage=tmp_path,deployment_sha256='a'*64,guard=lambda:None) is None
