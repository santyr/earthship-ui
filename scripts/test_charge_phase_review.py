from datetime import datetime, timedelta, timezone
import pytest
from charge_phase_review import review

T = datetime(2026, 12, 23, 19, tzinfo=timezone.utc)
END = T + timedelta(minutes=5)
ROW = dict(start=T.isoformat(), soc=[100]*3, charge_kwh=.12, discharge_kwh=.02,
           battery_seconds=300, light=None)
EVENTS = [(T, 770), (END, 769)]


def test_absorption_can_charge_at_reported_full():
    r, = review([ROW], EVENTS, END.isoformat())
    assert (r['band'], r['phase']) == ('reported_full', 'absorption')
    assert r['median_net_w'] == pytest.approx(1200)
    assert r['discharge_kwh'] == .02
    assert r['median_light'] is None and r['light_count'] == 0


def test_boundaries_and_unknown():
    crossing = [EVENTS[0], (T+timedelta(seconds=7), 769)]
    r, = review([ROW], crossing, END.isoformat())
    assert r['phase'] == 'transition'
    r, = review([ROW], [EVENTS[0], (END+timedelta(seconds=1), 769)], END.isoformat())
    assert r['phase'] == 'unknown'


def test_mixed_charge_and_missing_light():
    second = dict(ROW, start=END.isoformat(), light=0, soc=[90,91,92])
    r, s = review([ROW, second], [], (END+timedelta(minutes=5)).isoformat())
    assert r['band'] == 'crossing_90' and r['median_light'] == 0
    assert s['band'] == 'reported_full'
    assert r['charge_kwh'] + s['charge_kwh'] == .24


@pytest.mark.parametrize('update', [dict(soc=[100,None,100]),dict(battery_seconds=284),
    dict(charge_kwh=float('nan')),dict(discharge_kwh=-1),dict(light=True)])
def test_invalid(update):
    with pytest.raises(ValueError):
        review([dict(ROW, **update)], EVENTS, END.isoformat())


def test_duplicates():
    with pytest.raises(ValueError):
        review([ROW, ROW], EVENTS, END.isoformat())


def test_retrospective_sequence_keeps_exit_pending_out_of_absorption():
    from charge_phase_review import stage_returns
    codes = [(T+timedelta(seconds=s), c) for s,c in [(0,769),(10,770),(70,786),(75,773)]]
    labels = [(t+timedelta(milliseconds=31), label) for (t,_),label in zip(
        codes, ['Bulk','Absorption','Absorption Exit Pending','Float'])]
    row, = stage_returns(codes, labels)
    assert row['absorption_end'] == codes[2][0].isoformat()
    assert row['pending_seconds'] == 5
    assert row['float_at'] == codes[3][0].isoformat()
    assert row['max_skew_ms'] == 31


def test_incomplete_stage_sequence_never_assumes_float():
    from charge_phase_review import stage_returns
    assert stage_returns([(T,769),(END,770)], [(T,'Bulk'),(END,'Absorption')]) == []


def test_mismatched_or_unsynchronized_charger_history_refused():
    from charge_phase_review import stage_returns
    with pytest.raises(ValueError):
        stage_returns([(T,770)], [(T,'Float')])
    with pytest.raises(ValueError):
        stage_returns([(T,769),(END,770)], [(END,'Bulk'),(END+timedelta(seconds=1),'Absorption')])
    with pytest.raises(ValueError):
        stage_returns([(T,769)], [])


def hour(t=T, **changes):
    return dict(start=t.isoformat(), meter='a'*64, policy='b'*64, model='c'*64,
                score=f'{int(t.timestamp()):064x}', bins=[
                    dict(start=(t+timedelta(minutes=5*i)).isoformat(), soc=[100]*3,
                         covered=300, battery_w=None, phase='unknown', solar=None)
                    for i in range(12)]) | changes


def test_phase_pairs_prefer_closest_light_without_reuse():
    from charge_phase_review import matched_full_charge
    h = hour()
    for i, (phase, solar, watts) in enumerate([
            ('float', 200, 0), ('absorption', 200, 900), ('absorption', 225, 500),
            ('float', 224, -50), ('float', 175, -10)]):
        h['bins'][i].update(phase=phase, solar=solar, battery_w=watts)
    result = matched_full_charge([h], through=(T+timedelta(hours=1)).isoformat())
    day, = result['days']
    assert day['pairs'] == [[h['bins'][i]['start'], h['bins'][j]['start']] for i,j in [(2,3),(1,4)]]
    assert day['battery'] == [700, -30]
    assert result['automatic_actuation'] is result['promotion_allowed'] is False


@pytest.mark.parametrize('change', [dict(covered=284), dict(solar=99), dict(solar=126),
    dict(battery_w=None), dict(soc=[100,99,100]), dict(phase='transition')])
def test_missing_or_unmatched_phase_has_no_estimate(change):
    from charge_phase_review import matched_full_charge
    h = hour()
    h['bins'][0].update(phase='absorption', solar=100, battery_w=900)
    h['bins'][1].update(phase='float', solar=100, battery_w=0)
    h['bins'][1].update(change)
    day, = matched_full_charge([h], through=(T+timedelta(hours=1)).isoformat())['days']
    assert day['pairs'] == [] and day['battery'] is None


@pytest.mark.parametrize('change', [dict(meter='f'*64), dict(model='f'*64),
    dict(policy='f'*64), dict(score=hour()['score'])])
def test_phase_pairs_require_common_cohort_and_distinct_scores(change):
    from charge_phase_review import matched_full_charge
    with pytest.raises(ValueError):
        matched_full_charge([hour(), hour(T+timedelta(hours=1), **change)],
                            through=(T+timedelta(hours=2)).isoformat())


def test_phase_pairs_do_not_cross_denver_midnight():
    from charge_phase_review import matched_full_charge
    midnight = T.replace(hour=7)
    a, b = hour(midnight-timedelta(hours=1)), hour(midnight)
    a['bins'][-1].update(phase='absorption', solar=200, battery_w=800)
    b['bins'][0].update(phase='float', solar=200, battery_w=50)
    result = matched_full_charge([a, b], through=T.isoformat())
    assert [(d['date'], d['n']) for d in result['days']] == [('2026-12-22', 0), ('2026-12-23', 0)]


@pytest.mark.parametrize('change', [dict(covered=301), dict(solar=float('nan')),
    dict(soc=[True,100,100]), dict(battery_w=float('inf')), dict(start=END.isoformat())])
def test_phase_pairs_reject_invalid_observations(change):
    from charge_phase_review import matched_full_charge
    h = hour()
    h['bins'][0].update(change)
    with pytest.raises(ValueError):
        matched_full_charge([h], through=(T+timedelta(hours=1)).isoformat())


def test_phase_pairs_reject_open_or_partial_hours():
    from charge_phase_review import matched_full_charge
    with pytest.raises(ValueError):
        matched_full_charge([hour()], through=END.isoformat())
    with pytest.raises(ValueError):
        matched_full_charge([hour(bins=hour()['bins'][:-1])], through=(T+timedelta(hours=1)).isoformat())
