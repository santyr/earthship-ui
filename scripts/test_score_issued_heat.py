"""Artificial histories only. A gap can remove a daily low but never a new forecast."""
from datetime import timedelta
from uuid import UUID

import pytest

from household.codec import identity
from score_issued_heat import ARMS, ROLES, RULE, FIRST, HOUR, MissingHistory, errors, score

T = FIRST + timedelta(seconds=15)
LATER = T + 25*HOUR
FIT = 'c'*64
EPOCHS = {r:str(UUID(int=i+1)) for i,r in enumerate(ROLES)}


def receipt(role, when, as_of):
    assert when <= as_of
    return dict(receiptVersion=2, sensorEpoch=EPOCHS[role], temperatureF=72. if role=='air' else 71.,
                validUntil=when+timedelta(seconds=60), storedAt=when,
                receivedAt=when-timedelta(seconds=5), streamEpoch=str(UUID(int=3)),
                snapshotSha256=identity([role,when]))


def fixtures():
    path = [dict(air_f=72., mass_f=69., at=(T+i*HOUR).isoformat()) for i in range(1,25)]
    original = dict(day='2026-12-01', status='reproduced', published_points_matched=24,
                    scenario='baseline', confirmed_at=(T+2*timedelta(minutes=1)).isoformat(),
                    state='a'*64, bundle='b'*64, issue=T.isoformat(), model='d'*64, epochs=EPOCHS,
                    original_receipts={r:receipt(r,T,T) for r in ROLES}, solar_context=dict(electrical=dict(status='matched')),
                    issued=path, direct=path, aligned=path)
    runs = {arm:[[72.,71.]]*24 for arm in (*ARMS,'persistence')}
    runs['issued'] = [[72.,69.]]*24
    runs['glass'] = runs['glass'][:12]
    body = dict(schema=RULE, day=original['day'], state=original['state'], bundle=original['bundle'],
                origin=T.isoformat(), fit=FIT, inputs=identity(original), trajectories_f=runs,
                training_allowed=False, selection_allowed=False, calibration=False,
                automatic_actuation=False, issued_challengers=False)
    return original, dict(body, review_id=identity(body))


def evaluate(read=receipt, assessed=LATER):
    return score(*fixtures(), fit=FIT, read=read, assessed=assessed, guard=lambda:None)['roles']


def test_wall_uses_measured_start_not_initial_mass_and_common_missing_support():
    def read(role, t, as_of):
        assert (as_of == T and t < T) or (as_of == LATER and t > T)
        r = receipt(role,t,as_of)
        if t == T+13*HOUR and role=='mass':
            r['streamEpoch'] = str(UUID(int=6))
        if t == T+24*HOUR and role=='air':
            return None
        return r

    rows = evaluate(read)
    wall, air = rows['mass'], rows['air']
    assert wall['support'][12] == 'stream_epoch_change' and air['support'][12]=='measured'
    assert wall['errors']['issued']['hourly'][23] == -2
    assert wall['errors']['persistence']['hourly'][23] == 0
    assert air['errors']['glass']['hourly'] == [0]*12 + [None]*12
    assert air['errors']['issued']['daily'] is None and air['support'][23]=='absent'
    assert air['errors']['recent']['hourly'][0] == 0 and air['recent'][0]['qualified_cycles'] == 7
    assert wall['recent'][23]['selected_lag_days'] == list(range(2,9))


def test_unqueried_history_is_unknown_and_never_skipped_to_choose_a_more_convenient_cycle():
    def read(role,t,as_of):
        if t == T-24*HOUR:
            raise MissingHistory()
        return receipt(role,t,as_of)
    row = evaluate(read)['air']
    assert row['recent'][0]['status']=='earlier_grid_not_retained'
    assert row['errors']['recent']['hourly'][0] is None
    assert row['errors']['persistence']['daily']['mae'] == 0


def test_changes_to_locked_trial_or_target_and_unripe_outputs_rejected():
    for problem in ['original','altered','fit','hour','advice','early']:
        orig,trial = fixtures()
        if problem == 'original':
            orig['state'] = 'e'*64
        if problem == 'altered':
            trial['trajectories_f']['glass'][1] = [99.,90.]
        if problem == 'advice':
            trial['selection_allowed'] = True
        if problem == 'hour':
            orig['aligned'][0]['at'] = T.isoformat()
            trial['inputs'] = identity(orig)
        if problem in ('advice','hour'):
            trial['review_id'] = identity({k:v for k,v in trial.items() if k!='review_id'})
        with pytest.raises(ValueError):
            score(orig,trial,fit='x'*64 if problem=='fit' else FIT, read=receipt,
                  assessed=T+24*HOUR if problem=='early' else LATER,guard=lambda:None)


def test_absent_electrical_pair_preserves_issued_air_baseline():
    original,_ = fixtures()
    original['solar_context']['electrical']['status']='absent'
    trial = dict(schema=RULE, day=original['day'], inputs=identity(original), unavailable='no_original_pair')
    row = score(original,trial,fit=FIT,read=receipt,assessed=LATER,guard=lambda:None)
    assert row['status']=='no_original_pair'
    assert row['roles']['air']['errors']['issued']['daily']['mae']==0
    assert row['roles']['air']['errors']['glass']['daily'] is None


def test_comfort_exceedances_count_first_endpoint_and_never_use_wall_as_comfort():
    measured = [72.,70.,69.,72.]+[76.]*20
    expected = [72.,71.,70.,76.]+[78.]*20
    d = errors(measured,expected,'air')['daily']
    assert d['crossings']['cold']['missed'] and d['crossings']['cold']['observed_h']==3
    assert d['crossings']['hot']['false_alarm'] and d['crossings']['hot']['predicted_h']==5
    assert d['night_low']==2. and d['low']==1. and d['high']==2.
    assert 'crossings' not in errors(measured,expected,'mass')['daily']


def test_consecutive_forecast_clouds_only_group_the_matching_issued_regime():
    from compare_issued_heat import DAYS, context, report, _days, _series
    rows = {}
    for k,day in enumerate(DAYS):
        noon = T.replace(hour=12,second=0)+timedelta(days=k)
        data = dict(isDay=True,at=noon.isoformat(),cloudPct=75 if k in (1,2) else 0)
        rows[day] = dict(day=day, solar_context=dict(electrical=dict(status='matched',display=[data])))
    ctx = context(rows)
    assert ctx[DAYS[1]][2] == ctx[DAYS[2]][2] == DAYS[1]
    assert ctx[DAYS[0]][1:] == ('low',None) and ctx[DAYS[3]][1:] == ('low',None)
    inputs = [dict(day=DAYS[0],roles=evaluate()),dict(day=DAYS[1])]
    compared = _days(inputs,'air','horizontal','issued')
    assert compared['matched']==1 and compared['proposed']['rmse']==0
    assert compared['reference']['degree_hours_mae']==0
    sample = _series(inputs,'mass','persistence','issued',ctx,3)
    assert sample['matched']==1 and sample['reference']['mae']==2. and sample['proposed']['mae']==0.
    assert _series(inputs,'air','glass','issued',ctx,'low')['matched']==0
    with pytest.raises(ValueError):
        report(inputs,rows,guard=lambda:None)
