"""Read one local WeatherNext collection diagnostic beside one confirmed issue."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from household.codec import canonical, loads
from household.state_confirmation import read_confirmed_state
from household.state_contracts import MAX_STATE_BYTES
from household.state_storage import read_private_file
from weather_learning.contracts import digest, instant
from weather_learning.operations import _document

BASIS = 'counted_transport_and_sdk_query_boundaries_not_eecu'


def collection(value):
    if value is None:
        return None
    counts = value['accounting']
    if (value['provider'] != 'weathernext3' or counts['request_basis'] != BASIS
            or value['status'] not in ('ARCHIVED', 'UNAVAILABLE')):
        raise ValueError('unknown WeatherNext collection or accounting basis')
    result = {key: value[key] for key in ('status', 'generated_at', 'valid_until', 'report_sha256')}
    result['request_basis'] = BASIS
    for field in ('requests', 'response_bytes'):
        number = counts[field]
        if number is not None and (type(number) is not int or not 0 <= number < 2**63):
            raise ValueError('invalid transport count')
        result[field] = number
    if value['status'] == 'ARCHIVED':
        available = instant(value['source_available_at'])
        if (not instant(value['initialized_at']) <= available <= instant(value['generated_at'])
                or not isinstance(value['run_id'], str) or not value['run_id']):
            raise ValueError('invalid original WeatherNext run')
        result.update(source_sha256=digest(value['source_sha256']),
                      source_available_at=value['source_available_at'])
    return result


def matching_profiles(weather, value):
    if not weather or not value or value['status'] != 'ARCHIVED':
        return []
    matches = []
    for key, profile in weather['detail']['profiles'].items():
        source = profile['source']
        if (profile['status'] == 'AVAILABLE' and source
                and source['snapshot_sha256'] == value['source_sha256']
                and value['source_sha256'] in weather['parent_ids']
                and source['run_id'] == value['run_id']
                and instant(source['initialized_at']) == instant(value['initialized_at'])
                and instant(source['ingestion_completed_at']) == instant(value['source_available_at'])):
            matches.append(key)
    return sorted(matches)


def inspect(store, archive, *, now, guard):
    guard()
    path = archive/'ingest-status.json'
    diagnostic = _document(path, now)
    pointer = store/'current.json'
    original = read_private_file(pointer, MAX_STATE_BYTES)
    state_id = loads(original[0])['state_id']
    marker, state = read_confirmed_state(store, state_id, guard=guard)
    if canonical(state) != original[0] or instant(marker['confirmed_at']) > now:
        raise ValueError('current state or confirmation time differs')
    forecast = state['forecast']
    value = diagnostic['value']
    result = dict(schema='earthship-weather-acquisition-audit/v1', evaluated_at=now.isoformat(),
                  state_id=state_id, bundle_id=forecast['bundle_id'] if forecast else None,
                  forecast_origin=forecast['origin'] if forecast else None,
                  forecast_valid_until=forecast['valid_until'] if forecast else None,
                  forecast_expired=now >= instant(forecast['valid_until']) if forecast else None,
                  report_status=diagnostic['status'], collection=collection(value),
                  matching_profiles=matching_profiles(forecast['weather'] if forecast else None, value),
                  requests_per_forecast=None, automatic_actuation=False)
    if (_document(path, now) != diagnostic
            or read_private_file(pointer, MAX_STATE_BYTES) != original):
        raise ValueError('collection or publication changed during audit')
    guard()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    args = parser.parse_args()
    deadline = time.monotonic() + 10

    def check():
        if time.monotonic() >= deadline:
            raise TimeoutError('acquisition audit deadline')

    report = inspect(args.store, args.archive, now=datetime.now(timezone.utc), guard=check)
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
