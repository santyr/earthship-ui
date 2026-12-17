from dataclasses import replace
import pytest

from hallway_curves import INITIAL, NativeHallway, WeatherStep, hourly, predict
from test_installed_shade_origin import actions, weather
from test_native_thermal_model import AT, geometry
from thermal_model.installed_shade_origin import _origin_actions, _forecast_forcing


def inputs():
    snapshot = actions(AT)
    context = _origin_actions(snapshot, AT, weather_only=True)
    return _forecast_forcing(weather(AT), AT, AT, context)


def test_action_independence_and_passive_gate():
    snapshot = actions(AT)
    independent = _origin_actions(snapshot, AT, weather_only=True)
    del snapshot['actions']['indoor_shade'], snapshot['actions']['outdoor_shade']
    snapshot['missing_actions'] = ['indoor_shade', 'outdoor_shade']
    assert _origin_actions(snapshot, AT, weather_only=True) == independent
    with pytest.raises(ValueError):
        _origin_actions(snapshot, AT)
    snapshot['actions']['kiva']['state'] = 'on'
    with pytest.raises(ValueError, match='passive'):
        _origin_actions(snapshot, AT, weather_only=True)


def test_exact_hourly_response_and_trace():
    rows = inputs()
    assert len(rows) == 288 and all(type(r) is WeatherStep for r in rows)
    g = geometry(rows)
    model = NativeHallway(INITIAL, g, g.sha256)
    def run(steps):
        return model.rollout(origin_at=AT,air_f=66.,mass_f=65.,forcings=steps).states
    states = run(rows)
    expected = [hourly([(r.outdoor_f, r.radiation_wm2, True) for r in rows[i:i+12]])
                for i in range(0,288,12)]
    assert states[11::12] == tuple(predict(INITIAL,66.,65.,expected))
    changed = (*rows[:11],replace(rows[11],radiation_wm2=500))
    assert run(changed)[:11] == states[:11]
    assert run(changed)[11] != states[11]
    with pytest.raises(ValueError):
        run(rows[1:])
    with pytest.raises(ValueError):
        run((rows[1], *rows[1:]))
    with pytest.raises(ValueError):
        NativeHallway(INITIAL, g, '0'*64)


def test_numeric_and_frozen_replay_agree_without_shades(tmp_path):
    from dataclasses import asdict
    from hashlib import sha256
    from datetime import timedelta
    from hallway_curves import FIT_SCHEMA, RULE
    from household.codec import canonical
    from household.thermal_model import _project_native
    from native_thermal_forecast import _numeric, _canonical
    import json
    from test_installed_shade_origin import native
    from test_native_thermal_forecast import ISSUE, future

    tmp_path.chmod(0o700)
    g = future(ISSUE)
    file = tmp_path/'geometry.json'
    raw = canonical(g.to_dict())
    file.write_bytes(raw)
    file.chmod(0o600)
    current, proof = native(ISSUE)
    snapshot = actions(ISSUE)
    epochs = {k:v['grid'][-1][1]['sensorEpoch'] for k,v in proof['roles'].items()}
    inputs_dict = dict(forecast=weather(ISSUE),current=current,origin_temperatures=proof,
                       action_snapshot=snapshot,native_source_paths={})
    candidate = dict(artifact_sha256='a'*64,runtime_sha256='b'*64,
                     fit=dict(schema=FIT_SCHEMA,coefficients=INITIAL,sensor_epochs=epochs),
                     originals=dict(geometry=dict(path=str(file),sha256=sha256(raw).hexdigest())))
    def evaluate():
        return _numeric(candidate,json.loads(_canonical(inputs_dict)),g,issue=ISSUE,available=ISSUE,
                        published=ISSUE+timedelta(seconds=2),check_budget=lambda:None)
    output = evaluate()
    snapshot['actions']['indoor_shade']['state'] = 'closed'
    assert evaluate() == output
    assert len(output['trajectory']) == 24 and not output['automatic_actuation']
    ctx = output['origin_actions']
    steps = _forecast_forcing(inputs_dict['forecast'], ISSUE, ISSUE, ctx)
    original = dict(issue=ISSUE.isoformat(),schema='earthship-household-prepared-thermal/v2',
                    model_rule=RULE,actions=ctx,forcings=[asdict(step) for step in steps],
                    artifact_sha256='a'*64,runtime_sha256='b'*64,coefficients=INITIAL,
                    geometry=g.to_dict(),geometry_series_sha256=g.sha256,
                    initial={k[:-2]:v for k,v in output['initial'].items()},horizon_hours=24,
                    prepared_sha256='c'*64,original_capture_sha256='d'*64,snapshot={},executing_runtime={})
    projection = _project_native(json.loads(canonical(original)),include_rollout_trace=True)
    assert projection['projection']['output'] == output
    assert len(projection['trace']['states']) == 288


def test_curve_receipt_rejects_mixed_family():
    import hallway_curves as hc
    from native_thermal_live import _configured_model, GOOGLE_LIVE_SCHEMA
    fit = dict(schema=hc.FIT_SCHEMA, model_rule=hc.RULE, solar_feature=hc.solar_feature_contract(),
               automatic_actuation=False, graduated=False, release_authorized=False)
    settings = dict(schema=GOOGLE_LIVE_SCHEMA)
    candidate = dict(schema=hc.CANDIDATE_SCHEMA,fit=fit)
    _configured_model(settings,candidate)
    for damage in (dict(automatic_actuation=True),dict(graduated=True),dict(model_rule='unknown')):
        with pytest.raises(ValueError):
            _configured_model(settings,dict(candidate,fit={**fit,**damage}))


def test_mismatched_training_sources_refused(tmp_path):
    from native_hallway_training import replay
    paths = dict(snapshot=tmp_path/'latest',geometry=tmp_path/'geometry',guard=lambda:None)
    older = dict(snapshot=str(tmp_path/'older'),geometry=str(paths['geometry']))
    with pytest.raises(ValueError,match='detached'):
        replay(dict(sources=[older]),{},**paths)
    with pytest.raises(ValueError,match='bounded'):
        replay(dict(sources=[older]*11),{},**paths)


def test_resealed_history_and_scores_must_reproduce(monkeypatch,tmp_path):
    import native_hallway_training as training
    paths = dict(snapshot=tmp_path/'latest',geometry=tmp_path/'geometry',guard=lambda:None)
    manifest = dict(sources=[dict(snapshot=str(paths['snapshot']),geometry=str(paths['geometry']))],
                    assessed_at='2026-12-13T12:30:00+00:00',grid=[[1,2]])
    fit = dict(coefficients=list(INITIAL),endpoint_count=7654)
    monkeypatch.setattr(training,'collect',lambda *args,**kwargs:(manifest,[]))
    monkeypatch.setattr(training,'describe',lambda *args,**kwargs:fit)
    training.replay(manifest,fit,**paths)
    with pytest.raises(ValueError,match='history differs'):
        training.replay(dict(manifest,grid=[[1,3]]),fit,**paths)
    with pytest.raises(ValueError,match='evidence differs'):
        training.replay(manifest,dict(fit,endpoint_count=7655),**paths)
