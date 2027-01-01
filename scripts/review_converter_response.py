"""Retrospective one-factor storage check, using prior accepted energy only.

One historical population is already open for diagnosis. Its results never
adjust the PV gain, battery state, charging policy or the forward DC test.
"""
from collections import Counter, defaultdict
from dataclasses import replace
from math import fsum, isclose

from household.codec import identity
from household.dc_balance import Bank, simulate, nonnegative
from household.state_fields import clock
from household_pv_model import STORAGE_ASSUMPTIONS
from review_household_meters import join_hour
from review_load_shift import supplies
from review_thermal_inputs import check
from score_array_response import HOUR, SCHEDULE, STEP, OFFSET, matched_case, by_date, energy_pair

SCHEMA = 'earthship-controller-conversion-test/v1'
KWH = 20.48  # Documented four-module epoch, checked against every recorded baseline.
FIT, HOLDOUT = SCHEDULE[:8], SCHEDULE[9:]


def bins(day, observations):
    """Expose exclusions without dropping the cycle that supplied no reading."""
    check(len(observations['reductions'])==7 and observations['date']==day.day, 'different power hours')
    for i,m in enumerate(observations['reductions']):
        start = day+i*HOUR
        if m is not None:
            check(clock(m['start'])==start, 'different converter interval')
        evidence = None if m is None else m['converter']['bins']
        if evidence is None:
            for _ in range(12):
                yield 'gap',None
            continue
        check(len(evidence)==12, 'different intervals')
        for j,row in enumerate(evidence):
            seconds = nonnegative(row['seconds'])
            check(clock(row['start'])==start+j*STEP and seconds<=300.000001, 'bad conversion coverage')
            if seconds<285:
                yield 'short',None
                continue
            used, output = (nonnegative(row[k]) for k in ('accepted_kwh','delivered_kwh'))
            watts = used*3600000/seconds
            band = 'low' if watts<100 else 'part' if watts<1000 else 'high'
            yield band,(used,output,seconds)


def ratio(rows):
    accepted, delivered, seconds = [fsum(v) for v in zip(*rows,strict=True)] if rows else (0.,0.,0.)
    return dict(records=len(rows),seconds=seconds,over_unity=sum(b>a for a,b,s in rows),
                mppt_kwh=accepted,output_kwh=delivered,loss_kwh=accepted-delivered,
                fraction=delivered/accepted if accepted else None)


def conversion(dates, meters):
    groups = defaultdict(list)
    coverage = Counter()
    days = {}
    for date in dates:
        key = date.date().isoformat()
        local = []
        for kind,sample in bins(date,meters[key]):
            coverage[kind]+=1
            if sample is not None:
                groups[kind].append(sample)
                if kind!='low':
                    local.append(sample)
        days[key] = ratio(local)
    main = ratio(groups['part']+groups['high'])
    check(sum(coverage.values())==len(dates)*84,'converter population')
    return dict(days=days,coverage=dict(coverage),supported=main,
                by_power={k:ratio(groups[k]) for k in ('low','part','high')})


def factor(training):
    main = training['supported']
    if (sum(v['records']>0 for v in training['days'].values())<2 or
            main['mppt_kwh']<1 or not 0<(main['fraction'] or 0)<=1):
        return None
    return main['fraction']


