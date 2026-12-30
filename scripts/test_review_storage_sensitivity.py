from datetime import datetime, timedelta, timezone

import pytest
from household_pv_model import STORAGE_ASSUMPTIONS
from review_storage_sensitivity import contrasts

T = datetime(2026,11,1,7,tzinfo=timezone.utc)
H = timedelta(hours=1)


def fixture():
    rows=[dict(start=(T+i*H).isoformat(),end=(T+(i+1)*H).isoformat(),potential_pv_kwh=0.) for i in range(72)]
    return dict(candidate='baseline',selected=False,automatic_actuation=False,original=T.isoformat(),
                start_soc=30.,steps=rows,cohort=dict(bank_epoch='fixture',nominal_bank_kwh=20.),
                charge_capacity=20.,assumptions=dict(STORAGE_ASSUMPTIONS),
                points=[dict(end=s['end'],soc=30.,capture=0.,spill=0.,potential=0.,ac=0.) for s in rows])


def test_crossing_policy_and_complete_leads():
    c=fixture()
    hours=[dict(s,values=dict(inverter_output=dict(positive_kwh=.1,seconds=3600))) for s in c['steps'][:24]]
    output=contrasts(c,ac_hours=hours,controller_efficiency=.9,initial=40.)['results']
    base=output['replicated']['hours']
    assert base['72']['plan']==T and base['24']['conserve'] is None
    assert base['48']['end']==(T+48*H,30.)
    assert output['measured_hourly_ac_only']['hours']['6']['conserve']==T+H
    assert output['auxiliary_only']['hours']['12']['end'][1]<30.
    hours[9]['values']['inverter_output']['seconds']=3599.999
    series=contrasts(c,ac_hours=hours)['results']['measured_hourly_ac_only']
    assert series['supported_hours']==9 and set(series['hours'])=={'6'}
    hours[0]['start']=hours[0]['end']
    with pytest.raises(ValueError):
        contrasts(c,ac_hours=hours)


def test_wrong_reference_not_scored():
    c=fixture()
    for key in ('capture','ac','soc'):
        c['points'][-1][key]+=1
        with pytest.raises(ValueError):
            contrasts(c)
        c['points'][-1][key]-=1


def test_partial_hour_contrasts_do_not_require_invented_readings():
    from review_storage_sensitivity import flat_meter_cases

    c = fixture()
    values = dict(inverter_output=dict(seconds=3599., positive_kwh=.1, negative_kwh=0.),
                  controller_output=dict(seconds=3500., positive_kwh=1., negative_kwh=0.))
    rows = [dict(s, values=values) for s in c['steps'][:24]]
    rows[10] = None
    result = flat_meter_cases(c, rows, (0, 20000))
    controller = result['controller_known_only']['hours']
    assert set(controller) == {'6'}
    assert controller['6']['totals']['external_dc_kwh'] == 6.
    assert controller['6']['totals']['potential_kwh'] == 0.
    assert result['meter_hours'][0]['inverter_output']['missing'] == 1.
    assert result['ac_partial_high']['hours']['6']['end'][1] < result['ac_partial_low']['hours']['6']['end'][1]
    assert result['training_allowed'] is False
