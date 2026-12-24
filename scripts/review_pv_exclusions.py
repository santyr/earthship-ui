"""Summarize retained five-minute PV audit rows without selecting training labels."""
from collections import Counter
from datetime import datetime, timedelta
from math import isfinite
import json
import sys

FLAGS = ('high_soc', 'low_input', 'output_limit', 'no_net_charge')


def validated_hours(lines):
    """Read complete, already coverage-qualified UTC hours from one audit."""
    groups = {}
    for line in lines:
        if len(line) > 4096:
            raise ValueError('oversized row')
        row = json.loads(line)
        start = datetime.fromisoformat(row['start'])
        issue = datetime.fromisoformat(row['issue'])
        hour = start.replace(minute=0)
        if (start.utcoffset() != timedelta(0) or issue.utcoffset() != timedelta(0)
                or start.minute % 5 or start.second or start.microsecond or issue > hour):
            raise ValueError('expected timely issue and aligned UTC interval')
        gates = row['gates']
        if set(gates) != set(FLAGS) or any(type(v) is not bool for v in gates.values()):
            raise ValueError('invalid gate record')
        for key in ('seconds', 'forecast', 'input_w'):
            value = row[key]
            if type(value) not in (float, int) or not isfinite(value) or value < 0:
                raise ValueError('invalid measurement')
        if not 285 <= row['seconds'] <= 300:
            raise ValueError('requires coverage-qualified intervals')
        if hour not in groups and len(groups) >= 24 * 31:
            raise ValueError('use a smaller review window')
        original, slots = groups.setdefault(hour, (issue, {}))
        if original != issue or start in slots:
            raise ValueError('duplicate interval or conflicting issue')
        slots[start] = row
    if not groups or any(len(slots) != 12 for _, slots in groups.values()):
        raise ValueError('complete hours required')
    return groups


def review(lines):
    groups = validated_hours(lines)
    rows = [row for _, slots in groups.values() for row in slots.values()]
    counts = Counter('+'.join(f for f in FLAGS if r['gates'][f]) or 'eligible' for r in rows)
    seconds = sum(r['seconds'] for r in rows)
    return dict(hours=len(groups), combinations=dict(counts),
                excluded_only_by={f: counts[f] for f in FLAGS},
                covered_seconds=seconds,
                weighted_w={k: sum(r[k]*r['seconds'] for r in rows)/seconds
                            for k in ('forecast', 'input_w')})


def bounded_lines(stream):
    while line := stream.readline(4097):
        yield line


if __name__ == '__main__':
    try:
        print(json.dumps(review(bounded_lines(sys.stdin.buffer)), allow_nan=False))
    except (ValueError, KeyError, TypeError, OverflowError):
        sys.exit('Invalid PV audit input')
