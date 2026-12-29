"""Offline coverage of queued shared targets, separate from model performance."""
from collections import Counter, defaultdict
from datetime import timedelta, timezone
from functools import lru_cache
from hashlib import sha256
from zoneinfo import ZoneInfo

from weather_learning.contracts import digest
from weather_learning.production_reporting import _entry
from .codec import identity, loads
from .state_fields import clock
from .weather_score_targets import POLICY, POLICY_ID


def queued_coverage(db, read_receipt, *, scope, first, end, cutoff, guard=lambda: None):
    """Use a read-only snapshot. Never infer as-of status from mutable retry rows.

    read_receipt(pin) supplies a decoded original confirmation. This verifies
    receipt membership, not a full replay of the publisher or queue discovery.
    """
    digest(scope)
    begin, stop, as_of = map(clock, (first, end, cutoff))
    if not begin < stop <= as_of or stop - begin > timedelta(days=31):
        raise ValueError('closed publication window of at most 31 days required')
    zone = ZoneInfo('America/Denver')
    maturity = timedelta(minutes=POLICY['maturity_minutes'])
    latest = stop + timedelta(hours=max(POLICY['offset_hours']))
    counts = Counter()
    dates = defaultdict(Counter)
    unique = defaultdict(set)
    scores, targets = sha256(), sha256()

    @lru_cache(maxsize=2048)
    def declaration(pin):
        digest(pin)
        receipt = read_receipt(pin)
        refs = receipt['score_rows']
        if (receipt['schema'] != 'earthship-confirmed-shared-weather-emission/v2'
                or receipt['emission_id'] != pin
                or identity({k:v for k,v in receipt.items() if k != 'emission_id'}) != pin
                or receipt['issued'] is not True
                or receipt['publication_target'] != 'household_shared_state'
                or receipt['score_policy_id'] != POLICY_ID
                or receipt['evaluation_population'] != POLICY['population']
                or not isinstance(refs, list) or len(refs) > 48):
            raise ValueError('original shared declaration required')
        rows = {r['row_sha256']: (r['kind'], clock(r['at'])) for r in refs}
        if len(rows) != len(refs):
            raise ValueError('duplicate declared row')
        return receipt['production_issue_id'], clock(receipt['confirmed_at']), rows

    # Queue target_end is canonical UTC, on the hour. Pad SQL boundaries
    # for fractional seconds and filter confirmation instants in Python.
    query = """SELECT t.id,t.emission,t.row,t.target,t.kind,e.issue,s.body
               FROM shared_weather_targets t
               LEFT JOIN shared_weather_emissions e ON e.id=t.emission
               LEFT JOIN shared_weather_scores s ON s.scope=? AND s.id=t.id
               WHERE t.target>=? AND t.target<=? ORDER BY t.target,t.id"""
    args = (scope, begin.astimezone(timezone.utc).replace(microsecond=0).isoformat(),
            (latest + timedelta(seconds=1)).astimezone(timezone.utc).isoformat())
    for n, record in enumerate(db.execute(query, args), 1):
        guard()
        if n > 100000:
            raise ValueError('split publication window before retrying')
        key, pin, row, target, kind, issue, body = record
        original, published, rows = declaration(pin)
        at = clock(target)
        digest(issue)
        digest(row)
        if (original != issue or rows.get(row) != (kind, at)
                or kind not in POLICY['kinds'] or published >= at
                or key != identity(dict(issue=issue, row=row, policy=POLICY_ID))):
            raise ValueError('queued target differs from original declaration')
        if not begin <= published < stop:
            continue
        targets.update(key.encode())
        status = ('immature' if as_of < at + maturity else
                  'unscored_over_seven_days' if as_of > at + timedelta(days=7)
                  else 'unscored_within_seven_days')
        if body is not None:
            score = loads(body)
            if clock(score['assessed_at']) <= as_of:
                compatible = _entry(score, shared_policy=POLICY_ID) is not None
                if ((score['issue_sha256'], score['row_sha256'], score['emission_id'],
                     clock(score['published_at']), score['forecast']['kind'],
                     clock(score['forecast']['target_end'])) != (issue, row, pin, published, kind, at)):
                    raise ValueError('score differs from queued target')
                scores.update(score['score_sha256'].encode())
                status = ('cohort_mismatch' if not compatible else
                          'raw_fallback' if score['local'] is None else 'matched')
        unique[kind, at].add(status)
        counts[status] += 1
        dates[(kind, at.astimezone(zone).date().isoformat())][status] += 1
    hours = defaultdict(Counter)
    for (kind, _), statuses in unique.items():
        outcome = ('matched' if 'matched' in statuses else
                   'raw_only' if 'raw_fallback' in statuses else
                   'incompatible_only' if 'cohort_mismatch' in statuses else
                   'immature' if 'immature' in statuses else 'unscored')
        hours[kind][outcome] += 1
    result = dict(schema='earthship-queued-shared-weather-coverage/v1',
                  scope=scope, first=first, end=end, cutoff=cutoff, score_policy_id=POLICY_ID,
                  unique_hours={k:dict(v) for k,v in hours.items()},
                  queued=sum(counts.values()), counts=dict(counts), zone=zone.key,
                  days=[dict(kind=k, date=d, counts=dict(c)) for (k,d),c in sorted(dates.items())],
                  score_digest=scores.hexdigest(), target_digest=targets.hexdigest(),
                  promotion_allowed=False, automatic_actuation=False)
    return dict(result, coverage_sha256=identity(result))
