from copy import deepcopy
from datetime import timedelta

import pytest

from review_converter_response import (
    FIT, HOLDOUT, HOUR, STEP, OFFSET, conversion, factor, rerun, terminal, errors,
)


def test_prior_ratio_counts_impossible_output_and_low_support_without_mixing_them():
    meters={}
    for day in FIT:
        meters[day.date().isoformat()]=dict(date=day.day,reductions=[None]*7)
    def bins(d):
        inputs=[]
        for j in range(12):
            inputs.append(dict(start=(d+j*STEP).isoformat(),seconds=300,accepted_kwh=.1,
                               delivered_kwh=.09))
        inputs[0].update(accepted_kwh=.004,delivered_kwh=.006)
        inputs[1].update(delivered_kwh=.11)
        inputs[2].update(seconds=284)
        return dict(start=d.isoformat(), converter=dict(bins=inputs))
    for n,d in enumerate(FIT[:2]):
        meters[d.date().isoformat()]['reductions'][0]=bins(d)
        summary=conversion(FIT,meters)
        if n==0:
            assert factor(summary) is None
    assert summary['coverage']['short']==2
    assert summary['coverage']['gap']==(8*7-2)*12
    assert summary['supported']['over_unity']==2
    assert summary['by_power']['low']['fraction']==pytest.approx(1.5)
    # Per hour one interval is low power and one has too little time
    # coverage. The ten others include one apparent over-unity reading.
    assert summary['supported']['records']==20
    assert summary['supported']['seconds']==6000
    assert summary['supported']['mppt_kwh']==pytest.approx(2.)
    assert summary['supported']['output_kwh']==pytest.approx(2*(.11+9*.09))
    assert factor(summary)==pytest.approx(.92)
    negative=deepcopy(summary)
    negative['supported']['fraction']=1.001
    assert factor(negative) is None


def test_compare_a_verified_issued_trace_before_changing_efficiency():
    at=HOLDOUT[0]-HOUR+OFFSET
    def kwh(x):
        return dict(unit='kWh',temporal_kind='interval_total',
                    values=[[(at+i*HOUR).isoformat(),x] for i in range(1,25)])
    nominal=dict(kwh(60),unit='percent',temporal_kind='point',initial_value=60)
    products=dict(household_demand=kwh(.19),potential_pv=kwh(.2),captured_pv=kwh(.2),
                  reported_soc=nominal)
    episode=dict(issue=at.isoformat(),bundle='x'*64,solar_context=dict(electrical=dict(products=products)))
    bank=(at-timedelta(days=40)).isoformat()
    result=rerun(episode,bank,.90,lambda:None)
    assert result['original']['nominal']==pytest.approx([60]*24)
    assert result['adjusted']['nominal'][-1]==pytest.approx(60-100*24*.02/(.95*20.48))
    assert result['original']['id']!=result['adjusted']['id']
    assert result['adjusted']['delivered']==pytest.approx([.18]*24)
    nominal['values'][-1][1]=61
    with pytest.raises(ValueError,match='cannot reproduce'):
        rerun(episode,bank,.9,lambda:None)


def test_moving_charge_at_full_is_not_reported_capacity_or_zero_power():
    m=dict(start='x',soc_start=100,soc_end=100,
           values=dict(battery=dict(seconds=3500,positive_kwh=.4,negative_kwh=.1)))
    row=terminal(m)
    assert row['both_full'] and row['nominal_movement']==0
    assert row['net']==pytest.approx(.3)
    m['soc_start']=None
    assert terminal(m) is None
    result=errors([('a',41,40,39,39),('b',30,29,30,30),('c',13,12,10,10)],charge=True)
    assert result['original']['notices']['40']['reassured']==1
    assert result['conversion']['notices']['40']['reassured']==0
    assert result['conversion']['notices']['30']['early']==1
    assert result['conversion']['notices']['12']['reassured']==0
    assert result['conversion']['worse_days']==['b']
