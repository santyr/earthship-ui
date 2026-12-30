"""Reduce original, mature openHAB meter hours for a private issue-time review.

Run offline with the retained PV scorer and its Solar_PV library. Supply an
already selected score ID and verification clock for each UTC hour. A caller
can stream hours and discard raw evidence after each one. No numeric Item
fallback, interpolation, provider acquisition or training output.
"""
from datetime import datetime, timedelta, timezone
import gzip
from hashlib import sha256
from io import BytesIO
import math
import re

from earthship_energy.ac_evidence import BOUNDS as AC_BOUNDS, parse_ac_evidence
from earthship_energy.bms_evidence import build_soc_intervals, soc_at, parse_evidence
from earthship_energy.power_evidence import build_power_intervals, parse_power_evidence
from earthship_energy.power_intervals import account_power_intervals, PowerInterval


HOUR = timedelta(hours=1)
LIMIT = 16 << 20
METERS = {'mppt_input': 'pv.input_power_w', 'controller_output': 'pv.output_power_w',
          'battery': 'battery.dc_power_w', 'inverter_output': 'inverter.ac_output_w'}


def _utc(value):
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('an absolute clock is required')
    return value.astimezone(timezone.utc)


def verified_hour(root, *, start, score_id, model_id, as_of, guard):
    """Authenticate the scored source, runtime and model before reducing it."""
    from daily_pv_shared_score import verify_retained_score
    from household.codec import loads
    from household_observation import _private_file
    from weather_learning.energy_history import validate_source

    start = _utc(start)
    if (start.minute or start.second or start.microsecond or
            not all(re.fullmatch('[a-f0-9]{64}', k) for k in (score_id, model_id))):
        raise ValueError('expected one selected UTC hour')
    guard()
    score = loads(_private_file(root / (score_id + '.score.json'), 1 << 20)[0])
    if (score['score_sha256'] != score_id or score['model_sha256'] != model_id or
            score['window_start'] != start.isoformat()):
        raise ValueError('selected score binding differs')
    verify_retained_score(root, score, now=_utc(as_of), guard=guard)
    path = root / 'originals' / start.strftime('%Y%m%dT%H.energy.json.gz')
    raw = _private_file(path, LIMIT)[0]
    if sha256(raw).hexdigest() != score['original_file_sha256']:
        raise ValueError('power original changed during review')
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
        expanded = stream.read(LIMIT + 1)
    if len(expanded) > LIMIT:
        raise ValueError('power original exceeds byte limit')
    source = validate_source(loads(expanded))
    guard()
    if (source['source_sha256'] != score['power_source_sha256'] or
            source['start'] != start.isoformat()):
        raise ValueError('power source binding differs')
    return source


def _common(streams):
    """Intersect three already validated, non-overlapping streams in UTC."""
    parts = [[] for _ in streams]
    cursors = [iter(v) for v in streams]
    current = [next(v, None) for v in cursors]
    while all(current):
        a = max(row.start for row in current)
        b = min(row.end for row in current)
        for i, row in enumerate(current):
            if a < b:
                parts[i].append(PowerInterval(a, b, row.watts))
            if row.end == b:
                current[i] = next(cursors[i], None)
    return parts


def summarize(streams, start, end):
    """Preserve both signed throughputs. Balance only common measured seconds."""
    a, b = _utc(start), _utc(end)
    if not a < b <= a + HOUR or set(streams) != set(METERS):
        raise ValueError('bounded meter window required')

    def account(rows):
        v = account_power_intervals(rows, window_start=a, window_end=b)
        return dict(seconds=v.covered_seconds,
                    positive_kwh=v.positive_kwh if v.covered_seconds else None,
                    negative_kwh=v.negative_kwh if v.covered_seconds else None)

    result = {k: account(rows) for k, rows in streams.items()}
    names = ('controller_output', 'battery', 'inverter_output')
    parts = _common([streams[k] for k in names])
    result['common'] = {k: account(p) for k, p in zip(names, parts, strict=True)}
    return result


