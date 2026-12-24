"""Read-only summary of verified multiday outcome batches, with no selection authority."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from math import ceil, isfinite
from pathlib import Path
from statistics import mean

LEADS = (24, 48, 72)


def stamp(text):
    value = datetime.fromisoformat(text.replace('Z', '+00:00'))
    if value.utcoffset() is None:
        raise ValueError('offset timestamp required')
    return value.astimezone(timezone.utc)


def read_part(path, digest):
    with path.open('rb') as stream:
        raw = stream.read(16 * 1024**2 + 1)
    if len(raw) > 16 * 1024**2 or sha256(raw).hexdigest() != digest:
        raise ValueError('batch size or digest differs')
    return json.loads(raw)


def ordered(parts, pin, *, requested_slice=False):
    rows = []
    total = None
    for part in parts:
        if total is None:
            total = part['total']
        if (part['pin'] != pin or part['total'] != total or type(total) is not int
                or not 1 <= total <= 4096 or part['lo'] != len(rows)
                or type(part['hi']) is not int or not len(rows) < min(part['hi'], total)
                or part['hi'] > (4096 if requested_slice else total)
                or len(part['details']) != min(part['hi'], total) - len(rows)):
            raise ValueError('inconsistent schedule batch')
        rows.extend(part['details'])
    if not rows or len(rows) != total or len({stamp(r['origin']) for r in rows}) != total:
        raise ValueError('incomplete or repeated forecast origins')
    if [r['key'] for r in rows] != sorted({r['key'] for r in rows}):
        raise ValueError('expected unique ordered schedule identities')
    return sorted(rows, key=lambda r: stamp(r['origin']))


def metrics(samples):
    if not samples:
        return None
    error = [x['multiday_nominal'] for x in samples]
    hold = [x['hold_initial_soc'] for x in samples]

    def p90(values):
        return sorted(map(abs, values))[ceil(.90 * len(values)) - 1]

    return dict(n=len(samples), mae=mean(map(abs, error)), bias=mean(error),
                hold_mae=mean(map(abs, hold)), p90=p90(error), hold_p90=p90(hold),
                worse_than_hold=sum(abs(a) > abs(b) for a, b in zip(error, hold, strict=True)),
                minimum_observed=min(x['actual'] for x in samples))


def validate_pair(row, point):
    actual = point['actual']
    if (any(type(x) not in (int, float) or not isfinite(x) or not 0 <= x <= 100
            for x in (actual, point['forecast'], row['initial']))
            or point['forecast'] - actual != point['multiday_nominal']
            or row['initial'] - actual != point['hold_initial_soc']):
        raise ValueError('paired charge errors differ')
    return actual


def sensitivity(rows, hours, at):
    """Compare one frozen alternative with the issued forecast on identical endpoints."""
    seen, missing = set(), Counter()
    pairs, changes, adjusted = [], [], []
    for row in rows:
        origin = stamp(row['origin'])
        if origin in seen or origin > at:
            raise ValueError('repeated or future issue')
        seen.add(origin)
        point = row['scores'].get(str(hours), {})
        if point.get('soc') != 'scored':
            missing[point.get('soc_reason') or point.get('soc', 'no_report')] += 1
            continue
        if not origin + timedelta(hours=hours) <= stamp(row['assessed']) <= at:
            raise ValueError('outcome outside assessment window')
        actual = validate_pair(row, point)
        value = point.get('alternate')
        if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 100:
            raise ValueError('missing or invalid alternate prediction')
        error = value - actual
        pairs.append(point)
        adjusted.append(dict(point, multiday_nominal=error))
        changes.append(abs(error) - abs(point['multiday_nominal']))
    return dict(issued=metrics(pairs), alternate=metrics(adjusted), missing=dict(missing),
                better=sum(d < 0 for d in changes), worse=sum(d > 0 for d in changes),
                tied=changes.count(0))


def spaced_origins(origins, hours, at):
    # Select the first issue after each complete elapsed window before testing
    # outcome coverage. A shared endpoint is still an overlap.
    if hours not in LEADS:
        raise ValueError('unsupported lead')
    previous_end = None
    for origin in origins:
        target = origin + timedelta(hours=hours)
        if target <= at and (previous_end is None or origin > previous_end):
            yield origin
            previous_end = target


def review(rows, at):
    origins = [stamp(row['origin']) for row in rows]
    if any(a >= b for a, b in zip(origins, origins[1:])):
        raise ValueError('strict chronological issue order required')
    targets = {}
    panels = {}
    for hours in LEADS:
        pairs, disjoint, recent = [], [], []
        missing = Counter()
        chosen = set(spaced_origins(origins, hours, at))
        first_target, first_assessment = {}, {}
        support = Counter(first_in_cohort=0, target_not_prior=0, assessment_not_prior=0, assessed_prior=0)
        mature = 0
        for row in rows:
            origin = stamp(row['origin'])
            target = origin + timedelta(hours=hours)
            point = row['scores'].get(str(hours), {})
            scored = point.get('soc') == 'scored'
            if scored and not target <= stamp(row['assessed']) <= at:
                raise ValueError('outcome outside assessment window')
            if target > at:
                continue
            mature += 1
            if not scored:
                missing[point.get('soc_reason') or point.get('soc', 'no_report')] += 1
                continue
            actual = validate_pair(row, point)
            # Final archived assessments may arrive out of order. An earlier
            # target alone does not establish that its score was available.
            cohort = row.get('cohort')
            if not isinstance(cohort, str) or not cohort.strip():
                raise ValueError('scored endpoint needs a cohort')
            if cohort not in first_target:
                support['first_in_cohort'] += 1
            elif first_target[cohort] >= origin:
                support['target_not_prior'] += 1
            elif first_assessment[cohort] >= origin:
                support['assessment_not_prior'] += 1
            else:
                support['assessed_prior'] += 1
            first_target.setdefault(cohort, target)
            assessed = stamp(row['assessed'])
            first_assessment[cohort] = min(assessed, first_assessment.get(cohort, assessed))
            if target in targets and targets[target]['actual'] != actual:
                raise ValueError('conflicting battery observations at one target')
            targets[target] = point  # ascending leads retain the longest scored lead
            pairs.append(point)
            if origin in chosen:
                disjoint.append(point)
            if target > at - timedelta(days=7):
                recent.append(point)
        panels[str(hours)] = dict(mature=mature, missing=dict(missing), all=metrics(pairs),
                                  disjoint_selected=len(chosen), disjoint=metrics(disjoint),
                                  last_seven_days=metrics(recent), prior_support=dict(support))
    return dict(schema='multiday-score-review/v1', by_lead=panels, longest=metrics(list(targets.values())),
                origins=len(rows), cohorts=len({r['cohort'] for r in rows if 'cohort' in r}),
                promotion_allowed=False, automatic_actuation=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--requested-slice', action='store_true',
                        help='Allow a verified final batch whose requested stop exceeds the schedule size.')
    parser.add_argument('--schedule-sha256', required=True)
    parser.add_argument('--at', required=True)
    parser.add_argument('--part', action='append', nargs=2, metavar=('FILE', 'SHA256'), required=True)
    args = parser.parse_args()
    pin = dict(at=args.at, digest=args.schedule_sha256)
    parts = (read_part(Path(name), digest) for name, digest in args.part)
    result = review(ordered(parts, pin, requested_slice=args.requested_slice), stamp(args.at))
    print(json.dumps(dict(result, pin=pin), sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
