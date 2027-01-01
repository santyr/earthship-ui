from copy import deepcopy

import pytest

from household.codec import identity
from review_array_response import COLUMNS,EXAMPLES,HOUR,RULE
from score_array_response import SCHEDULE, OFFSET, matched_case, point_value, potential, energy_pair


def test_equal_date_averaging_keeps_heavily_sampled_hours_in_their_own_day():
    values = dict.fromkeys(EXAMPLES, 300.)
    values['wind_default']=400.
    rows = [('2026-12-13',values,400.),('2026-12-13',values,400.),('2026-12-26',values,300.)]
    scores = potential(rows)
    assert scores['raw']['all_points']['mae']==pytest.approx(200/3)
    assert scores['raw']['day_mae']==50 and scores['raw']['day_bias']==-50
    assert scores['wind_default']['block_improvement_w']['blocks']==2
    assert scores['wind_default']['block_improvement_w']['improvement']==0
    assert potential([])['raw']['day_mae'] is None


def test_observed_seconds_only_and_no_backfill_or_duplicate_points():
    at=SCHEDULE[0]+OFFSET
    item=dict(unit='kWh', temporal_kind='interval_total', values=[[at.isoformat(),.3]])
    actual=dict(seconds=3420.,positive_kwh=.24)
    observed=dict(end=at.isoformat(),values={'inverter_output':actual})
    assert energy_pair(item,observed,'inverter_output')==pytest.approx((.285,.24,3420.))
    actual['seconds']-=.01
    assert energy_pair(item,observed,'inverter_output') is None
    assert point_value(item,at-OFFSET,'kWh','interval_total') is None
    item['values']*=2
    with pytest.raises(ValueError):
        point_value(item,at,'kWh','interval_total')


def test_same_solar_resource_and_forecast_must_survive_join():
    day=SCHEDULE[0]
    at=(day-HOUR+OFFSET).isoformat()
    panel = dict(schema=RULE,issued=identity({}),raw='a',resource='b',columns=list(COLUMNS),
                 start=day.isoformat(),bins=[[]]*84,promotion_allowed=False,measured=False,
                 automatic_actuation=False)
    episode = dict(day=day.date().isoformat(),state='d',bundle='x',issue=at,confirmed_at=at,
                   solar_context=dict(electrical={}))
    def trial():
        array=dict(panel,diagnostic_id=identity(panel))
        row=dict(inputs=identity(episode),day=episode['day'],state='d',bundle='x',origin=at,array=array,
                 sources=dict(raw='a',solar='b'))
        return dict(row,review_id=identity(row))
    assert matched_case(day,episode,trial())
    changed=deepcopy(episode)
    changed['state']='e'
    with pytest.raises(ValueError):
        matched_case(day,changed,trial())
    panel['resource']='d'
    with pytest.raises(ValueError):
        matched_case(day,episode,trial())
