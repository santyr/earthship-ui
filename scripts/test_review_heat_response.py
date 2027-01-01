from datetime import datetime, timedelta, timezone

import pytest

from review_heat_response import (
    CONFIG, STEP, FORMAT, HOUR, DAY, CONTRASTS, heat, hourly, loads, identity, specification,
    observations, requirements, scheduled, readings, scoring,
)
from thermal_model.heat_balance import Plant, Wall
from thermal_model.heat_identification import Estimate

A = datetime(2026,12,16,19,tzinfo=timezone.utc)


def fixture():
    glass = specification(loads((CONFIG/'household-glazing.json').read_bytes()),
                          loads((CONFIG/'shade-observation-inventory.json').read_bytes()))
    grid = [[(A+i*STEP).isoformat(), 68., 64., 50., 400., 32., 165.] for i in range(24)]
    summary = dict(dataset='day', grid=identity([[*r[:5],True] for r in grid]),start=A.isoformat(),
                   end=(A+2*HOUR).isoformat(), assessed_at=(A+3*HOUR).isoformat(), blocks=2)
    def part(i):
        rows = grid[12*i:12*(i+1)]
        return dict(schema='earthship-private-thermal-grid/v1', dataset='day',site='home',part=i,epochs={},
                    columns=FORMAT, start=rows[0][0], end=(A+(i+1)*HOUR).isoformat(),
                    available_at=(A+(i+2)*HOUR).isoformat(), grid=rows, grid_digest=identity(rows),
                    automatic_actuation=False)
    return glass, [part(0),part(1)], summary


def test_endpoints_use_later_clock_and_exposure_is_not_a_temperature():
    glass, seq, meta = fixture()
    grid = observations(seq,meta,lambda:None)
    rows, gaps = hourly(grid,glass,lambda:None)
    assert gaps == {A+HOUR:'missing_end'}
    r = rows[A]
    assert r.sample.available_at == A+3*HOUR and r.sample.air == 20
    assert r.horizontal_kw == pytest.approx(glass.area_m2*.76*.4)
    assert r.incident_kw > r.sample.heat > r.horizontal_kw
    assert r.sample.heat == pytest.approx(r.beam_kw+r.diffuse_kw+r.reflected_kw)
    grid[A+2*STEP][1][4] = None
    assert heat(grid,A,glass) == (None,'ten_or_eleven')
    with pytest.raises(ValueError):
        observations(seq,meta,lambda:None)
    seq[0]['grid_digest'] = identity(seq[0]['grid'])
    with pytest.raises(ValueError):
        observations(seq,meta,lambda:None)


def test_no_post_origin_update_or_future_fit():
    glass, seq, meta = fixture()
    grid = observations(seq,meta,lambda:None)
    row, _ = heat(grid,A,glass)
    model = Estimate(Plant(1.,10.,.1,.1,.1,.1), .2, Wall(0.,0.), {})
    models = {k:(model,None) for k in CONTRASTS}
    result = readings([row],models)
    grid[A+HOUR][1][1] = 90.
    altered, _ = heat(grid,A,glass)
    other = readings([altered],models)
    assert result['observation'] != other['observation']
    assert all(result[k] == other[k] for k in result if k != 'observation')
    assert scoring(other['glass'],other['observation'],A)['first_day'] is None
    assert requirements(A-42*DAY,A+DAY,seq,{A:row}) is None
    assert requirements(A-42*DAY,A+DAY+HOUR,seq,{A:row}) == (A+HOUR,[row])


def test_rolling_and_calendar_clocks_differ():
    start = datetime(2026,10,31,tzinfo=timezone.utc)
    points = list(scheduled(start,start+3*DAY))
    assert points[1]-points[0] == timedelta(hours=25)
    assert points[2]-points[1] == DAY


def test_integrals_require_complete_drivers_and_endpoints_but_no_interior_wall():
    glass, seq, meta = fixture()
    fully_observed = observations(seq, meta, lambda:None)
    expected, _ = heat(fully_observed, A, glass)
    for part in seq:
        part['channels'] = dict(schema='earthship-channel-evidence/v1', exclusions=[], digest=identity([]))
    at = (A+STEP).isoformat()
    seq[0]['grid'][1][1:5] = [None]*4
    seq[0]['grid_digest'] = identity(seq[0]['grid'])
    meta['grid'] = identity([[*r[:5],True] for p in seq for r in p['grid']])
    channel = seq[0]['channels']
    values = [68., None, 50., 400.]
    channel['exclusions'] = [[at, values, ['mass']]]
    channel['digest'] = identity(channel['exclusions'])
    grid = observations(seq, meta, lambda:None)
    assert heat(grid, A, glass)[0] is None
    assert heat(grid, A, glass, separate=True) == (expected, None)
    assert grid[A+STEP][1][2] is None and seq[0]['grid'][1][1:5] == [None]*4
    grid[A+HOUR][1][2] = None
    assert heat(grid, A, glass, separate=True)[0] is None
    grid[A+HOUR][1][2] = 64.
    grid[A+STEP][1][3] = None
    assert heat(grid, A, glass, separate=True)[0] is None
    values[1] = 64.
    channel['digest'] = identity(channel['exclusions'])
    with pytest.raises(ValueError, match='rejected channel'):
        observations(seq, meta, lambda:None)
