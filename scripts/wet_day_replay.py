"""Group verified historical rain-counter days without creating storm truth."""
from datetime import date, datetime, timedelta, timezone
from math import fsum, isfinite
import re

from review_multiday_scores import stamp

DAY = timedelta(days=1)
STEP = timedelta(minutes=5)


def _number(value, maximum=float('inf')):
    if type(value) not in (float, int) or not isfinite(value) or not 0 <= value <= maximum:
        raise ValueError('invalid measured value')
    return value


def _pin(value):
    if not re.fullmatch('[a-f0-9]{64}', value):
        raise ValueError('invalid source digest')
    return value


def _forecast(entry, start, kind):
    if entry is None:
        return None
    init, ready, ingested = (stamp(entry[k]) for k in ('init', 'ready', 'ingested'))
    if not init <= ready <= start or ready < start-DAY:
        raise ValueError('forecast outside daily decision window')
    if kind == 'recorded' and ready != ingested:
        raise ValueError('recorded ingestion clock required')
    if kind == 'backfill' and ready != init + timedelta(hours=9):
        raise ValueError('historical availability assumption differs')
    _pin(entry['pin'])
    if entry['mm'] is not None:
        _number(entry['mm'])
    return dict(entry)


def _episode(rows, left, right):
    series = [b for r in rows for b in r['bins']]
    samples = [v for b in series if b['soc'] is not None for v in b['soc']]
    summary = dict(start_utc=series[0]['start'], end_utc=series[-1]['end'], days=len(rows),
                   left_censored=left, right_censored=right,
                   rain_mm=fsum(r['rain']['rain_mm'] for r in rows),
                   rain_sources=[r['rain']['source_sha256'] for r in rows],
                   energy_sources=sorted({b['source_sha256'] for b in series}),
                   daily_forecasts=[r['forecasts'] for r in rows],
                   soc_start=series[0]['soc'][0] if series[0]['soc'] else None,
                   soc_end=series[-1]['soc'][-1] if series[-1]['soc'] else None,
                   soc_min_sample=min(samples, default=None),
                   soc_missing_bins=sum(b['soc'] is None for b in series),
                   soc_missing_s=fsum(300-b['soc_covered_seconds'] for b in series),
                   interventions='unknown', automatic_actuation=False, prospective_score=False)
    for label, field in [('pv', 'pv.output_power_w'), ('ac', 'inverter.ac_output_w')]:
        values = [b['fields'][field] for b in series]
        seconds = fsum(_number(v['covered_seconds'], 300) for v in values)
        summary[label+'_missing_s'] = 300*len(series) - seconds
        summary[label+'_kwh'] = fsum(_number(v['positive_kwh']) for v in values) if seconds else None
    return summary


def episodes(days):
    """Input from historical_wind_rain_train.measurements and verified energy summaries.

    Only group contiguous positive UTC days with zero counter uncertainty.
    Missing or ambiguous days censor adjacent boundaries.
    """
    if not 1 <= len(days) <= 90:
        raise ValueError('bounded weather history required')
    expected = None
    rows = []
    for day in days:
        start = datetime.combine(date.fromisoformat(day['day']), datetime.min.time(), timezone.utc)
        if (expected is not None and start != expected) or len(day['bins']) != 288:
            raise ValueError('missing day or bins')
        expected = start + DAY
        for i, b in enumerate(day['bins']):
            if stamp(b['start']) != start+i*STEP or stamp(b['end']) != start+(i+1)*STEP:
                raise ValueError('inconsistent energy interval')
            _pin(b['source_sha256'])
            _number(b['soc_covered_seconds'], 300)
            if b['soc'] is not None:
                if len(b['soc']) != 3:
                    raise ValueError('expected three samples')
                for sample in b['soc']:
                    _number(sample, 100)
        rain = day['rain']
        wet = None
        if rain is not None:
            _pin(rain['source_sha256'])
            if _number(rain['qualification']['uncertainty_in']) == 0:
                wet = _number(rain['rain_mm']) > 0
        forecasts = {k: _forecast(day['predictions'].get(k), start, k)
                     for k in ('recorded', 'backfill')}
        rows.append(dict(day, wet=wet, forecasts=dict(day=day['day'], **forecasts)))
    result = []
    i = 0
    while i < len(rows):
        if not rows[i]['wet']:
            i += 1
            continue
        first = i
        while i < len(rows) and rows[i]['wet']:
            i += 1
        result.append(_episode(rows[first:i], first == 0 or rows[first-1]['wet'] is None,
                               i == len(rows) or rows[i]['wet'] is None))
    return result
