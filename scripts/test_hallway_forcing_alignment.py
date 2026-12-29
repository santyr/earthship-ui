from datetime import datetime, timedelta, timezone
import pytest
from hallway_curves import INITIAL, STEP, HOUR, windows
from hallway_forcing_alignment import compare

T = datetime(2026, 12, 25, 13, tzinfo=timezone.utc)


def grid():
    return {T+i*STEP: (70, 69, 30+i, 120 if i == 12 else 0, i == 12) for i in range(13)}


def test_one_step_shift_keeps_temperature_endpoints_and_matches_native_training():
    data = grid()
    report = compare(data, INITIAL, start=T, end=T+HOUR)
    row, = report['hours']
    assert tuple(row['start'][k] for k in ('outdoor_f','solar_kw_m2','lit_fraction')) == windows(data)[0][2][0]
    assert row['end']['solar_kw_m2'] == .01
    assert row['end']['lit_fraction'] == pytest.approx(1/12)
    assert row['end']['outdoor_f'] - row['start']['outdoor_f'] == 1
    assert row['end']['air_error_f'] - row['start']['air_error_f'] == pytest.approx(.12)
    assert not report['automatic_actuation'] and not report['promotion_allowed']


@pytest.mark.parametrize('index', [0, 6, 12])
def test_missing_forcing_excludes_both_even_if_hourly_kernel_tolerates_it(index):
    data = grid()
    del data[T+index*STEP]
    report = compare(data, INITIAL, start=T, end=T+HOUR)
    assert report['matched'] == 0
    assert report['mae_f'] == {'start': None, 'end': None}


def test_missing_temperature_endpoint_and_invalid_windows():
    data = grid()
    data[T+HOUR] = (None, 69, 42, 120, True)
    row, = compare(data, INITIAL, start=T, end=T+HOUR)['hours']
    assert row['excluded'] == 'missing_temperature_endpoint'
    for end in (T, T+STEP, T+timedelta(days=71)):
        with pytest.raises(ValueError):
            compare(data, INITIAL, start=T, end=end)


def test_end_window_matches_native_forecast_rollout():
    from hallway_curves import NativeHallway, WeatherStep
    from test_native_thermal_model import AT, geometry

    table = {AT+i*STEP: (70, 69, 30+i, i*10, True) for i in range(13)}
    forcings = tuple(WeatherStep(t, r[2], r[3]) for t, r in table.items() if t > AT)
    series = geometry(forcings)
    model = NativeHallway(INITIAL, series, series.sha256)
    path = model.rollout(origin_at=AT, air_f=70, mass_f=69, forcings=forcings)
    row, = compare(table, INITIAL, start=AT, end=AT+HOUR)['hours']
    assert row['end']['air_error_f'] == path.states[-1][0] - 70
    assert row['end']['air_error_f'] != row['start']['air_error_f']
