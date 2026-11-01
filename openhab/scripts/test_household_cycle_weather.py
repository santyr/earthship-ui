"""Existing-selector ownership and immutable context reuse, with no acquisition."""
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from types import SimpleNamespace
import pytest
from household.codec import canonical,identity
import household.cycle_weather as module
from weather_learning.production_worker import FIELDS_V2,RELEASE_FIELDS_V2,GATES

NOW=datetime(2026,10,31,12,tzinfo=timezone.utc)


@pytest.fixture
def selected_config(tmp_path,monkeypatch):
    runtime={'original_numeric_source':'a'*64};monkeypatch.setattr(module,'runtime_manifest',lambda:dict(runtime))
    def write(name,value):
        path=tmp_path/name;path.write_bytes(canonical(value));path.chmod(0o600);return path
    gate=write('gate',{'synthetic_gate':True})
    profile=write('profile',dict(schema='earthship-selected-weather-production-profile/v1',archive=str(tmp_path/'archive'),site=dict(latitude=0.,longitude=0.,timezone='UTC')))
    release={k:None for k in RELEASE_FIELDS_V2}
    release.update(schema='earthship-weather-reviewed-release/v2',selected_profile_sha256=sha256(profile.read_bytes()).hexdigest(),code_revision='b'*40,
        runtime_sha256=identity(runtime),provider='weathernext3',automatic_actuation=False,decision='APPROVED_FOR_CUTOVER',reviewed_at=NOW.isoformat(),
        deployment_mode='direct_production_replacement',forecast_detail_version=3,site=dict(latitude=0.,longitude=0.,timezone='UTC'),
        gates={name:dict(status='PASS',evidence_path=str(gate),sha256=sha256(gate.read_bytes()).hexdigest()) for name in GATES})
    release_path=write('release',release);config={k:None for k in FIELDS_V2}
    config.update(schema='earthship-weather-production-config/v2',runtime_manifest=runtime,release_path=str(release_path),
        release_sha256=sha256(release_path.read_bytes()).hexdigest(),selected_profile_path=str(profile),selected_profile_sha256=release['selected_profile_sha256'],
        code_revision='b'*40,archive=str(tmp_path/'archive'))
    config_path=write('config',config);calls=[]
    monkeypatch.setattr(module.Archive,'open_readonly',lambda path:SimpleNamespace(root=path))
    class Owner:
        policy={'synthetic_policy':True}
        site=SimpleNamespace(latitude=0.,longitude=0.,timezone='UTC')
        def verify(self,product=None):calls.append(('verify',product))
        def capture_contexts(self,**kw):raise AssertionError('second sensor acquisition forbidden')
        def prepare(self,decision,provider,*,origin_contexts):
            calls.append(('prepare',decision,provider,origin_contexts));return SimpleNamespace(to_dict=lambda:{'fixture_product':True})
    def factory(path,**kwargs):calls.append(('factory',path,kwargs));return Owner()
    monkeypatch.setattr(module,'from_profile',factory)
    return config_path,profile,gate,calls


def test_existing_config_selects_one_profile_and_changed_gate_or_config_is_refused(selected_config):
    path,profile,gate,calls=selected_config
    owner=module.CycleWeather(path,guard=lambda:None,clock=lambda:NOW)
    factory=next(c for c in calls if c[0]=='factory')
    assert factory[1]==str(profile) and factory[2]['expected_sha256']==sha256(profile.read_bytes()).hexdigest()
    gate.write_bytes(b'changed')
    with pytest.raises(ValueError,match='gate'):owner.verify()


def test_native_origin_and_existing_context_are_reused_with_public_revision_binding(selected_config,monkeypatch):
    path,_,_,calls=selected_config;native={'origin':NOW.isoformat(),'site':dict(latitude=0.,longitude=0.,timezone='UTC')};provider=SimpleNamespace(to_dict=lambda:{'fixture_provider':True});temperature=object()
    monkeypatch.setattr(module,'PreparedWeatherContext',lambda raw:SimpleNamespace(original_capture={'inputs':{'forecast':native}}))
    def forecast(archive,*,native_forecast):assert native_forecast is native;return provider
    monkeypatch.setattr(module,'load_selected_publication_forecast',forecast)
    monkeypatch.setattr(module,'origin_contexts_from_weather',lambda weather:({'temperature':temperature},(NOW-timedelta(seconds=1)).isoformat()))
    revisions=[]
    def snapshot(doc,*,known_at,code_revision):
        revisions.append(code_revision);return SimpleNamespace(to_dict=lambda:{'snapshot_id':'c'*64})
    monkeypatch.setattr(module,'snapshot_from_legacy',snapshot)
    def view(**kw):
        assert kw['compact_lineage'] and kw['native_forecast'] is native and kw['provider'] is provider
        assert kw['input_snapshot_id']=='c'*64 and kw['production_available_by']==(NOW-timedelta(seconds=1)).isoformat()
        return {'weather_id':'d'*64,'input_snapshot_id':'c'*64}
    monkeypatch.setattr(module,'build_weather_view',view)
    owner=module.CycleWeather(path,guard=lambda:None,clock=lambda:NOW)
    record={'receipt_sha256':'e'*64,'inputs':{'snapshot':{'snapshot_id':'f'*64,'weather_context_sha256':'1'*64,'as_of':NOW.isoformat()},
        'source_contexts':{'f'*64:{'weather_inputs':{'weather_sha256':'1'*64}}}}}
    result,evidence=owner.prepare(record,producer_revision='2'*40)
    prepared=[c for c in calls if c[0]=='prepare'];assert len(prepared)==1
    assert prepared[0][1]==NOW and prepared[0][2] is provider and prepared[0][3]['temperature'] is temperature
    assert revisions==['2'*40] and result['weather_id']==evidence['weather_id']
    assert evidence['configuration_sha256s'][str(path)]==sha256(path.read_bytes()).hexdigest()
    assert evidence['production_available_by']==(NOW-timedelta(seconds=1)).isoformat()
    assert not evidence['automatic_actuation']


def test_runtime_mismatch_is_not_a_reason_to_select_another_profile(selected_config,monkeypatch):
    path,_,_,calls=selected_config
    monkeypatch.setattr(module,'runtime_manifest',lambda:{'different_source':'f'*64})
    with pytest.raises(ValueError,match='runtime'):module.CycleWeather(path,guard=lambda:None,clock=lambda:NOW)
    assert not any(c[0]=='factory' for c in calls)


def test_native_site_mismatch_is_refused_before_weather_inference(selected_config,monkeypatch):
    path,_,_,calls=selected_config
    monkeypatch.setattr(module,'PreparedWeatherContext',lambda raw:SimpleNamespace(original_capture={'inputs':{'forecast':{'site':dict(latitude=1.,longitude=0.,timezone='UTC')}}}))
    owner=module.CycleWeather(path,guard=lambda:None,clock=lambda:NOW)
    record={'inputs':{'snapshot':{'snapshot_id':'f'*64,'weather_context_sha256':'1'*64},'source_contexts':{'f'*64:{'weather_inputs':{'weather_sha256':'1'*64}}}}}
    with pytest.raises(ValueError,match='site'):owner.prepare(record,producer_revision='2'*40)
    assert not any(c[0]=='prepare' for c in calls)
