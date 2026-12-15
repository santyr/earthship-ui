"""Versioned hourly wind observations from persisted station receiver snapshots."""
import hashlib
import json
from datetime import timedelta
from uuid import UUID

from .contracts import finite, identity, instant
from .evidence import utc
from .weather_response import wind_hour

ITEM = 'WeatherStation_Quality_JSON'
FIELD = 'AmbientWeatherWS2902A_WindSpeed'
CARRY = timedelta(seconds=120)
POLICY_ID = identity(dict(schema='earthship-station-wind-policy/v1', item=ITEM,
    field=FIELD, source_schema='earthship-station-ingestion/v2', source_unit='mph',
    unit='m_s', support='from_receiver_time_through_next_sample_or_original_expiry',
    unavailable='end_support_at_last_fresh_poll', multiple_stream_epochs='withhold',
    minimum_covered_seconds=3420, max_carry_seconds=120, acquisition_days=7))


def require_ordered_polls(first_raw, next_raw, stored):
    """Resolve a JDBC millisecond collision only for the same fresh wind sample.

    The receiver stamps polls at higher precision. Retain each raw row, in the
    supplied order, without moving a sample time or extending its expiry.
    """
    def reject():
        raise ValueError('station history page is unordered or has conflicting polls')
    if (not isinstance(first_raw, str) or not isinstance(next_raw, str)
            or first_raw == next_raw or len(first_raw) > 65536 or len(next_raw) > 65536):
        reject()
    try:
        first, second = map(json.loads, (first_raw, next_raw))
        if not instant(first['generatedAt']) < instant(second['generatedAt']) <= stored:
            reject()
        def wind(state):
            reading = state['fields'][FIELD]
            if (state['schema'] != 'earthship-station-ingestion/v2'
                    or reading['role'] != 'outdoor' or reading['status'] != 'fresh'
                    or reading['radioDecodedAt'] is None):
                reject()
            return state['streamEpoch'], state['flat'][FIELD], reading
        if wind(first) != wind(second):
            reject()
    except (TypeError, KeyError, AttributeError, json.JSONDecodeError):
        reject()


def station_wind_hour(rows, *, start, acquired_at):
    """Consume ordered (JDBC timestamp, exact persisted JSON text) pairs once."""
    start, acquired = utc(start), utc(acquired_at)
    end = start + timedelta(hours=1)
    if start != start.replace(minute=0, second=0, microsecond=0) or not end <= acquired <= end + timedelta(days=7):
        raise ValueError('eligible complete UTC station wind hour required')

    return dict(schema='earthship-station-wind-hour/v1', acquired_at=acquired.isoformat(),
                **measure_station_wind_hour(rows, start=start))


def measure_station_wind_hour(rows, *, start):
    """Reconstruct original support without granting timely acquisition."""
    start = utc(start)
    end = start + timedelta(hours=1)
    if start != start.replace(minute=0, second=0, microsecond=0):
        raise ValueError('complete UTC station wind hour required')
    events = {}
    first_epoch = None
    mixed = False
    previous_raw = None
    previous_stored = previous_generated = last_sample = None
    unavailable_since = None
    receipt_hash = hashlib.sha256()
    count = size = samples = 0

    for stamp, raw in rows:
        count += 1
        if count > 8192 or not isinstance(raw, str) or len(raw) > 65536:
            raise ValueError('bounded station snapshots required')
        encoded = raw.encode()
        size += len(encoded)
        if len(encoded) > 65536 or size > 64 * 1024**2:
            raise ValueError('station snapshot byte limit exceeded')
        stored = instant(stamp)
        if not start - CARRY <= stored < end or previous_stored is not None and stored < previous_stored:
            raise ValueError('ordered original station JDBC window required')
        if stored == previous_stored:
            require_ordered_polls(previous_raw, raw, stored)
        previous_raw = raw
        previous_stored = stored
        receipt_hash.update(json.dumps([stamp, hashlib.sha256(encoded).hexdigest()]).encode() + b'\n')
        state = json.loads(raw)
        if not isinstance(state, dict) or state.get('schema') != 'earthship-station-ingestion/v2':
            raise ValueError('original station snapshot required')
        epoch = state['streamEpoch']
        if not isinstance(epoch, str) or len(epoch) != 36 or str(UUID(epoch)) != epoch:
            raise ValueError('original station stream epoch required')
        if first_epoch is None:
            first_epoch = epoch
        mixed |= epoch != first_epoch
        generated = instant(state['generatedAt'])
        if generated > stored or previous_generated is not None and generated < previous_generated:
            raise ValueError('unordered station generation clock')
        flat = state['flat'][FIELD]
        reading = state['fields'].get(FIELD)
        if reading is not None and (not isinstance(reading, dict) or reading.get('role') != 'outdoor'
                                    or reading.get('status') not in ('fresh', 'stale')):
            raise ValueError('unexpected station wind status or role')
        if reading is None or reading['status'] == 'stale' or reading.get('radioDecodedAt') is None:
            if (reading is None or reading.get('status') == 'stale') and flat is not None:
                raise ValueError('unavailable wind has a projected value')
            if last_sample is not None and unavailable_since is None:
                # Retirement can occur between polls. Only the preceding fresh
                # poll establishes that its sample remained valid at that time.
                cutoff = min(last_sample[2], previous_generated)
                events[cutoff] = None
            unavailable_since = generated
        else:
            at, radio, until = (instant(reading[key]) for key in ('receivedAt', 'radioDecodedAt', 'validUntil'))
            value = reading['value']
            if (not finite(value) or not finite(flat) or not 0 <= value <= 112 or flat != value
                    or not at <= generated < until <= min(at, radio) + CARRY or radio > at + timedelta(seconds=5)):
                raise ValueError('station wind clocks or measurement differ')
            sample = (at, radio, until, value, epoch)
            if sample != last_sample:
                if last_sample is not None and (at <= last_sample[0] or epoch == last_sample[4] and radio <= last_sample[1]):
                    raise ValueError('conflicting or regressed station wind sample')
                if last_sample is not None and previous_generated is not None and at < previous_generated:
                    raise ValueError('new sample predates preceding station poll')
                if unavailable_since is not None and at < unavailable_since:
                    raise ValueError('station sample predates observed unavailability')
                if last_sample is not None and last_sample[2] < at:
                    events[last_sample[2]] = None
                events[at] = value
                samples += 1
            elif unavailable_since is not None:
                raise ValueError('retired station sample reappeared')
            last_sample = sample
            unavailable_since = None
        previous_generated = generated

    if last_sample is not None:
        events[last_sample[2]] = None
    result = wind_hour([] if mixed else sorted(events.items()), start=start)
    reason = 'mixed_stream_epochs' if mixed else 'insufficient_coverage' if result['mean_m_s'] is None else None
    return dict(observation_policy_sha256=POLICY_ID,
                target_start=start.isoformat(), target_end=end.isoformat(),
                source_item=ITEM, source_rows_sha256=receipt_hash.hexdigest(), source_rows=count,
                receiver_samples=samples, stream_epoch=None if mixed else first_epoch, withheld_reason=reason,
                **result)
