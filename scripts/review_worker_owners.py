"""Offline attribution of managed worker scopes to sampled HOME service parents."""

from collections import defaultdict
import re


def _require(ok):
    if not ok:
        raise ValueError('inconsistent worker ownership evidence')


def _digest(s):
    return isinstance(s, str) and re.fullmatch('[a-f0-9]{64}', s)


def _count(n):
    _require(type(n) is int and 0 <= n < 2**64 - 1)
    return n


def attribute(samples, events, *, boot, begin, end):
    """Match finished scopes inside [begin, end) using integer UTC microseconds.

    The caller pins the boot at both acquisitions and resolves parent services
    from the live process tree. A systemd 'done' for a scope means it started.
    Only the separate accounting receipt supplies its final resource totals.
    """
    _require(_digest(boot) and _count(begin) < _count(end))
    _require(len(samples) <= 65536 and len(events) <= 16384)
    observations, scopes, services = defaultdict(list), defaultdict(dict), defaultdict(dict)
    invocation_units = {}
    for s in samples:
        _require(begin <= _count(s['at']) < end and _digest(s['key']))
        _count(s['cpu'])
        _count(s['peak'])
        observations[s['key']].append(s)
    for e in events:
        unit, inv, kind = e['unit'], e['invocation'], e['event']
        _require(e['boot'] == boot)
        _count(e['at'])
        if inv is not None:
            _require(_digest(inv) and invocation_units.setdefault(inv, unit) == unit)
        if _digest(unit):
            _require(kind in ('done', 'account', 'failed'))
            group = scopes[unit]
        else:
            _require(re.fullmatch('[A-Za-z0-9_.@-]+[.]service', unit))
            _require(kind in ('start', 'done', 'failed'))
            if inv is None:
                continue
            group = services[inv]
        _require(kind not in group)
        group[kind] = e

    windows = defaultdict(list)
    for inv, group in services.items():
        _require(not ('done' in group and 'failed' in group))
        finish = group.get('done') or group.get('failed')
        if finish and 'start' in group:
            start = group['start']['at']
            _require(start <= finish['at'])
            windows[finish['unit']].append((start, finish['at'], inv, finish['event']))
    for rows in windows.values():
        rows.sort()
        _require(all(a[1] <= b[0] for a, b in zip(rows, rows[1:])))

    excluded, matched = {}, []
    for key in sorted(scopes.keys() | observations.keys()):
        group = scopes[key]
        launch, receipt = group.get('done'), group.get('account')
        seen = sorted(observations[key], key=lambda s: s['at'])
        if not seen and (not launch or not begin <= launch['at'] < end):
            continue
        if not launch or not begin <= launch['at'] < end:
            excluded[key] = 'no start in window'
            continue
        if not receipt or receipt['at'] >= end or not launch['invocation']:
            excluded[key] = 'incomplete accounting'
            continue
        _require('failed' not in group and launch['invocation'] == receipt['invocation'])
        _require(launch['at'] <= receipt['at'])
        if not seen or not any(s['owner'] for s in seen):
            excluded[key] = 'no observed parent'
            continue
        owners = {tuple(s['owner']) for s in seen if s['owner']}
        _require(len(owners) == 1)
        owner, ticks = owners.pop()
        _require(ticks.isdecimal())
        _require(launch['at'] <= seen[0]['at'] <= seen[-1]['at'] <= receipt['at'])
        for a, b in zip(seen, seen[1:]):
            _require(a['at'] < b['at'] and a['cpu'] <= b['cpu'] and a['peak'] <= b['peak'])
        if 'cpu_ns' not in receipt or 'peak_bytes' not in receipt:
            excluded[key] = 'missing resource counter'
            continue
        cpu, peak = _count(receipt['cpu_ns']), _count(receipt['peak_bytes'])
        _require(cpu >= seen[-1]['cpu'] * 1000 and peak >= seen[-1]['peak'])
        candidates = [(inv, result) for start, stop, inv, result in windows[owner]
                      if start <= launch['at'] and seen[-1]['at'] <= stop]
        if not candidates:
            excluded[key] = 'no complete service interval'
            continue
        _require(len(candidates) == 1)
        inv, result = candidates[0]
        matched.append(dict(key=key, unit=owner, invocation=inv, result=result,
                            cpu_ns=cpu, peak_bytes=peak))
    return dict(matched=matched, excluded=excluded)