def rerun(row, bank_epoch, change, guard):
    products = row['solar_context']['electrical']['products']
    origin = clock(row['issue'])
    parent = row['bundle']
    start = products['reported_soc']['initial_value']
    check(origin>=clock(bank_epoch) and 0<=nonnegative(start)<=100, 'unqualified starting bank')
    pv=products['potential_pv']
    check((pv['unit'],pv['temporal_kind'])==('kWh','interval_total') and
          1<=len(pv['values'])<=24*24, 'incompatible selected array potential')
    steps = []
    previous = origin
    for t,value in pv['values']:
        steps.append(dict(start=previous.isoformat(),end=t,potential_pv_kwh=nonnegative(value)))
        previous = clock(t)
    check(previous==origin+24*HOUR, 'array duration')

    def curve(key,unit,kind):
        p = products[key]
        check((p['unit'],p['temporal_kind'])==(unit,kind) and len(p['values'])==24 and
              all(clock(t)==origin+i*HOUR for i,(t,v) in enumerate(p['values'],1)), 'unaligned '+key)
        return [nonnegative(v) for t,v in p['values']]

    ac = curve('household_demand','kWh','interval_total')
    dc = curve('captured_pv','kWh','interval_total')
    charge = curve('reported_soc','percent','point')
    check(max(charge)<=100, 'invalid charge')
    supplies_ = supplies(steps,ac,origin=row['issue'])
    cfg = STORAGE_ASSUMPTIONS
    check(cfg['charging_power_limit_w'] is None and cfg['charging_taper_modeled'] is False,
          'different incumbent assumptions')
    baseline = Bank(bank_epoch,KWH,0.,1.,cfg['inverter_efficiency'],cfg['charge_efficiency'],
                    cfg['discharge_efficiency'],cfg['system_dc_overhead_w']/1000,'conditional')

    def run(bank):
        guard()
        answer = simulate(bank,start,supplies_,origin=row['issue'],parent_id=parent)
        check(answer['partial_reason'] is None and answer['through']==previous,'premature end')
        points, amounts = [], []
        part = []
        for r in answer['trajectory']:
            part.append(r['controller_output_kwh'])
            if clock(r['end'])==origin+(len(points)+1)*HOUR:
                points.append(r['nominal_pct'])
                amounts.append(fsum(part))
                part=[]
        check(not part and len(points)==24,'lost hour')
        return dict(nominal=points,delivered=amounts,minimum=answer['minimum'],
                    first_unmet=answer['first_unmet_endpoint'],id=answer['study_id'])

    original = run(baseline)
    for name,expected,tol in [('nominal',charge,1e-8),('delivered',dc,1e-9)]:
        check(all(isclose(v,x,abs_tol=tol,rel_tol=0.) for v,x in zip(original[name],expected,strict=True)),
              'cannot reproduce '+name)
    adjusted = run(replace(baseline,controller_efficiency=change))
    check(all(a<=b+1e-8 for a,b in zip(adjusted['nominal'],original['nominal'],strict=True)),
          'conversion increased modeled storage')
    return dict(start=start,original=original,adjusted=adjusted)


def notices(rows, index):
    result={}
    for k in (10,12,30,40):
        def low(x):
            return x<k if k==30 else x<=k
        pairs = [(low(r[index]),low(r[-1])) for r in rows]
        result[str(k)] = dict(points=len(pairs),actual=sum(b for a,b in pairs),
                reassured=sum(b and not a for a,b in pairs),early=sum(a and not b for a,b in pairs))
    return result


def errors(rows, *, charge):
    labels = ['original','conversion']+(['persistence'] if charge else [])
    result = {}
    for i,label in enumerate(labels,1):
        r = by_date([(x[0],x[i],x[-1]) for x in rows],'reported_pct' if charge else 'controller_output_kwh')
        if charge:
            r['notices'] = notices(rows,i)
        if i>1:
            before = result['original']['days']
            gains = {d:before[d]['mae']-v['mae'] for d,v in r['days'].items()}
            r['daily_mae_gain'] = gains
            r['worse_days'] = sorted(d for d,v in gains.items() if v < -1e-8)
            r['same_days'] = sorted(d for d,v in gains.items() if abs(v)<=1e-8)
        result[label]=r
    return result


