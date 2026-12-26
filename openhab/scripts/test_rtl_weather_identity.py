"""Run only the relay main AST with fake subprocess/output, never actual RF/HTTP."""
import ast
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).with_name('rtl_weather.py')


def relay(packet, observer=None, following=None, *, counts=None, allowed=True, success=True):
    tree = ast.parse(SOURCE.read_text())
    main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'main')
    normalize = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                     and node.name == 'normalize_wh65b_packet')
    station = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'WH65B_STATION_ID' for target in node.targets))
    sent = []; calls = []
    def popen(*args, **kwargs):
        calls.append(args)
        if len(calls) > 1: raise FileNotFoundError('fixture stops relay loop')
        return SimpleNamespace(stdout=[json.dumps(p) for p in [packet,*(following or [])]], poll=lambda: 0)
    namespace = {
        'subprocess': SimpleNamespace(Popen=popen, PIPE=-1, STDOUT=-2),
        'json': json, 'math': math, 'time': SimpleNamespace(sleep=lambda _: None, time=lambda: 0),
        'logging': SimpleNamespace(**{name: lambda *a, **kw: None for name in ['info', 'warning', 'error', 'exception']}),
        'WH65B_STATION_ID': ast.literal_eval(station),
        'RelayCounts': lambda: counts or SimpleNamespace(observe=lambda *a: None),
        '_should_send': lambda *a: allowed,
        'send_data_to_flask': lambda payload: sent.append(payload.copy()) or success,
        '_log_wh32b_id': lambda _: None,
        # The separately deployed project observer must never perform DB I/O
        # in this AST-only household forwarding fixture.
        '_lg_record_packet': observer,
    }
    helpers = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in {'packet_payload', 'decode_packet', '_finite_field', '_unique_object', '_reject_constant'}]
    exec(compile(ast.Module(body=[normalize, *helpers, main], type_ignores=[]), str(SOURCE), 'exec'), namespace)
    namespace['main']()
    assert len(calls) == 2
    return sent


def packet(model, sensor_id):
    wh24 = model == 'Fineoffset-WH24'
    return {'model': model, 'id': sensor_id, 'temperature_C': 20, 'humidity': 45,
            'wind_dir_deg': 180, 'wind_avg_m_s': 2.8 if wh24 else 1.275,
            'wind_max_m_s': 2.24 if wh24 else 1.02,
            'rain_mm': 10275 * (0.3 if wh24 else 0.254),
            'light_lux': 12670, 'uvi': 1}


def test_bedroom_decoder_preserves_identity_channel_and_temperature():
    result = relay({'model': 'AmbientWeather-WH31E', 'id': 223, 'channel': 2,
                    'temperature_C': 21.9, 'humidity': 54, 'battery_ok': 1})
    assert result == [{'model': 'AmbientWeather-WH31E', 'id': 223, 'channel': 2,
                       'tempinf': 71.42, 'humidityin': 54.0, 'battery_ok': 1}]


def test_radio_decode_time_and_raw_lux_are_forwarded_without_changing_legacy_watts():
    value = packet('Fineoffset-WH65B', 206)
    value['time'] = '2026-10-01 12:00:00'
    sent = relay(value)[0]
    assert sent['light_lux'] == 12670
    assert sent['radio_decode_utc'] == '2026-10-01 12:00:00'
    assert sent['solarradiation'] == 100


@pytest.mark.parametrize('model', ['Fineoffset-WH65B', 'Fineoffset-WH24'])
def test_both_decoder_labels_forward_same_wh65b_tip_and_wind_values(model):
    assert relay(packet(model, 206)) == [{'model': model, 'id': 206, 'tempf': 68.0, 'humidity': 45.0,
        'winddir': 180, 'windspeedmph': 2.85, 'windgustmph': 2.28,
        'totalrainin': 10275 * 0.254 * 0.03937,
        'solarradiation': 100.0, 'solarproxywm2_v2': 100.0, 'uv': 1.0, 'light_lux': 12670}]


@pytest.mark.parametrize('sensor_id', [207, None, '206'])
def test_foreign_missing_or_wrong_type_outdoor_identity_remains_filtered(sensor_id):
    assert relay(packet('Fineoffset-WH65B', sensor_id)) == []


def test_optional_observer_failure_does_not_interrupt_household_forwarding():
    seen = []
    def failing_observer(_path, raw, station):
        seen.append((raw['id'], station))
        raise RuntimeError('offline observer failure')
    sent = relay(packet('Fineoffset-WH65B', 206), observer=failing_observer)
    assert seen == [(206, 206)]
    assert len(sent) == 1 and sent[0]['id'] == 206 and sent[0]['tempf'] == 68


