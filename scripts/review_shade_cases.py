"""Local synthetic exercises with real shade policy code. Zero motor I/O."""
import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from math import pi, sin
from pathlib import Path
from subprocess import run
from time import perf_counter

from household.advice.shade_state import normalize_event
from household.codec import identity, loads, canonical
from household.glazing import collect, specification
from household.solar_planes import Irradiance, transpose
from household.shade_study import Optics, Fabric, Limits
from household.shade_search import Weather, Period, study, weather_digest
from thermal_model.heat_balance import State, Plant

HOME = Path(__file__).resolve().parents[1]
START = datetime(2026,12,21,14,tzinfo=timezone.utc)
LINEAR = ((0,0),(100,1))
FABRICS = (
    Fabric('exterior',Optics(.05,.75,.1),Optics(.10,.70,.10),.5,LINEAR),
    Fabric('interior',Optics(.10,.55,.55),Optics(.20,.50,.55),.3,LINEAR),
    Fabric('interior',Optics(.30,.18,.85),Optics(.40,.10,.85),.12,((0,0),(50,.58),(100,1))),
)
PLANT = Plant(5.,50.,1.,.16,.025,.28)
LIMITS = Limits((0,50,100),60,2,200.,5.)


def glass_config():
    return specification(loads((HOME/'openhab/household-glazing.json').read_bytes()),
                         loads((HOME/'openhab/shade-observation-inventory.json').read_bytes()))


def snapshots():
    path = HOME/'tests/fixtures/shade-evaluation.mjs'
    raw = run(['node',str(path)],check=True,timeout=6,capture_output=True).stdout
    if len(raw)>65536:
        raise ValueError('oversized owner fixtures')
    return loads(raw)


def member(a, origin, pct, manual):
    key = a.shade_id
    iso = origin.isoformat()
    mapping = dict(schema='earthship-shade-mapping/v1',shade_id=key,zone=a.zone,
                   device_id='hypothetical-'+key,epoch='no-hardware',source='study',convention='closed_100',
                   native_max=100,resolution=1,feedback_basis='independent_position',
                   valid_from=(origin-timedelta(days=1)).isoformat(),freshness_seconds=900)
    packet = dict(event_id='event-'+key,sequence=1,native_position=100-pct if pct is not None else None,
                  native_target=None,movement='stopped',origin='manual' if manual else 'unknown',
                  observed_at=iso,received_at=iso,available_at=iso,online=True,time_basis='source_observed',
                  device_id=mapping['device_id'],source=mapping['source'])
    return dict(request=None,acknowledgement=None,reported=None,observed=normalize_event(mapping,packet),
                estimated=None,preview=None,epoch=mapping['epoch'],mapping_id=identity(mapping),
                last_movement=iso if manual else (origin-timedelta(hours=4)).isoformat(),
                manual_clear=not manual,privacy_clear=True,healthy=True,feedback_reconciled=True)


def evidence(glass, owner, weather, plant, initial, fabrics, *, pct=50, manual=()):
    start = weather[0].origin
    ids = [x.shade_id for x in glass.apertures]
    expiry = (start+timedelta(minutes=15)).isoformat()
    members = {x.shade_id:member(x,start,pct,x.shade_id in manual) for x in glass.apertures}
    policy = dict(schema='earthship-household-advice-policy/v1',version='fixture',timezone='America/Denver',
                  valid_until=expiry,comfort_min_f=70.,comfort_max_f=76.,review_seconds=300,validity_seconds=900,
                  minimum_temperature_delta_f=.2,manual_hold_seconds=7200,energy=None,ventilation=None,
                  shades=dict(target='windows',shade_ids=ids,privacy_required=True))
    experiment = identity(dict(weather=weather_digest(weather),plant=asdict(plant),
                               initial=asdict(initial),fabrics=[asdict(f) for f in fabrics]))
    return dict(scope='local_simulation',issue_id=identity(dict(weather=[w.resource_id for w in weather])),
                experiment=experiment, origin=start.isoformat(), known_at=start.isoformat(), valid_until=expiry,
                owner=owner,members=members,policy=policy)


def sky(glass, kind):
    """Synthetic optical paths only. Real history uses the source Astro bins."""
    summer = kind=='summer'
    late = kind=='night'
    t = START if not summer else datetime(2026,6,21,18,tzinfo=timezone.utc)
    if late:
        t += timedelta(hours=11)
    periods = []
    for i in range(288):
        h = (i+.5)/12
        phase = ((h+(11 if late else 7 if summer else 0))%24)/(14 if summer else 9)
        sun = sin(phase*pi) if 0<=phase<=1 else 0.
        el, az = (68 if summer else 30)*sun, min(290,95+155*phase)
        cloudy = kind=='cloud' and h>=.5
        beam, diffuse = (0.,88.*sun) if cloudy else (850. if sun else 0.,65.*sun)
        local = Irradiance(diffuse+beam*sin(el*pi/180),beam,diffuse)
        flux = collect(glass,transpose(local,el,az,glass.plane))
        outside = 28.+8*sun if summer else (-7.+11*sun if kind=='cold' else -9. if late else 9.+7*sun)
        periods.append(Period(flux,outside,outside,.15))
    return Weather(t,identity(dict(fixture=kind,values=[asdict(x) for x in periods])),tuple(periods))


def brief(case):
    return {k:v for k,v in case.items() if k not in ('position_evidence','alternatives')} | {
        'shortlist':case['alternatives'][:2]}


def examples():
    return {
        'cold_morning': ('all',('cold',), State(16.,16.),0),
        'warm_mass': ('all',('clear',),State(26.,27.),100),
        'moving_cloud': ('all',('clear','cloud'),State(22.,22.),50),
        'summer_afternoon': ('all',('summer',),State(27.,26.),100),
        'night_insulation': ('all',('night',),State(20.,19.),100),
        'excluded_group': ('private',('clear',),State(26.,27.),100),
        'manual_move': ('all',('clear',),State(26.,27.),100),
        'unknown_reference': ('all',('clear',),State(26.,27.),None),
        'uncommissioned': ('current',('clear',),State(26.,27.),100),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cases', choices=list(examples()),nargs='+')
    args = p.parse_args()
    deadline = perf_counter()+24
    def guard():
        if perf_counter() >= deadline:
            raise TimeoutError('local study budget exceeded')
    glass = glass_config()
    policies = snapshots()
    for name in args.cases:
        owner,weather,initial,pct = examples()[name]
        skies = [sky(glass,k) for k in weather]
        manual = ('shade-11',) if name=='manual_move' else ()
        e = evidence(glass,policies[owner],skies,PLANT,initial,FABRICS,pct=pct,manual=manual)
        if name=='excluded_group':
            e['members']['shade-2']['healthy'] = False
        if name=='manual_move':
            x = glass.apertures[10]
            e['members'][x.shade_id] = member(x,skies[0].origin,30,True)
        result = study(glass,e,LIMITS,skies,FABRICS,PLANT,initial,now=e['origin'],guard=guard)
        print(canonical(dict(case=name,simulation=brief(result))).decode(),flush=True)


if __name__ == '__main__':
    main()