def terminal(h):
    a,b=h['soc_start'],h['soc_end']
    m=h['values']['battery']
    if a is None or b is None or m['seconds']<3420:
        return None
    check(max(nonnegative(a),nonnegative(b))<=100 and m['seconds']<=3600.00001,'terminal readings')
    x,y=nonnegative(m['positive_kwh']),nonnegative(m['negative_kwh'])
    return dict(start=h['start'],from_pct=a,to_pct=b,both_full=a==b==100,seconds=m['seconds'],
                start_above90=a>90,positive=x,negative=y,net=x-y,nominal_movement=(b-a)*KWH/100)


def terminals(rows):
    def report(records):
        return dict(hours=len(records),positive_intervals=sum(x['positive']>0 for x in records),
                    **{k:fsum(x[k] for x in records) for k in
                       ('positive','negative','seconds','net','nominal_movement')})
    return dict(total=report(rows),start_above90=report([x for x in rows if x['start_above90']]),
                both_full=report([x for x in rows if x['both_full']]))


def evaluate(issues, trials, meters, report, guard):
    check(report['digest']==identity({k:v for k,v in report.items() if k!='digest'}) and
          report['schema']=='earthship-december-panel-transfer/v1','original meter assessment required')
    keys = [d.date().isoformat() for d in SCHEDULE]
    check(all(sorted(src)==keys for src in (issues,trials,meters)) and len(report['ledger'])==len(keys),
          'same original population required')
    all_banks=set()
    for k,entry in zip(keys,report['ledger'],strict=True):
        check(k==entry['day'] and entry['supporting_digest']==identity(meters[k])
              and entry['issue']==trials[k].get('review_id'), 'meter or forecast lineage mismatch')
        all_banks.update(m['bank'] for m in meters[k]['reductions'] if m)
    training=conversion(FIT,meters)
    candidate=factor(training)
    rows=dict(schema=SCHEMA,original=report['digest'],bank_epochs=sorted(all_banks),capacity_kwh=KWH,
              calibration=training,factor=candidate,held_meter=conversion(HOLDOUT,meters),
              automatic_actuation=False,projection=False,qualified=False,training_allowed=False)
    if len(all_banks)!=1 or candidate is None:
        return dict(rows,status='unsupported')
    epoch,=all_banks
    records, points, paired, terminal_flows, durations = [], [], [], [], []
    earliest = HOLDOUT[0]-HOUR+OFFSET
    check(FIT[-1]+7*HOUR<=earliest-HOUR*24,'embargo')
    for day in HOLDOUT:
        guard()
        key=day.date().isoformat()
        actual=meters[key]
        match=matched_case(day,issues[key],trials[key])
        if not match:
            records.append(dict(day=key,refusal='no_original_pair'))
            continue
        products=match[1]['products']
        result=rerun(issues[key],epoch,candidate,guard)
        records.append(dict(day=key,**result))
        p=products['captured_pv']
        for i,m in enumerate(actual['reductions']):
            if not m:
                continue
            observation=m['parts'][1]
            if observation['soc'] is not None and len(m['epochs']['soc'])==1:
                points.append((key,result['original']['nominal'][i],result['adjusted']['nominal'][i],
                               result['start'],observation['soc']))
            if i>=6 or not actual['reductions'][i+1]:
                continue
            joined=join_hour(m,actual['reductions'][i+1])
            if (flow:=terminal(joined)):
                terminal_flows.append(flow)
            pair=energy_pair(p,joined,'controller_output')
            if pair:
                original,measured,seconds=pair
                fraction=seconds/3600.
                proposed=result['adjusted']['delivered'][i+1]*fraction
                paired.append((key,original,proposed,measured))
                durations.append(seconds)
    body = dict(rows,status='development',charge=errors(points,charge=True),capture=errors(paired,charge=False),
                accepted_seconds=fsum(durations),ledger=records,terminal=terminals(terminal_flows),
                terminal_examples=terminal_flows,eligible_points=7*len(HOLDOUT),
                eligible_hours=6*len(HOLDOUT),earliest=earliest)
    return dict(body,digest=identity(body))
