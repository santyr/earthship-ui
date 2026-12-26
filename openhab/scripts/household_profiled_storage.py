"""Pure nominal storage with a frozen hourly AC-output forecast.

Reuse the original integrator for every complete elapsed hour. Original PV and
constant-load forecast code remain unchanged and independently replayable.
"""
from datetime import timedelta
import math
from household.codec import canonical,loads,identity
from household.control_contracts import instant
from household_pv_model import STORAGE_ASSUMPTIONS,simulate_storage
from household_ac_load_model import RULE

TOTALS=('potential_pv_kwh','modeled_captured_pv_kwh','modeled_unaccepted_pv_kwh','modeled_unserved_dc_kwh')
CUMULATIVE=('cumulative_potential_pv_kwh','cumulative_modeled_captured_pv_kwh','cumulative_modeled_unaccepted_pv_kwh','cumulative_modeled_unserved_dc_kwh')


def storage_steps(intervals,*,origin,hours):
    """Split selected interval totals at elapsed load hours; never fill a gap."""
    if type(hours) is not int or hours not in (24,72):raise ValueError('supported elapsed horizon required')
    if not isinstance(intervals,list) or not 1<=len(intervals)<=576:raise ValueError('bounded selected intervals required')
    from household.evidence import utc
    start=instant(origin) if isinstance(origin,str) else utc(origin);end=start+timedelta(hours=hours)
    cursor=start;steps=[]
    for row in intervals:
        if not isinstance(row,dict) or set(row)!={'start','end','value'}:raise ValueError('closed selected energy interval required')
        left,right=instant(row['start']),instant(row['end']);value=row['value']
        if left!=cursor or not timedelta(0)<right-left<=timedelta(hours=1) or type(value) not in (int,float) or not math.isfinite(value) or value<0:
            raise ValueError('complete contiguous selected PV energy required')
        through=min(right,end);at=left
        while at<through:
            hour=int((at-start).total_seconds()//3600)
            boundary=min(through,start+timedelta(hours=hour+1))
            # Preserve literal native energy whenever no split is needed.
            energy=value if at==left and boundary==right else value*(boundary-at).total_seconds()/(right-left).total_seconds()
            steps.append(dict(start=at.isoformat(),end=boundary.isoformat(),potential_pv_kwh=energy));at=boundary
            if len(steps)>576:raise ValueError('bounded storage integration grid exhausted')
        cursor=right
        if right>=end:return steps
    raise ValueError('selected PV horizon incomplete')


def _profiled_storage_grid(steps,load_forecast):
    version=load_forecast.get('schema') if isinstance(load_forecast,dict) else None
    hours=24 if version=='earthship-ac-load-forecast/v1' else 72 if version=='earthship-ac-load-forecast/v2' else None
    if (hours is None or type(load_forecast.get('horizon_hours')) is not int or load_forecast.get('horizon_hours')!=hours or
        hours==72 and load_forecast.get('horizon_qualification')!='conditional_unvalidated_multiday_profile' or
        load_forecast.get('model_rule')!=RULE or load_forecast.get('status')!='projected' or
        identity({k:v for k,v in load_forecast.items() if k!='forecast_sha256'})!=load_forecast.get('forecast_sha256') or
        not isinstance(load_forecast.get('trajectory'),list) or len(load_forecast['trajectory'])!=hours):
        raise ValueError('original projected AC load required')
    if not isinstance(steps,list) or not 1<=len(steps)<=576:raise ValueError('bounded original PV steps required')
    origin=instant(load_forecast['origin']);groups=[[] for _ in range(hours)];last=origin;loads_w=[]
    for hour,row in enumerate(load_forecast['trajectory']):
        if not isinstance(row,dict) or instant(row.get('at'))!=origin+timedelta(hours=hour+1):raise ValueError('matched original load targets required')
        watts=row.get('mean_ac_w');energy=row.get('ac_kwh')
        if (type(watts) not in (int,float) or not math.isfinite(watts) or not 0<=watts<=20000 or
            type(energy) not in (int,float) or not math.isfinite(energy) or not math.isclose(energy,watts/1000,rel_tol=0,abs_tol=1e-10)):
            raise ValueError('original hourly AC units differ')
        loads_w.append(watts)
    if not math.isclose(load_forecast['total_ac_kwh'],math.fsum(loads_w)/1000,rel_tol=0,abs_tol=1e-10):raise ValueError('original AC total differs')
    for row in steps:
        if not isinstance(row,dict) or set(row)!={'start','end','potential_pv_kwh'}:raise ValueError('closed original PV step required')
        start,end=instant(row['start']),instant(row['end']);hour=int((start-origin).total_seconds()//3600)
        if start!=last or not 0<=hour<hours or not start<end<=origin+timedelta(hours=hour+1):raise ValueError('complete matching elapsed-hour PV grid required')
        groups[hour].append(row);last=end
    if last!=origin+timedelta(hours=hours) or any(not rows for rows in groups):raise ValueError('complete original elapsed-hour PV horizon required')
    return groups,loads_w


def _interior_points(rows,initial,capacity,watts):
    """Read the otherwise unreported interior endpoints from the pinned model.

    The calibrated kernel emits only at whole elapsed hours. Give each
    interior interval its own output boundary by appending an exactly
    balanced remainder. No power, timestamps or totals from the expanded
    grid enter the forecast. Only the charge percentage is read back.
    Keep the original hourly calculation for byte-exact energy accounting.
    """
    if len(rows)<2:return []
    points=[]
    demand_w=watts/STORAGE_ASSUMPTIONS['inverter_efficiency']+STORAGE_ASSUMPTIONS['system_dc_overhead_w']
    # Each kernel invocation accepts at most 24 elapsed hours.
    for offset in range(0,len(rows)-1,24):
        chunk=rows[offset:min(offset+24,len(rows)-1)]
        cursor=instant(chunk[0]['start'])
        expanded=[]
        for row in chunk:
            duration=instant(row['end'])-instant(row['start'])
            split=cursor+duration
            end=cursor+timedelta(hours=1)
            remainder=(end-split).total_seconds()/3600
            expanded.append(dict(row,start=cursor.isoformat(),end=split.isoformat()))
            expanded.append(dict(start=split.isoformat(),end=end.isoformat(),
                                 potential_pv_kwh=demand_w*remainder/1000))
            cursor=end
        trace=simulate_storage(steps=expanded,initial_soc_pct=initial,
                               nominal_bank_kwh=capacity,load_ac_w=watts)
        for row,point in zip(chunk,trace['trajectory'],strict=True):
            initial=point['nominal_soc_pct']
            points.append(dict(at=row['end'],soc_pct=initial))
    return points


def simulate_profiled_storage(*,steps,initial_soc_pct,nominal_bank_kwh,load_forecast,include_native_points=False):
    """Optionally keep the origin and every native endpoint using the original kernel.

    Each step holds a constant net rate. Its extrema occur at a boundary.
    A threshold time here is the first qualifying endpoint, without interpolation.
    Default output preserves historical receipt bytes.
    """
    groups,loads_w=_profiled_storage_grid(steps,load_forecast)
    hours=len(groups)
    native=[dict(at=load_forecast['origin'],soc_pct=initial_soc_pct)] if include_native_points else None
    total={key:0. for key in TOTALS};trajectory=[];soc=initial_soc_pct;first=None
    for hour,rows in enumerate(groups):
        part=simulate_storage(steps=rows,initial_soc_pct=soc,nominal_bank_kwh=nominal_bank_kwh,load_ac_w=loads_w[hour])
        if include_native_points:
            native.extend(_interior_points(rows,soc,nominal_bank_kwh,loads_w[hour]))
            endpoint=part['trajectory'][0]
            native.append(dict(at=endpoint['at'],soc_pct=endpoint['nominal_soc_pct']))
        if first is None:first=part
        if len(part['trajectory'])!=1:raise ValueError('one complete original storage hour required')
        point=dict(part['trajectory'][0]);soc=point['nominal_soc_pct']
        for field,key in zip(CUMULATIVE,TOTALS):total[key]+=part[key];point[field]=total[key]
        trajectory.append(point)
    result={key:value for key,value in first.items() if key not in {'trajectory',*TOTALS,'household_ac_load_w_assumption'}}
    result.update(model_rule='array_potential_profiled_AC_load_nominal_storage_v1' if hours==24 else 'array_potential_profiled_AC_load_nominal_storage_v2',load_assumption='profiled_mean_held_within_each_elapsed_hour',
        load_forecast_sha256=load_forecast['forecast_sha256'],load_model_sha256=load_forecast['model_sha256'],
        household_ac_load_w_assumptions=loads_w,trajectory=trajectory,**total)
    if include_native_points:result['native_points']=native
    if hours==72:result['horizon_hours']=72
    return loads(canonical(result))


def project_cutoff_unmet_demand(*,steps,initial_soc_pct,nominal_bank_kwh,load_forecast,discharge_floor_soc_pct):
    """Return cumulative unmet DC demand at each original elapsed hour."""
    groups,loads_w=_profiled_storage_grid(steps,load_forecast)
    capacity=nominal_bank_kwh
    energy=capacity*initial_soc_pct/100
    floor=capacity*discharge_floor_soc_pct/100
    overhead_kw=STORAGE_ASSUMPTIONS['system_dc_overhead_w']/1000
    cumulative=[]
    unserved=0.
    for rows,watts in zip(groups,loads_w,strict=True):
        for row in rows:
            start,end=instant(row['start']),instant(row['end'])
            hours=(end-start).total_seconds()/3600
            # The kernel requires a whole elapsed hour. Preserve the step's
            # net energy in that numerical input and use the original grid
            # for aggregation. Only the dischargeable energy enters the kernel.
            reserve=min(energy,floor)
            step=dict(start=row['start'],end=(start+timedelta(hours=1)).isoformat(),
                potential_pv_kwh=row['potential_pv_kwh']+overhead_kw*(1-hours))
            part=simulate_storage(steps=[step],initial_soc_pct=100*(energy-reserve)/capacity,
                nominal_bank_kwh=capacity,load_ac_w=watts*hours)
            energy=min(capacity,reserve+part['trajectory'][0]['nominal_energy_kwh'])
            unserved+=part['modeled_unserved_dc_kwh']
        cumulative.append(unserved)
    return cumulative


def storage_turns(points, *, floor=10.):
    """Extra endpoints for the first floor hit and earliest low and high."""
    start=instant(points[0]['at'])
    low=min(points,key=lambda p:p['soc_pct'])
    high=max(points,key=lambda p:p['soc_pct'])
    hit=next((p for p in points if p['soc_pct']<=floor),None)
    return [p for p in points if p in (low,high,hit)
            and (instant(p['at'])-start)%timedelta(hours=1)]


def storage_point_intervals(storage, origin):
    """Merge at most three native observations into the hourly point grid."""
    turns=storage.get('native_turns',[])
    if not isinstance(turns,list) or len(turns)>3:
        raise ValueError('bounded storage extrema required')
    values=[(r['at'],r['nominal_soc_pct']) for r in storage['trajectory']]
    values.extend((p['at'],p['soc_pct']) for p in turns)
    rows=[]
    start=origin
    for end,value in sorted(values,key=lambda p:instant(p[0])):
        if not instant(start)<instant(end)<=instant(storage['trajectory'][-1]['at']):
            raise ValueError('distinct in-horizon storage endpoints required')
        rows.append(dict(start=start,end=end,value=value))
        start=end
    return rows
