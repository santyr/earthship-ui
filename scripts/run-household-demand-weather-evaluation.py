#!/usr/bin/env python3
"""Evaluate original shared forecast weather alongside the selected hourly AC prediction."""
import argparse
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import os
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.codec import canonical, identity
from household.demand_weather_evaluation import read_demand_weather_targets, summarize_weather_targets
from household.shared_energy_schedule import INDEX_MAX, _index
from household.state_fields import clock
from household.state_storage import read_private_file, require_private_directory
from household_ac_load_store import _immutable


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ('index-snapshot','shared-store','outcomes','output'):
        parser.add_argument('--'+flag,type=Path,required=True)
    for flag in ('index-sha256','cutoff','start','end'):
        parser.add_argument('--'+flag,required=True)
    parser.add_argument('--weather-candidate', action='store_true',
        help='also evaluate the weather-conditioned candidate on prospective targets')
    parser.add_argument('--energy-context', action='store_true',
        help='include original inverter AC and selected target-window array PV inputs')
    args=parser.parse_args()
    start,end,cutoff=map(clock,(args.start,args.end,args.cutoff))
    if (not start < end <= cutoff or end-start > timedelta(days=21) or
            any(t!=t.replace(minute=0,second=0,microsecond=0) for t in (start,end))):
        raise ValueError('bounded complete UTC issue-hour window required')
    source=read_private_file(args.index_snapshot,INDEX_MAX)
    if sha256(source[0]).hexdigest()!=args.index_sha256:raise ValueError('fixed original index required')
    index=_index(args.index_snapshot,args.shared_store,cutoff)
    if read_private_file(args.index_snapshot,INDEX_MAX)!=source:raise ValueError('original index changed')
    deadline=time.monotonic()+240
    def guard():
        if time.monotonic()>deadline:raise TimeoutError('bounded demand weather evaluation elapsed')
    rows=[];missing=[];unscored=[]
    t=start
    while t<end:
        guard()
        key=t.isoformat()
        ref=index['origins'].get(key)
        if ref is None: missing.append(key)
        elif ref['score_file_sha256'] is None: unscored.append(key)
        else:rows.append(read_demand_weather_targets(args.outcomes,args.shared_store,ref,cutoff=args.cutoff,guard=guard,energy_context=args.energy_context))
        t+=timedelta(hours=1)
    body=dict(schema='earthship-demand-weather-evaluation/v1',start=args.start,end=args.end,cutoff=args.cutoff,
        original_index_sha256=args.index_sha256,missing_issue_hours=missing,unscored_issue_hours=unscored,
        confirmed_origins=rows,metrics=summarize_weather_targets(rows),
        weather_basis='one original forecast point in (target_start,target_end], cloud percent and native daylight',
        error_basis='selected predicted minus observed AC kWh on identical covered subintervals',
        behavior='unknown',action_effect_qualified=False,model_selection_changed=False,automatic_actuation=False)
    if args.weather_candidate:
        from household.demand_weather_candidate import compare_weather_candidate
        body['schema'] = 'earthship-demand-weather-evaluation/v2'
        body['weather_candidate'] = compare_weather_candidate(rows)
    if args.energy_context:
        body['schema'] = 'earthship-demand-weather-evaluation/v3'
    report={**body,'report_id':identity(body)}
    raw=canonical(report)
    if len(raw)>4*1024**2:raise ValueError('bounded demand weather report required')
    os.umask(0o077)
    args.output.mkdir(mode=0o700,parents=True,exist_ok=True)
    require_private_directory(args.output)
    _immutable(args.output/(report['report_id']+'.demand-weather.json'),raw)
    print(report['report_id'],len(rows),'scored origins;',len(unscored),'awaiting score;',len(missing),'missing')


if __name__=='__main__':
    main()