def reduce_hour(source, split):
    """Split at the issue's offset from UTC hours. Retain gaps and epoch changes."""
    from household_pv_window import policy_cutover

    a, b = (_utc(datetime.fromisoformat(source[k])) for k in ('start', 'end'))
    split = _utc(split)
    if b != a + HOUR or not a < split < b:
        raise ValueError('expected one interior cut')
    rows = {k: [(_utc(datetime.fromisoformat(at)), raw) for at, raw in records]
            for k, records in source['rows'].items()}
    parsers = dict(power=parse_power_evidence, ac=parse_ac_evidence, soc=parse_evidence)
    epochs = {}
    errors = {}
    for k, parse in parsers.items():
        epochs[k] = sorted({v.stream_epoch for t, raw in rows[k] if (v := parse(raw, t))})
        if len(epochs[k]) != 1:
            errors[k] = 'no_unique_stream'
    streams = {}
    cutover = policy_cutover(source['policy_raw'])
    for name, field in METERS.items():
        role = 'ac' if name == 'inverter_output' else 'power'
        streams[name] = []
        if role in errors:
            continue
        args = (dict(parser=parse_ac_evidence, bounds=AC_BOUNDS, cutover=a - timedelta(seconds=120))
                if role == 'ac' else dict(cutover=cutover))
        try:
            streams[name] = build_power_intervals(rows[role], field, a, b, **args)
        except ValueError:
            errors[name] = 'unqualified_sequence'
    soc = []
    if 'soc' not in errors:
        try:
            soc = build_soc_intervals(rows['soc'], a, b, epoch_start=datetime.fromisoformat(source['bank_start']))
        except ValueError:
            errors['soc'] = 'unqualified_sequence'
    parts = []
    for left, right in ((a, split), (split, b)):
        parts.append(dict(start=left.isoformat(), end=right.isoformat(), soc=soc_at(soc, left),
                          values=summarize(streams, left, right)))
    return dict(start=a.isoformat(), source=source['source_sha256'], bank=source['bank_start'],
                policy=sha256(source['policy_raw'].encode()).hexdigest(), epochs=epochs, errors=errors,
                parts=parts)


def join_hour(first, second):
    """Recover one elapsed hour. Do not carry evidence across a policy change."""
    a, b = first['parts'][1], second['parts'][0]
    if (a['end'] != b['start'] or
            _utc(datetime.fromisoformat(b['end'])) - _utc(datetime.fromisoformat(a['start'])) != HOUR):
        raise ValueError('matched adjacent intervals required')

    def combine(k):
        role = 'ac' if k == 'inverter_output' else 'power'
        if (first['policy'] != second['policy'] or first['bank'] != second['bank'] or
                first['epochs'][role] != second['epochs'][role] or len(first['epochs'][role]) != 1):
            return dict(seconds=0, positive_kwh=None, negative_kwh=None, reason='boundary')
        return total(a['values'][k], b['values'][k])

    values = {k: combine(k) for k in METERS}
    common = a['values']['common']
    if all('reason' not in values[k] for k in common):
        values['common'] = {k: total(common[k], b['values']['common'][k]) for k in common}
    else:
        values['common'] = None
    same_gauge = (first['bank'] == second['bank'] and first['epochs']['soc'] == second['epochs']['soc']
                  and len(first['epochs']['soc']) == 1)
    return dict(start=a['start'], end=b['end'], soc_start=a['soc'] if same_gauge else None,
                soc_end=second['parts'][1]['soc'] if same_gauge else None, values=values,
                sources=[first['source'], second['source']])


def total(*parts):
    """Sum measured portions only. No coverage normalization."""
    seconds = math.fsum(p['seconds'] for p in parts)
    if not 0 <= seconds <= 3600.000001:
        raise ValueError('invalid hour coverage')
    return dict(seconds=seconds, **{
        k: math.fsum(p[k] for p in parts if p['seconds']) if seconds else None
        for k in ('positive_kwh', 'negative_kwh')})
