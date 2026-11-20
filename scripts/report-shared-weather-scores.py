#!/usr/bin/env python3
"""Compare confirmed household weather scores for one immutable scoring scope."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'openhab/scripts'))
from weather_learning.contracts import canonical, digest, identity
from weather_learning.production_reporting import MAX_RECORDS, summarize_shared_weather_scores


def retained_scores(db, scope):
    # LEFT JOIN keeps broken target or emission references visible to validation.
    rows = db.execute("""
        SELECT s.body, s.id, t.row, t.emission, t.kind, t.start, t.target, e.issue
        FROM shared_weather_scores s
        LEFT JOIN shared_weather_targets t ON t.id = s.id
        LEFT JOIN shared_weather_emissions e ON e.id = t.emission
        WHERE s.scope = ? ORDER BY s.id LIMIT ?
    """, (scope, MAX_RECORDS + 1))
    for body, key, row, emission, kind, start, end, issue in rows:
        score = json.loads(body)
        expected = identity(dict(issue=issue, row=row, policy=score['score_policy_id']))
        forecast = score['forecast']
        if (key != expected or issue != score['issue_sha256'] or row != score['row_sha256']
                or emission != score['emission_id']
                or (kind, start, end) != (forecast['kind'], forecast['target_start'], forecast['target_end'])):
            raise ValueError('stored score and original registered target differ')
        yield score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--scope', required=True)
    args = parser.parse_args()
    digest(args.scope)
    policy = json.loads((ROOT / 'docs/operations/weathernext3-capabilities/marginal-calibration-protocol.json').read_bytes())
    with closing(sqlite3.connect(args.database.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        result = summarize_shared_weather_scores(retained_scores(db, args.scope), policy=policy)
    print(canonical(dict(scope=args.scope, comparison=result)).decode())


if __name__ == '__main__':
    main()
