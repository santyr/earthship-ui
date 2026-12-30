"""Keep later weather separate from the originally issued hallway forecast."""
from dataclasses import replace
from datetime import timedelta

import pytest

from hallway_curves import INITIAL, NativeHallway, WeatherStep, STEP
from test_native_thermal_model import AT, geometry


def case():
    from hallway_weather_replay import compare_weather
    rows = tuple(WeatherStep(AT+n*STEP, 48., 380.) for n in range(1, 25))
    actual = tuple(WeatherStep(p.at, 41., 85.) for p in rows)
    g = geometry(rows)
    model = NativeHallway(INITIAL, g, g.sha256)
    def simulate(forcing):
        return model.rollout(origin_at=AT, air_f=63., mass_f=61., forcings=forcing).states[11::12]
    args = dict(origin=AT, air_f=63., mass_f=61., issued=rows, measured=actual,
                published=simulate(rows), assessed_at=rows[-1].at+STEP, guard=lambda: None)
    return model, args, compare_weather, simulate


def test_exact_native_replay_four_fixed_weather_combinations():
    model, args, compare, run = case()
    result = compare(model, **args)
    assert result['replay_kind'] == 'retrospective_weather_substitution'
    assert not result['promotion_allowed'] and not result['automatic_actuation']
    assert result['issue'] == AT.isoformat()
    assert result['assessment'] == args['assessed_at'].isoformat()
    assert result['hours'] == 2
    assert result['paths']['issued'] == args['published']
    assert result['paths']['both'] == run(args['measured'])
    for role, change in [('outdoor', dict(outdoor_f=41.)), ('irradiance', dict(radiation_wm2=85.))]:
        steps = tuple(replace(p, **change) for p in args['issued'])
        assert result['paths'][role] == run(steps)
    assert len(set(result['paths'].values())) == 4


@pytest.mark.parametrize('fault', ['early', 'grid', 'lost', 'hour', 'gap', 'nan', 'boolean',
                                    'labels', 'different', 'altered', 'no_time_zone'])
def test_unsupported_weather_never_silently_fills_a_step(fault):
    model, args, compare, _ = case()
    seen = args['measured']
    a, b = args['published']
    if fault == 'early':
        args['assessed_at'] = seen[-1].at - timedelta(microseconds=1)
    elif fault == 'grid':
        args['measured'] = tuple(replace(r, at=r.at - timedelta(seconds=15)) for r in seen)
    elif fault == 'lost':
        args['measured'] = seen[1:]
    elif fault == 'hour':
        args.update(issued=args['issued'][:-1], measured=seen[:-1])
    elif fault in ('gap', 'nan', 'boolean'):
        bad = {'gap': None, 'nan': float('nan'), 'boolean': True}[fault]
        args['measured'] = (replace(seen[0], radiation_wm2=bad), *seen[1:])
    elif fault == 'labels':
        args['published'] = (a,)
    elif fault == 'different':
        args['published'] = ((a[0], a[1]+1e-9), b)
    elif fault == 'altered':
        args['issued'] = (replace(args['issued'][0], outdoor_f=60.), *args['issued'][1:])
    else:
        args['assessed_at'] = seen[-1].at.replace(tzinfo=None)
    with pytest.raises(ValueError):
        compare(model, **args)


def test_later_conditions_do_not_change_earlier_intervals():
    model, args, compare, _ = case()
    a = compare(model, **args)
    args['measured'] = (*args['measured'][:-1], replace(args['measured'][-1], outdoor_f=70.))
    b = compare(model, **args)
    assert a['paths']['issued'] == b['paths']['issued']
    assert a['paths']['both'][0] == b['paths']['both'][0]
    assert a['paths']['both'][1] != b['paths']['both'][1]


def test_no_work_on_refusal():
    model, args, compare, _ = case()
    def refuse():
        raise TimeoutError
    args['guard'] = refuse
    with pytest.raises(TimeoutError):
        compare(model, **args)
