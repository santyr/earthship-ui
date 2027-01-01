from datetime import datetime, timedelta, timezone

import pytest

from review_converter_meter import paired_bins, STEP
from review_household_meters import PowerInterval
from review_household_meters import _utc

T = datetime(2026,12,14,15,tzinfo=timezone.utc)


def test_removed_endpoints_before_conversion():
    x = [PowerInterval(T,T+STEP,1000.), PowerInterval(T+STEP,T+3*STEP,500.)]
    y = [PowerInterval(T+timedelta(seconds=30),T+2*STEP,700.)]
    bins = paired_bins(T,x,y)
    assert len(bins)==12
    assert bins[0]['seconds']==270 and bins[1]['seconds']==300
    assert bins[0]['accepted_kwh']==pytest.approx(.075)
    assert bins[0]['delivered_kwh']==pytest.approx(.0525)
    assert bins[1]['delivered_kwh']>bins[1]['accepted_kwh']
    assert bins[2]['seconds']==0 and bins[2]['delivered_kwh'] is None


def test_disjoint_concurrent_totals_are_unknown_and_covered_zero_is_measured():
    a = [PowerInterval(T,T+STEP,2000.), PowerInterval(T+2*STEP,T+3*STEP,0.)]
    b = [PowerInterval(T+STEP,T+3*STEP,0.)]
    result = paired_bins(T,a,b)
    assert result[0]['accepted_kwh'] is None and result[1]['delivered_kwh'] is None
    assert result[2]['accepted_kwh']==result[2]['delivered_kwh']==0
    assert result[2]['seconds']==300
    for bad in (a+a,[PowerInterval(T,T+STEP,-1)]):
        with pytest.raises(ValueError):
            paired_bins(T,bad,b)
    with pytest.raises(ValueError):
        paired_bins(T+STEP,a,b)
    with pytest.raises(ValueError):
        _utc(T.replace(tzinfo=None))
