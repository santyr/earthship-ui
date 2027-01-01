"""Produce one private retrospective view using only a published checkpoint.

This offline command has no latest pointer, output path, scheduler, promotion or
actuation branch. Select yesterday by local calendar date, never by 24h age.
"""
from pathlib import Path
import argparse
import os

from household.codec import canonical
from household.decision_day import choose, yesterday, produce as build
from review_decision import trace_issue

__all__ = ('choose', 'yesterday', 'produce')


def produce(store, folders, later_state_id, *, guard):
    def replay(*args, **kwargs):
        return trace_issue(*args, **kwargs, reconstruct=True)
    return build(store, folders, later_state_id, guard=guard, read_decision=replay)


if __name__ == '__main__':
    from household_cycle_pressure import PublicationHeadroom
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('store', type=Path)
    p.add_argument('later_state')
    p.add_argument('thermal', type=Path)
    p.add_argument('energy', type=Path)
    args = p.parse_args()
    paths = {'shared_thermal': args.thermal, 'shared_energy': args.energy}
    if not all(os.statvfs(port).f_flag & os.ST_RDONLY for port in (args.store, *paths.values())):
        raise ValueError('mount original observation, forecast and score stores read-only')
    value = produce(args.store, paths, args.later_state, guard=PublicationHeadroom().check)
    print(canonical(value).decode())
