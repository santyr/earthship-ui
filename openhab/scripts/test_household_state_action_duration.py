import pytest
from household.codec import identity
from household.thermal_action_duration import observed_position_duration

ORIGIN='2026-11-04T01:00:00Z';KEY='shades/front/position/feedback'
def sample(minute,value=50,**changes):
    row=dict(schema='earthship-household-history-fact/v1',key=KEY,
        event_at=f'2026-11-04T00:{minute:02d}:00Z',available_at=f'2026-11-04T00:{minute:02d}:00Z',
        valid_until='2026-11-04T01:01:00Z',kind='measurement',epoch='sensor1',unit='percent',
        value=value,reason=None,source_ref='a'*64)
    row.update(changes);return {**row,'fact_id':identity(row)}
def run(rows):
    return observed_position_duration(samples=rows,key=KEY,origin=ORIGIN,known_at=ORIGIN,
        lookback_seconds=600,maximum_gap_seconds=120)

def test_contiguous_position_duration_is_only_a_lower_bound():
    rows=[sample(56),sample(58),sample(59)]
    r=run(rows);assert r['observed_duration_seconds']==240
    assert r['duration_is_lower_bound'] and not r['physical_action_onset_known']
    assert r==run(list(reversed(rows)))

@pytest.mark.parametrize('prior,boundary',[
    (sample(57,20),'different_observed_position'),
    (sample(57,epoch='old'),'source_epoch_change'),
    (sample(57,kind='operator_report'),'unqualified_observation'),
    (sample(57,valid_until='2026-11-04T00:58:00Z'),'observation_gap')])
def test_barriers_do_not_extend_held_position(prior,boundary):
    r=run([prior,sample(59)])
    assert r['observed_duration_seconds']==60 and r['boundary_reason']==boundary

@pytest.mark.parametrize('rows',[[],[sample(59,kind='derived_estimate')],
    [sample(59,valid_until=ORIGIN)],[sample(55)],
    [sample(59),sample(59,20)],[sample(59,available_at='2026-11-04T01:01:00Z')]])
def test_unknown_stale_or_ambiguous_duration_is_not_zero(rows):
    assert run(rows)['observed_duration_seconds'] is None

def test_exact_continuity_and_late_correction():
    first=sample(57,valid_until='2026-11-04T00:59:00Z');last=sample(59)
    late=sample(57,20,available_at='2026-11-04T01:01:00Z',supersedes_id=first['fact_id'])
    assert run([first,last,late])['observed_duration_seconds']==180
