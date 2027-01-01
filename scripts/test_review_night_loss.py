from dataclasses import replace
from datetime import datetime, timedelta, timezone
from math import sin
import pytest

from household.codec import canonical, identity, loads
from review_heat_response import CONTRASTS
from review_night_loss import Cooling, assess, fit_cooling, score
from station_night import HOUR, ITEM, HUMIDITY, SCHEMA, NIGHT, STEP, context, reopen, records
from thermal_model.heat_balance import State
from thermal_model.heat_identification import Sample

DAY = 24*HOUR
ZERO = datetime(2026,10,14,tzinfo=timezone.utc)
END = ZERO+42*DAY
MODEL = Cooling(.04,.3,.1,.004,.007)


def receipt(item, unit, states):
    r = dict(item=item, schema=SCHEMA, automatic_actuation=False,
             query_start=(ZERO-STEP).isoformat(),query_end=(ZERO+NIGHT*HOUR).isoformat(),
             requested_at=(ZERO+DAY).isoformat(),received_at=(ZERO+DAY).isoformat(),
             raw=canonical(dict(name=item,unit=unit,data=[
                  dict(time=int((ZERO+timedelta(seconds=t)).timestamp())*1000,state=s)
                  for t,s in states])).decode())
    return dict(r, source_sha256=identity(r))


def test_hour_uses_existing_coverage_threshold_and_units(tmp_path):
    history = [(t, '2.2369362921 mph') for t in range(0,3301,60)]
    humidity = receipt(HUMIDITY,'%',[(60,'67 %'),(78,'65 %')])
    wind = receipt(ITEM,'mph',history)
    w = context([wind,humidity],ZERO)
    assert w[ZERO]['covered_seconds'] == 3420
    assert w[ZERO]['mean_m_s'] == pytest.approx(1.)
    assert w[ZERO]['humidity_pct_range'] == [65,67]
    assert w[ZERO+HOUR]['mean_m_s'] is None
    assert w[ZERO+HOUR]['humidity_pct_range'] is None
    # Conflicting duplicates break a hold without erasing the record.
    bad = receipt(ITEM,'mph',history+[(3300,'7')])
    assert context([bad,humidity],ZERO)[ZERO]['mean_m_s'] is None
    path = tmp_path/'night'
    path.write_bytes(canonical(dict(receipts=[wind,humidity]))+b'\n')
    assert reopen([path],lambda:None,ZERO+DAY)[0]==w
    for paths, cutoff in (([path,path],ZERO+DAY),([path],ZERO+HOUR)):
        with pytest.raises(ValueError):
            reopen(paths,lambda:None,cutoff)
    for item in (receipt(ITEM,'kn',history),receipt(ITEM,'mph',[(0,'1 km/h')]),dict(wind,raw='{}')):
        with pytest.raises(ValueError):
            records(item,ITEM,ZERO)


def test_bare_percentage_is_specific_to_commissioned_scalar():
    def bare(item, unit, state):
        entry = receipt(item, unit, [(0, state)])
        raw = loads(entry['raw'])
        raw.pop('unit')
        entry['raw'] = canonical(raw).decode()
        del entry['source_sha256']
        return dict(entry, source_sha256=identity(entry))

    for state in ('67', '0.67'):
        pkt = bare(HUMIDITY, '%', state)
        assert records(pkt, HUMIDITY, ZERO) == [(ZERO, float(state))]
    for pkt in (bare(ITEM, 'mph', '7'), bare(HUMIDITY, '%', '67 mph'),
                receipt(HUMIDITY, None, [(0, '67')]),
                receipt(HUMIDITY, '1', [(0, '0.67')])):
        with pytest.raises(ValueError, match='unit'):
            records(pkt, pkt['item'], ZERO)


def simulated():
    samples = []
    for d in range(42):
        st = State(22.+sin(d),21.+sin(d*3))
        for h in range(10):
            at = ZERO+d*DAY+h*HOUR
            a = 3+5*sin(d*.6+h*.2)
            v = 2+1.6*sin(d*.3+h)
            row = Sample(at,at+HOUR,st.air,st.mass,st.air,st.mass,a,a,0.,True)
            st = MODEL.next(st,row,v,10.)
            samples.append((replace(row,end_air=st.air,end_wall=st.mass),v))
    return samples


def test_estimation_does_not_require_guessing_absolute_capacity(monkeypatch):
    var = CONTRASTS['glass']
    data = simulated()
    monkeypatch.setenv('EARTHSHIP_QUALIFICATION_FIT','1')
    def fit(rows):
        return fit_cooling(rows,var,ZERO,END,END+DAY,lambda:None)
    a,b,support = fit(data)
    assert a.slope==0
    assert b.slope == pytest.approx(MODEL.slope)
    assert b.boundary == pytest.approx(MODEL.boundary)
    assert support['nights']==42
    assert support['wind']['residual_norm'] < 1e-9
    s,v = data[-1]
    for invalid in (data[200:], data+[data[-1]], data[:-1]+[(replace(s,available_at=END+2*DAY),v)],
                    data[:-1]+[(s,-v)], [(s,1.) for s,v in data]):
        with pytest.raises(ValueError):
            fit(invalid)


def test_cooling_holds_state_and_reports_every_scheduled_night():
    var = CONTRASTS['glass']
    cases = {s.start:s for s,_ in simulated()[:10]}
    obs = {s.start:dict(mean_m_s=v,humidity_updates=0) for s,v in simulated()[:10]}
    def run():
        return assess([ZERO,ZERO+DAY],cases,obs,var,(replace(MODEL,slope=0.),MODEL))
    before = run()
    final = before[0]['leads']['10']
    assert final['proposed']==pytest.approx(final['measured'])
    assert final['reference']>final['measured']
    assert before[1]['break_reason']=='starting_conditions'
    cases[ZERO+HOUR] = replace(cases[ZERO+HOUR],air=99.,wall=112.,end_air=-10.,end_wall=0.)
    assert run()[0]['leads']['10']==final
    del obs[ZERO+3*HOUR]
    stopped = run()
    assert stopped[0]['break_reason']=='wind' and stopped[0]['progress']==3
    assert '6' not in stopped[0]['leads']
    assert score(stopped,3)['matched']==1 and score(stopped,6)['matched']==0
