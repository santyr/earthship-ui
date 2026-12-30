from datetime import timedelta
import pytest
from review_solar_case import totals, clock, observed_proxy, STEP

START = '2026-11-01T00:00:15-06:00'
T = clock(START)


def test_offset_and_fold_conserve_both_kinds():
    rows = [((T + timedelta(minutes=30*i)).isoformat(), 123) for i in range(1, 49)]
    assert totals(START, rows, kind='mean_w') == pytest.approx([.123]*24)
    assert totals(START, rows, kind='kwh') == [246]*24
    # A single native interval straddles the first elapsed hour.
    split = [rows[0], rows[2], *rows[3:]]
    expected = totals(START, split, kind='kwh')
    assert expected[:2] == pytest.approx([184.5, 184.5])
    assert sum(expected) == pytest.approx(47*123)
    with pytest.raises(ValueError):
        totals(START, rows[:-1], kind='kwh')
    with pytest.raises(ValueError):
        totals(START, rows * 2, kind='kwh')
    with pytest.raises(ValueError):
        totals(START, rows, kind='point')


def test_proxy_gap_is_neither_zero_nor_interpolated():
    rows = []
    for i in range(288):
        t = T + (i + .5)*STEP
        r = dict(irradianceWm2=0 if i < 24 else 250,
                 storedAt=t.isoformat(), validUntil=(t+timedelta(minutes=1)).isoformat())
        rows.append((t.isoformat(), r if 12 <= i < 287 else None))
    grid = observed_proxy(rows, T)
    assert grid[0] == dict(points=0, known_kwh_m2=None)
    assert grid[1] == dict(points=12, known_kwh_m2=0)
    assert grid[2]['known_kwh_m2'] == .25
    assert grid[-1]['known_kwh_m2'] == pytest.approx(.25*11/12)
    rows[12][1]['validUntil'] = rows[12][0]
    with pytest.raises(ValueError):
        observed_proxy(rows, T)


def test_glass_is_a_later_reconstruction_linked_to_the_first_issue_only():
    from copy import deepcopy
    from review_solar_case import attach_reconstruction

    base = dict(state='state', issue=START, bundle='baseline')
    rows = [dict(start=(T+timedelta(hours=i)).isoformat(), end=(T+timedelta(hours=i+1)).isoformat(),
                 issue={'air': 71} if i < 24 else None) for i in range(26)]
    case = dict(refs=base, rows=rows)
    old = dict(base, incumbent=True, automatic_actuation=False, measurement=False, confirmation='ok',
               preparation='p', forecast_inputs='inputs', near=dict(raw_id='one'), extended=dict(raw_id='two'))
    hours = [dict(r, totals={'glass_poa': 1.2}, coverage_seconds=3600, gaps=[]) for r in rows[:24]]
    hours[5].update(totals=None, gaps=['unknown'], coverage_seconds=500)
    glass = dict(hours=hours, solar_resource_id='known', reconstruction=True, admitted_heat_kwh_th=None,
                 stored_heat_kwh_th=None)
    new = dict(deepcopy(old), incumbent=False, solar={'near': 'known'}, counts={}, near=dict(old['near'], glass=glass))
    combined = attach_reconstruction(case, old, new)['rows']
    assert not any('exposure' in r for r in rows + combined[24:])
    assert combined[5]['exposure'] is None and combined[0]['exposure']['glass_poa'] == 1.2
    for key, bad in [('state', 'later'), ('bundle', 'different'), ('extended', {'raw_id':'mismatch'}),
                      ('measurement', True)]:
        with pytest.raises(ValueError):
            attach_reconstruction(case, old, dict(new, **{key:bad}))
    hours[0]['start'] = hours[1]['start']
    with pytest.raises(ValueError, match='hour'):
        attach_reconstruction(case, old, new)
