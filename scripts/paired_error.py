"""Bounded, retrospective supplement to the existing comparison owner.

An episode is a connected time interval or a declared continuous weather spell.
Identify those components before any outcome filtering. The resulting interval
measures sampling variation across retained groups, not sensor uncertainty or a
weather forecast's confidence. No promotion path exists here.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from math import ceil, fsum, isfinite, sqrt
from random import Random
from statistics import fmean

from household.codec import identity
from household.learning import score_candidate

SEED = 20261230
DRAWS = 2000
MAX_TARGETS = 732


@dataclass(frozen=True)
class Target:
    key: str
    start: datetime
    end: datetime
    measured: float | None
    reference: float | None
    proposed: float | None
    regime: str = 'unknown'
    spell: str | None = None


def _inst(t):
    if not isinstance(t, datetime) or t.utcoffset() is None:
        raise ValueError('explicit target offset required')
    return t.timestamp()


def _episodes(rows):
    """Join touching windows too. A weather spell may connect disjoint windows."""
    if not 1 <= len(rows) <= MAX_TARGETS:
        raise ValueError('bounded cohort required')
    ids = set()
    spells = {}
    for r in rows:
        for key in (r.key, r.regime, r.spell if r.spell is not None else 'unknown'):
            if type(key) is not str or not 1 <= len(key.strip()) <= 128:
                raise ValueError('explicit bounded episode metadata required')
        if r.key in ids or _inst(r.start) > _inst(r.end):
            raise ValueError('unique scheduled target and ordered interval required')
        ids.add(r.key)
        for v in (r.measured, r.reference, r.proposed):
            if v is not None and (type(v) not in (float,int) or not isfinite(v) or abs(v)>1e12):
                raise ValueError('bounded physical measurement or explicit gap required')
        if r.spell is not None:
            # A spell spans all intervening scheduled targets, including gaps.
            spells[r.spell] = _inst(r.start)

    groups, until = {}, None
    for r in rows:
        start = _inst(r.start)
        if until is None or start > until:
            group = r.key
            until = start
        until = max(until, _inst(r.end), spells.get(r.spell, start))
        groups[r.key] = group
    return groups


def _q(values, p):
    return sorted(values)[ceil(p*len(values))-1]


def _variation(blocks):
    if not blocks:
        return dict(blocks=0, improvement=None, interval=None, leave_one_out=None)
    gains = [fmean(v) for v in blocks.values()]
    n = len(gains)
    result = dict(blocks=n, improvement=fmean(gains), interval=None, leave_one_out=None)
    if n >= 2:
        rng = Random(SEED)
        draws = [fmean(rng.choices(gains, k=n)) for _ in range(DRAWS)]
        low, high = _q(draws,.025), _q(draws,.975)
        total = fsum(gains)
        result.update(interval=[low,high], leave_one_out=[(total-max(gains))/(n-1),
                                                          (total-min(gains))/(n-1)])
    return result


def _directional(values):
    if not values:
        return None
    return dict(rmse=sqrt(fmean(e*e for e in values)),
                over_p90=_q([max(0.,e) for e in values],.9),
                under_p90=_q([max(0.,-e) for e in values],.9),
                worst_over=max(0.,max(values)), worst_under=max(0.,-min(values)))


def paired(name, cohort, *, floor):
    """One comparison on one physical boundary and lead. Every scheduled row counts."""
    if type(floor) not in (float,int) or not isfinite(floor) or floor <= 0:
        raise ValueError('predeclared positive floor required')
    if type(name) is not str or not 1 <= len(name.strip()) <= 128 or not 1 <= len(cohort) <= MAX_TARGETS:
        raise ValueError('bounded named target required')
    rows = sorted(cohort, key=lambda x: (_inst(x.start), x.key))
    groups = _episodes(rows)
    a, b, table = {}, {}, []
    blocks = defaultdict(list)
    left, right = [], []
    scheduled = defaultdict(int)
    counts = defaultdict(int)
    for r in rows:
        a[r.key], b[r.key] = r.reference, r.proposed
        table.append(dict(row_id=r.key, target=r.measured, episode_id=groups[r.key], regime=r.regime,
                          start=r.start, end=r.end, spell=r.spell))
        scheduled[r.regime] += 1
        for k in ('measured','reference','proposed'):
            counts[k] += int(getattr(r,k) is not None)
        if None in (r.measured, r.reference, r.proposed):
            continue
        left.append(r.reference-r.measured)
        right.append(r.proposed-r.measured)
        blocks[groups[r.key]].append(abs(left[-1])-abs(right[-1]))
    meta = dict(target=name, rows=table, classification='retrospective')
    # Do not attest a freeze, resource admission or causal independence here.
    criteria = dict(target=name, policy_id='development-20261230', fixed_before_evaluation=False,
                    minimum_episodes=30, minimum_improvement=floor, tail_non_regression=0.,
                    coverage_floor=.9, resource_limit_passed=False)
    base = score_candidate(baseline=a,candidate=b,
                           dataset_manifest=dict(meta,dataset_id=identity([meta,a,b])),
                           evaluation_policy=criteria,include_bias=True)
    estimate = _variation(blocks)
    if base['matched_count'] != len(left) or base['independent_episode_count'] != len(blocks):
        raise ValueError('comparison owners disagree')
    slices = base['slices']
    return dict(target=name, scheduled=len(rows), available=dict(counts), matched=len(left),
                slices={k:dict(scheduled=n,**slices.get(k,dict(count=0))) for k,n in scheduled.items()},
                coverage=base['coverage'], owner=base['comparison_id'], unavailable=base['excluded'],
                reference=dict(mae=base['baseline_mae'], bias=base['baseline_bias'], tails=_directional(left)),
                proposed=dict(mae=base['candidate_mae'], bias=base['candidate_bias'], tails=_directional(right)),
                grouped=estimate, practical_floor=floor, promotion_allowed=False, decision=base['decision'],
                independence_verified=False)
