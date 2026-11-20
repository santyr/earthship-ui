"""Calendar-boundary and fallback semantics of the shared arithmetic kernel.

Synthetic arithmetic inputs only; source/model admission remains with callers.
"""
from datetime import datetime,timedelta
import pytest
from household.codec import canonical,identity
from weather_learning.component_pv_gain import apply_component_gain


@pytest.mark.parametrize('zone,midnight',[
    ('UTC','2026-03-09T00:00:00+00:00'),
    ('America/Denver','2026-03-09T06:00:00+00:00'),
    ('America/Denver','2026-11-02T07:00:00+00:00'),
    ('America/Denver','2026-01-02T07:00:00+00:00'),
])
def test_local_midnight_and_native_only_gain_across_timezone_boundaries(zone,midnight):
    boundary=datetime.fromisoformat(midnight);start=boundary-timedelta(minutes=10)
    steps=[];segments=[]
    for i,method in enumerate(['native_components','total_only_fallback','native_components']):
        left=start+timedelta(minutes=5*i);right=left+timedelta(minutes=5)
        interval=dict(start=left.isoformat(),end=right.isoformat())
        steps.append(dict(interval,potential_pv_kwh=.5))
        segments.append(dict(interval,potential_dc_w=6000.,method=method))
    raw=dict(schema='earthship-household-component-pv/v1',steps=steps,segments=segments,potential_pv_kwh=1.5)
    raw['projection_sha256']=identity(raw);before=canonical(raw)
    body=dict(context={'timezone':zone},model={'gain':.8,'model_sha256':'a'*64},calibration_sha256='b'*64)
    actual=apply_component_gain(raw,body,start=start)
    assert [r['potential_pv_kwh'] for r in actual['steps']]==[.4,.5,.4]
    assert [r['potential_dc_w'] for r in actual['segments']]==[4800.,6000.,4800.]
    assert actual['potential_pv_kwh']==1.3
    assert actual['remaining_today_potential_kwh']==.9
    assert actual['calibrated_segments']==2 and actual['raw_fallback_segments']==1
    assert actual['calibration_scope']=='mixed_native_and_raw_fallback'
    assert canonical(raw)==before


def test_shared_irradiance_not_double_corrected():
    start = datetime.fromisoformat('2026-11-01T12:00:00+00:00')
    bounds = dict(start=start.isoformat(), end=(start+timedelta(hours=1)).isoformat())
    raw = dict(schema='earthship-household-component-pv/v1', potential_pv_kwh=1.,
        steps=[dict(bounds,potential_pv_kwh=1.)],
        segments=[dict(bounds,potential_dc_w=1000.,method='native_components')])
    raw['projection_sha256'] = identity(raw)
    model = dict(context={'timezone':'America/Denver'}, calibration_sha256='a'*64,
        model={'gain':0.8, 'model_sha256':'b'*64})
    adjusted = apply_component_gain(raw,model,start=start)
    assert adjusted['potential_pv_kwh'] == .8
    assert adjusted['raw_projection_sha256'] == raw['projection_sha256']
    assert raw['potential_pv_kwh'] == 1.
    with pytest.raises(ValueError, match='original component'):
        apply_component_gain(adjusted,model,start=start)
