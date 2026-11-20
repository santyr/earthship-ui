#!/usr/bin/env python3
"""Evaluate a private, owner-declared AC demand what-if against a saved shared state."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.codec import canonical, loads
from household.demand_scenario import evaluate_demand_scenario
from household.state_contracts import MAX_STATE_BYTES
from household_observation import _private_file


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state',type=Path,required=True,help='Original private shared-state JSON')
    parser.add_argument('--what-if',type=Path,required=True,help='Private JSON containing assumptions and adjustments')
    parser.add_argument('--at',required=True,help='Original evaluation timestamp with UTC offset')
    args=parser.parse_args()
    state=loads(_private_file(args.state,MAX_STATE_BYTES)[0])
    what_if=loads(_private_file(args.what_if,65536)[0])
    if set(what_if)!={'assumptions','adjustments'}:
        raise ValueError('exact assumptions and adjustments required')
    result=evaluate_demand_scenario(state,now=args.at,**what_if)
    sys.stdout.buffer.write(canonical(result)+b'\n')


if __name__=='__main__':
    main()