@pytest.mark.parametrize('field,value,expected_count',[('model',[],1),('temperature_C',10**399,2)])
def test_malformed_field_does_not_restart_radio_before_next_valid_frame(field,value,expected_count):
    bad=packet('Fineoffset-WH65B',206);bad[field]=value
    sent=relay(bad,following=[packet('Fineoffset-WH65B',206)])
    assert len(sent)==expected_count and sent[-1]['tempf']==68.


@pytest.mark.parametrize('rain_mm', [10, -1, float('nan'), float('inf')])
def test_ambiguous_or_nonfinite_rain_count_is_not_forwarded(rain_mm):
    value = packet('Fineoffset-WH24', 206)
    value['rain_mm'] = rain_mm
    sent = relay(value)
    if not math.isfinite(rain_mm):
        assert sent == []  # Non-standard JSON invalidates the whole decoder record.
    else:
        assert len(sent) == 1 and sent[0]['tempf'] == 68 and 'totalrainin' not in sent[0]


@pytest.mark.parametrize('tips', [0, 1, 10275, 65535])
def test_decoder_label_normalization_matches_at_tip_counter_edges(tips):
    outputs = []
    for model, millimeters_per_tip in (('Fineoffset-WH65B', 0.254),
                                       ('Fineoffset-WH24', 0.3)):
        value = packet(model, 206)
        value['rain_mm'] = tips * millimeters_per_tip
        outputs.append(relay(value)[0])
    assert outputs[0]['totalrainin'] == outputs[1]['totalrainin']
    assert outputs[0]['totalrainin'] == tips * 0.254 * 0.03937
    assert outputs[0]['windspeedmph'] == outputs[1]['windspeedmph']
    assert outputs[0]['windgustmph'] == outputs[1]['windgustmph']


def counter_log():
    messages = []
    scope = {'logging': SimpleNamespace(info=lambda fmt, *args: messages.append(fmt % args))}
    cls = next(n for n in ast.parse(SOURCE.read_text()).body
               if isinstance(n, ast.ClassDef) and n.name == 'RelayCounts')
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope['RelayCounts'](), messages


def test_wh31e_clock_frames_never_refresh_temperature_or_log_payloads():
    counts, messages = counter_log()
    clock = dict(model='AmbientWeather-WH31E', id=193, radio_clock='private-time', data='private-data')
    assert not relay(clock, counts=counts)
    relay(dict(clock, id=999), counts=counts)
    relay(dict(clock, id=223, temperature_C=200), counts=counts)
    relay(dict(clock, id=223, humidity=80), counts=counts)
    relay(dict(clock, temperature_C=22), counts=counts)
    counts.observe(300, {}, False, False, False)
    counts.observe(600, {}, False, False, False)
    assert [s for s in messages if s.startswith('WH31E_missing')] == [
        'WH31E_missing window_start=0 fields=clock_only,temp_rejected,other id193=[1, 0, 0] id223=[0, 1, 1]'
    ]
    assert 'private' not in str(messages)


def test_counts_distinguish_decode_temperature_send_and_response():
    counts, messages = counter_log()
    wh = packet('AmbientWeather-WH31E', 193)
    relay(wh, counts=counts)
    relay(wh, allowed=False, counts=counts)
    relay(wh, success=False, counts=counts)
    relay(dict(wh, id=223, temperature_C=200), counts=counts)
    relay(dict(wh, id=999), counts=counts)
    relay(dict(wh, id=193.0), counts=counts)
    indoor = packet("Fineoffset-WH32B", 235)
    relay(indoor, counts=counts)
    relay(indoor, success=False, counts=counts)
    relay(indoor, allowed=False, counts=counts)
    relay(dict(indoor, temperature_C=200), counts=counts)
    relay(dict(indoor, id=193), counts=counts)
    relay(dict(indoor, id=235.0), counts=counts)
    relay(dict(wh, id=235), counts=counts)
    assert not messages
    counts.observe(300, {}, False, False, False)
    counts.observe(600, {}, False, False, False)
    assert messages == [
        'WH31E window_start=0 fields=decoded,temp,attempt,http_ok id193=[3, 3, 2, 1] id223=[1, 0, 1, 1]',
        "WH32B window_start=0 fields=decoded,temp,attempt,http_ok id235=[4, 3, 3, 2]",
        'WH31E_missing window_start=0 fields=clock_only,temp_rejected,other id193=[0, 0, 0] id223=[0, 1, 0]',
        'WH31E window_start=300 fields=decoded,temp,attempt,http_ok id193=[0, 0, 0, 0] id223=[0, 0, 0, 0]',
        "WH32B window_start=300 fields=decoded,temp,attempt,http_ok id235=[0, 0, 0, 0]",
    ]


def test_counter_failure_cannot_interrupt_forwarding():
    wh = packet('AmbientWeather-WH31E', 193)
    def broken(*args):
        raise RuntimeError
    assert relay(wh, following=[wh], counts=SimpleNamespace(observe=broken)) == relay(wh, following=[wh])
