"""Current compatible history must not renew worker lifetime or lose new I/O fixes."""
from pathlib import Path
import pytest
from test_native_serving_score_driver import fixture


def compatible_fixture(tmp_path,monkeypatch,helper='a'*64,changed_source=None):
    import household_cycle_deploy as deploy,native_model_serving_receipt as admission
    coordinator,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,1)
    history={'stage':str(tmp_path/'historical'),'deployment_sha256':'b'*64};dispatch['historical']=[history]
    monkeypatch.setattr(coordinator,'native_score_selection',lambda *_:history)
    original=deploy.verify_stage
    def verify(actual,*,expected_deployment_sha256=None):
        if actual==Path(history['stage']):
            assert expected_deployment_sha256==history['deployment_sha256']
            manifest=original(stage,expected_deployment_sha256='a'*64)['source_manifest']
            if changed_source is not None:manifest['openhab/scripts/'+changed_source]='e'*64
            return {'source_manifest':manifest,'schema':'earthship-household-cycle-deployment/v3','runtime_sha256':'a'*64,'model_verification':{'helper':{'sha256':helper}}}
        return original(actual,expected_deployment_sha256=expected_deployment_sha256)
    monkeypatch.setattr(deploy,'verify_stage',verify)
    owned=admission.load_serving_selection;archived=object()
    def selected(actual,*,expected_deployment_sha256,assessed_at,guard):
        if actual==Path(history['stage']):assert expected_deployment_sha256=='b'*64;guard();return archived
        return owned(actual,expected_deployment_sha256=expected_deployment_sha256,assessed_at=assessed_at,guard=guard)
    monkeypatch.setattr(admission,'load_serving_selection',selected)
    return coordinator,config,stage,calls,model,now,history,archived


def test_same_runtime_and_helper_use_current_worker_with_owned_history(tmp_path,monkeypatch):
    c,config,stage,calls,model,now,history,archived=compatible_fixture(tmp_path,monkeypatch)
    monkeypatch.setattr(c,'execute_retained_native_score',lambda *_,**kw:pytest.fail('compatible history restarted the old worker'))
    def score(settings,*,guard,clock,queue,serving_model,historical_selections):
        assert serving_model is model and historical_selections==(archived,);guard();return {'status':'waiting'}
    monkeypatch.setattr(c,'score_with_report',score)
    assert c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100)['status']=='waiting'


def test_changed_helper_keeps_exact_retained_worker(tmp_path,monkeypatch):
    c,config,stage,calls,model,now,history,archived=compatible_fixture(tmp_path,monkeypatch,helper='c'*64)
    seen=[];monkeypatch.setattr(c,'execute_retained_native_score',lambda selected,**kw:seen.append(selected) or {'status':'waiting'})
    monkeypatch.setattr(c,'score_with_report',lambda *_a,**_k:pytest.fail('incompatible helper loaded into current worker'))
    assert c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100)['status']=='waiting'
    assert seen==[history] and 'locked' not in calls


def test_stage_verification_counts_toward_bounded_worker_lifetime(tmp_path,monkeypatch):
    import household_cycle_deploy as deploy
    c,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,1)
    ticks=[100.];verify=deploy.verify_stage
    def expensive(*args,**kwargs):
        result=verify(*args,**kwargs);ticks[0]+=121.;return result
    monkeypatch.setattr(deploy,'verify_stage',expensive)
    monkeypatch.setattr(c,'score_with_report',lambda *_a,**_k:{'status':'waiting'})
    with pytest.raises(ValueError,match='score'):
        c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:ticks[0])
    assert 'read_model' not in calls and 'locked' not in calls


@pytest.mark.parametrize('changed_source',['weather_learning/provider.py','thermal_model/installed_shade_origin.py'])
def test_changed_conditioning_source_keeps_exact_retained_worker(tmp_path,monkeypatch,changed_source):
    c,config,stage,calls,model,now,history,archived=compatible_fixture(tmp_path,monkeypatch,changed_source=changed_source)
    seen=[]
    monkeypatch.setattr(c,'execute_retained_native_score',lambda selected,**kw:seen.append(selected) or {'status':'waiting'})
    monkeypatch.setattr(c,'score_with_report',lambda *_a,**_k:pytest.fail('different original weather runtime entered current worker'))
    assert c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100)['status']=='waiting'
    assert seen==[history] and 'locked' not in calls


def test_conditioning_compatibility_covers_both_declared_context_runtimes():
    import household_forecast_score as c
    from thermal_weather_source import conditioning_runtime,production_conditioning_runtime
    assert set(c.SCORE_CONDITIONING_SOURCES)==set(conditioning_runtime())|set(production_conditioning_runtime())


def test_missing_conditioning_coverage_cannot_share_execution():
    import household_forecast_score as c
    row={'runtime_sha256':'a'*64,'model_verification':{'helper':{'sha256':'b'*64}}}
    assert c.compatible_score_sources(row,row) is False


def test_current_slot_excludes_history_with_different_weather_runtime(tmp_path,monkeypatch):
    import household_forecast_score as c,household_cycle_deploy as deploy
    c,config,stage,calls,model,now,history,archived=compatible_fixture(tmp_path,monkeypatch,changed_source='weather_learning/provider.py')
    monkeypatch.setattr(c,'native_score_selection',lambda *_:'current')
    monkeypatch.setattr(c,'execute_retained_native_score',lambda *_a,**_k:pytest.fail('current slot dispatched history'))
    def score(settings,*,guard,clock,queue,serving_model,historical_selections):
        assert historical_selections==();guard();return {'status':'waiting'}
    monkeypatch.setattr(c,'score_with_report',score)
    assert c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100)['status']=='waiting'
