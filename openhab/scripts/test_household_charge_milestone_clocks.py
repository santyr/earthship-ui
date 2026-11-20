"""Milestone clocks require an ordered pair and a current identified source."""
import pytest

from household_charge_context import derive_charge_context

NOW = '2026-10-31T12:00:00Z'
BANK = 'bank1'


def current(value):
    return dict(value=value, qualified=True, hardware_epoch=BANK, source_ref='a'*64,
                observed_at=NOW, available_at=NOW, valid_until='2026-10-31T12:02:00Z')


def context(target, values, *, binding=None):
    rows=[dict(target=target, value=value, hardware_epoch=BANK, qualified=True,
               observed_at=at, available_at=at) for value,at in values]
    inputs=dict(phase_evidence=current('absorption'),soc_evidence=current(100),battery_power_evidence=current(10))
    key='soc_evidence' if target=='reported_soc' else 'phase_evidence'
    inputs[key].update(binding or {})
    return derive_charge_context(**inputs,history=rows,now=NOW)


@pytest.mark.parametrize('target,first,last,milestone',[
    ('reported_soc',99,100,'first_reported_100_at'),
    ('phase','bulk','absorption','absorption_transition_at'),
])
def test_simultaneous_conflicting_readings_do_not_establish_a_transition(target,first,last,milestone):
    conflict=[(first,'2026-10-31T10:00:00Z'),(last,'2026-10-31T04:00:00-06:00')]
    for pair in (conflict,list(reversed(conflict))):
        assert context(target,pair+[(last,'2026-10-31T11:00:00Z')])[milestone] is None
    assert context(target,conflict+[(first,'2026-10-31T10:30:00Z'),(last,'2026-10-31T11:00:00Z')])[milestone]=='2026-10-31T11:00:00Z'


@pytest.mark.parametrize('binding',[
    {'valid_until':NOW},{'qualified':False},{'hardware_epoch':''},{'value':None},
])
def test_unavailable_current_source_cannot_identify_the_historical_bank(binding):
    rows=[(99,'2026-10-31T10:00:00Z'),(100,'2026-10-31T11:00:00Z')]
    assert context('reported_soc',rows,binding=binding)['first_reported_100_at'] is None


def test_matching_duplicate_receipts_preserve_an_original_milestone_clock():
    rows=[(99,'2026-10-31T09:00:00Z'),(100,'2026-10-31T10:00:00Z'),(100,'2026-10-31T04:00:00-06:00')]
    first=context('reported_soc',rows)
    assert first['first_reported_100_at'] in {rows[1][1],rows[2][1]}
    assert context('reported_soc',list(reversed(rows)))==first


def test_cloud_low_current_not_completion():
    # While PV is resource-limited, terminal power can fall even in bulk.
    # The only identified completion input stays absent throughout.
    for power,direction in [(1,'charging'),(0,'idle'),(-1,'discharging')]:
        context=derive_charge_context(phase_evidence=current('bulk'),soc_evidence=current(100),
            battery_power_evidence=current(power),voltage_evidence=current(53),now=NOW)
        assert (context['phase'],context['direction'])==('bulk',direction)
        assert context['completion']=='unknown' and context['completion_eta_minutes'] is None


def test_float_alone_not_capacity_test():
    from household_charge_accounting import reconcile_charge_episode
    context=derive_charge_context(phase_evidence=current('float'),soc_evidence=current(100),
                                  battery_power_evidence=current(50),now=NOW)
    accounting=reconcile_charge_episode(ordered_power_intervals=[dict(start='2026-10-31T11:00:00Z',
        end=NOW,power_w=50)],charge_milestones=[{'phase':context['phase'],'at':NOW}],coverage_policy={})
    assert accounting['terminal_charge_kwh']==pytest.approx(.05)
    assert context['capacity_inference']=='not_supported' and context['completion']=='unknown'
    assert accounting['recoverable_storage_kwh'] is None and accounting['capacity_qualified'] is False


@pytest.mark.parametrize('power, direction', [(500, 'charging'), (0, 'idle'), (-20, 'discharging')])
def test_zero_ttf_not_completion(power, direction):
    estimate = dict(current(0), evidence_class='display_estimate')
    result = derive_charge_context(phase_evidence=current('absorption'), soc_evidence=current(100),
        battery_power_evidence=current(power), completion_evidence=estimate, now=NOW)
    assert result['direction'] == direction
    assert result['reported_soc_pct'] == 100
    assert result['completion'] == 'unknown'
    assert result['completion_eta_minutes'] is None
