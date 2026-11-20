#!/usr/bin/env python3
"""Compare a fixed, originally retained load candidate with one literal AC meter day."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.codec import canonical, identity, loads
from household.demand_day_evaluation import evaluate_candidate_day
from household.multiday_replay import replay_retained_candidate
from household.state_storage import read_private_file
from household_ac_load_store import _read_day


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('owner','marker','day-source'):
        parser.add_argument('--'+name,type=Path,required=True)
    for name in ('marker-sha256','day-source-sha256','cutoff'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args()
    day,raw=_read_day(args.day_source)
    if sha256(raw).hexdigest()!=args.day_source_sha256:
        raise ValueError('fixed original AC day required')
    with TemporaryDirectory() as scratch:
        replay=replay_retained_candidate(owner_store=args.owner,marker_path=args.marker,
            marker_sha256=args.marker_sha256,interpreter=sys.executable,scratch=Path(scratch),guard=lambda:None)
    data=read_private_file(args.marker,32768)[0]
    if sha256(data).hexdigest()!=args.marker_sha256:
        raise ValueError('original retention marker changed')
    marker=loads(data)
    receipt=loads(read_private_file(Path(marker['receipt_path']),2*1024**2)[0])
    package=loads(read_private_file(Path(marker['runtime_source_path']),16*1024**2)[0])
    score=evaluate_candidate_day(marker,receipt,package,store=args.owner,source=day,cutoff=args.cutoff)
    body=dict(schema='earthship-replayed-inverter-day/v1',forecast_replay=replay,assessment=score,
        marker_sha256=args.marker_sha256,day_file_sha256=args.day_source_sha256)
    print(canonical({**body,'comparison_id':identity(body)}).decode())


if __name__=='__main__':
    main()
