#!/usr/bin/env python3
"""Verify the compact applied report against its full persisted production input."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'openhab/scripts'))
from household.state_storage import read_private_file
from weather_learning.contracts import canonical, identity, instant


def verified_body(report):
    body = {key: value for key, value in report.items() if key != 'report_sha256'}
    if identity(body) != report.get('report_sha256'):
        raise ValueError('report checksum differs')
    return body


def verify(outer, production):
    verified_body(outer)
    aggregate = verified_body(production)
    compact = verified_body(outer['production_models'])
    if (outer['schema'] != 'earthship-weathernext-weather-performance/v2'
            or production['schema'] != 'earthship-production-weather-performance/v1'
            or production['status'] != 'applied'):
        raise ValueError('applied weather performance reports required')
    for field in ('schema', 'status', 'generated_at', 'valid_until', 'scope_sha256',
                  'completed_scores', 'pending', 'expired', 'prepared_not_confirmed', 'withheld'):
        if compact[field] != production[field]:
            raise ValueError(f'production and compact reports differ on {field}')
    assessed = instant(compact['generated_at'])
    if not instant(outer['generated_at']) <= assessed <= instant(compact['completed_at']):
        raise ValueError('assessment and completion clocks out of order')
    if instant(compact['valid_until']) <= assessed:
        raise ValueError('invalid original assessment expiry')
    shared = compact['shared_weather']
    attempts = (production['observations_attempted'], shared['observations_attempted'])
    if any(type(n) is not int or n < 0 for n in attempts) or sum(attempts) > 48:
        raise ValueError('observation attempt count outside budget')
    if sum(attempts) != compact['observations_attempted']:
        raise ValueError('combined attempt count differs')
    aggregate.update(shared_weather=shared, completed_at=compact['completed_at'],
                     observations_attempted=sum(attempts))
    if identity(aggregate) != compact['source_report_sha256']:
        raise ValueError('original combined report checksum differs')
    return dict(revision=outer['code_revision'], assessed_at=compact['generated_at'],
                completed_at=compact['completed_at'], source_report_sha256=identity(aggregate),
                shared_scores=shared['completed_scores'], recovery=shared['recovery'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    directory = parser.parse_args().directory
    def read(name):
        return json.loads(read_private_file(directory / name, 1024 * 1024)[0])
    print(canonical(verify(read('weather-performance.json'), read('production-performance.json'))).decode())
