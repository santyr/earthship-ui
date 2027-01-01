"""Retrospective diagnostics never introduce an issue, a reading or a fit."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest

from household.codec import identity
from hallway_curves import HOUR, STEP
from review_station_effects import HOURS, features, light_buckets, response

T = datetime(2026,12,22,13,0,15,tzinfo=timezone.utc)
EPOCH = str(UUID(int=1))


def test_meter_interval_uses_exact_half_open_edges_and_no_interpolation():
    before = T-timedelta(milliseconds=1)
    at = T+STEP
    later = T+4*STEP
    readings = [(before,999.), (T,20.), (at-timedelta(milliseconds=1),40.),
                (at,0.), (T+3*STEP,210.), (later,1000.)]
    out = light_buckets(readings,T,later)
    assert out == {at:30.,at+STEP:0.,later:210.}
    assert light_buckets([(T,1600.01)],T,later)=={}
    with pytest.raises(ValueError):
        light_buckets(readings,before,later)


def fixture():
    origin = T.isoformat()
    trace = [dict(air_f=72.,mass_f=69.,at=(T+i*HOUR).isoformat()) for i in range(1,25)]
    times = [T+i*STEP for i in range(1,289)]
    weather = dict(source=dict(origin=origin,available_by=origin),
                   step_fields=['end','outdoor_f','radiation_wm2','elevation','azimuth'],
                   conditioned_steps=[[t.isoformat(),72.,0.,10.,180.] for t in times])
    receipt = dict(receiptVersion=2,sensorEpoch=EPOCH,temperatureF=70.,
                   validUntil=(T+STEP/5).isoformat(),storedAt=origin,receivedAt=origin,
                   streamEpoch=str(UUID(int=2)),snapshotSha256='1'*64)
    common = dict(day='2026-12-22',state='s',bundle='b',issue=origin)
    original = dict(common,status='reproduced',published_points_matched=24,confirmed_at=origin,
                    scenario='baseline',initial=dict(air_f=72.,mass_f=69.),direct=trace,
                    original_receipts={'mass':receipt},epochs=dict(mass=EPOCH,outdoor=EPOCH),
                    solar_context={'thermal':weather})
    observed = dict(epoch=EPOCH,assessed=T+24*HOUR,snapshots=[['a',T+24*HOUR]],
                    sunlight={t:500. for t in times},
                    temperatures={t:(62.,'stream_1') for t in times})
    roles = {k:dict(temperature_f=[72.]*24,support=['measured']*24,
                    predictions={'direct':[v]*24}) for k,v in [('air',72.),('mass',69.)]}
    outcomes = dict(common,roles=roles,input=identity(original),measurement_time=(T+25*HOUR).isoformat())
    models = {'direct':[.1,0.,2.,0.,0.,0.,0.,0.,0.,0.]}
    return original,observed,outcomes,models


def test_only_named_driver_changes_and_all_original_hours_must_match():
    row, observed, outcomes, models = fixture()
    x = response(row,observed,outcomes,models,guard=lambda:None)
    assert not x['training_allowed'] and not x['promotion_allowed'] and not x['automatic_actuation']
    m = x['models']['direct']
    assert m['paths']['original'][0] == (72.,69.)
    assert m['paths']['light'][0] == (73.,69.)
    assert m['paths']['outdoor'][0] == (71.,69.)
    assert m['paths']['both'][0] == (72.,69.)
    assert m['paths']['wall_start'][0] == (72.,70.)
    assert m['errors']['air']['original']['mae']==0
    assert m['errors']['air']['light']['first_hour_over_two_f']==3
    row['direct'][-1]['mass_f'] += .1
    outcomes['input']=identity(row)
    with pytest.raises(ValueError,match='trajectory differs'):
        response(row,observed,outcomes,models,guard=lambda:None)


def test_missing_light_does_not_remove_outdoor_or_rewrite_night():
    row, data, actual, models = fixture()
    del data['sunlight'][T+STEP]
    assert set(features(row,data)[0])=={'original','outdoor'}
    row['solar_context']['thermal']['conditioned_steps'][0][3]=0.
    actual['input']=identity(row)
    data['temperatures'][T+STEP]=(62.,'replacement')
    actual['roles']['mass']['temperature_f'][2]=None
    out = response(row,data,actual,models,guard=lambda:None)
    assert out['coverage']==dict(lit=119,light_cells=119,outdoor_cells=120,outdoor_streams=2)
    model = out['models']['direct']
    assert set(model['paths'])=={'original','light','wall_start'}
    assert set(model['errors'])=={'air'}
    assert len(model['paths']['light'])==HOURS
    actual['bundle']='different'
    with pytest.raises(ValueError):
        response(row,data,actual,models,guard=lambda:None)
