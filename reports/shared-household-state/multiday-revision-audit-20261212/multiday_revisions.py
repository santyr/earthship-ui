"""Read-only cohort census for the v2 calibrated schedule. No relocation authority."""
from collections import Counter
from gzip import GzipFile
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path

from household import multiday_schedule as schedule
from household.codec import identity, loads
from household.state_fields import DIGEST, clock
from household.state_storage import read_private_file, require_private_directory, signature

PAGE = '.multiday-schedule-archive-v1.json'
MAX_ENTRIES = 10000
MAX_BYTES = 8 * 1024**3


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def summarize(owner, pin, payload):
    check(sha256(payload).hexdigest() == pin, 'report hash differs')
    with GzipFile(fileobj=BytesIO(payload)) as stream:
        expanded = stream.read(schedule.MAX_BYTES + 262145)
    check(len(expanded) <= schedule.MAX_BYTES + 262144, 'report too large')
    report = loads(expanded)
    score = report['score']
    for doc, field in ((report, 'report_id'), (score, 'score_id')):
        check(doc[field] == identity({k: v for k, v in doc.items() if k != field}), 'identity differs')
    ref = report['inputs']
    inputs = score['inputs']
    key = report['retention_id']
    check(report['schema'] == 'earthship-retained-multiday-outcomes/v1'
          and report['automatic_actuation'] is False and report['promotion_allowed'] is False
          and ref['owner_store'] == str(owner) and DIGEST.fullmatch(key)
          and ref['marker_sha256'] == inputs['availability']['source_ref']
          and inputs['candidate_id'] == inputs['availability']['candidate_id'], 'source binding differs')
    fields = ('hour_sources', 'endpoint_sources')
    packets = {}
    for field in fields:
        for h, packet in inputs[field].items():
            check(h in {str(x) for x in schedule.HORIZONS}, 'unexpected horizon')
            packets[field, h] = identity(packet)
    fixed = {k: v for k, v in inputs.items() if k not in (*fields, 'assessed_at')}
    return dict(key=key, marker=ref['marker_path'], digest=ref['marker_sha256'],
                at=clock(inputs['assessed_at']), fixed=identity(fixed), packets=packets,
                report=report['report_id'])


def relation(row, head):
    if head is None:
        return 'no_selected_report'
    if (row['marker'], row['digest'], row['fixed']) != (head['marker'], head['digest'], head['fixed']):
        return 'different_inputs'
    if row['at'] >= head['at']:
        return 'not_earlier'
    if not row['packets'].items() <= head['packets'].items():
        return 'different_packets'
    return 'earlier_matching_packets'


def census(owner, guard, *, inspect_pin=None, packed_routes=None):
    root = owner / 'outcomes'
    require_private_directory(owner)
    require_private_directory(root)
    initial = signature(root)
    index = root / schedule.INDEX_NAME
    snap = read_private_file(index, schedule.MAX_INDEX_BYTES)
    current = schedule._parse_index(snap[0])
    tracked = {index: signature(index)}
    reports, pages = {}, {}
    charged = 0
    with os.scandir(root) as entries:
        for n, entry in enumerate(entries, 1):
            if n % 32 == 1:
                guard()
            check(n <= MAX_ENTRIES, 'outcome namespace exceeded')
            name = entry.name
            if not name.endswith((PAGE, schedule.SUFFIX)):
                continue
            path = root / name
            tracked[path] = signature(path)
            charged += tracked[path][5]
            check(charged <= MAX_BYTES, 'archive bytes exceeded')
            if name.endswith(PAGE):
                pin = name[:-len(PAGE)]
                check(DIGEST.fullmatch(pin), 'page name differs')
                shard = loads(read_private_file(path, schedule.MAX_INDEX_BYTES)[0])['shard']
                check(isinstance(shard, str) and len(shard) == 2, 'page shard differs')
                pages[pin] = shard
            else:
                pin = name[:-len(schedule.SUFFIX)]
                check(DIGEST.fullmatch(pin), 'report name differs')
                payload = read_private_file(path, schedule.MAX_BYTES + 327680)[0]
                reports[pin] = summarize(owner, pin, payload)
    heads, protected, selected_keys = {}, set(), set()

    def bind(key, ref, selected, expected=None):
        if selected:
            check(key not in selected_keys, 'duplicate selected origin')
            selected_keys.add(key)
        pin = ref['report_sha256']
        if pin is None:
            check(ref['report_path'] is None and expected is None, 'missing original report')
            return
        row = reports[pin]
        check(key == row['key'] and ref['marker_path'] == row['marker']
              and ref['marker_sha256'] == row['digest']
              and ref['report_path'] == str(root / (pin + schedule.SUFFIX))
              and (expected is None or expected == row['report']), 'schedule differs')
        protected.add(pin)
        if selected:
            heads[key] = row

    for key, ref in current['origins'].items():
        bind(key, ref, True)
    archive = current.get('archive', {})
    check(all(pages.get(pin) == shard for shard, pin in archive.items()), 'archive page missing')
    for pin, shard in pages.items():
        guard()
        _, rows = schedule._read_archive_page(owner, shard, pin)
        for item in rows.values():
            bind(item['retention_id'], item['reference'], archive.get(shard) == pin, item['report_id'])
    packet_sets = Counter((row['key'], row['fixed'], tuple(sorted(row['packets'].items())))
                          for row in reports.values())
    if packed_routes is not None:
        check(inspect_pin == 'latest_matching' and packed_routes, 'explicit packed selection required')
    if inspect_pin == 'latest_matching':
        options = [(row['at'], pin) for pin, row in reports.items()
                   if pin not in protected and relation(row, heads.get(row['key'])) == 'earlier_matching_packets'
                   and (packed_routes is None or Path(row['marker']).name in packed_routes)]
        check(options, 'no matching earlier revisions')
        inspect_pin = max(options)[1]
    if inspect_pin is not None:
        check(inspect_pin in reports and inspect_pin not in protected, 'unreferenced report required')
        sample = reports[inspect_pin]
        head = heads.get(sample['key'])
        check(relation(sample, head) == 'earlier_matching_packets', 'matching earlier revision required')
    classes, sizes = Counter(), Counter()
    for pin, row in reports.items():
        category = 'referenced' if pin in protected else relation(row, heads.get(row['key']))
        classes[category] += 1
        sizes[category] += tracked[root / (pin + schedule.SUFFIX)][5]
    for i, (path, stamp) in enumerate(tracked.items()):
        if i % 64 == 0:
            guard()
        check(signature(path) == stamp, 'outcome changed during audit')
    check(read_private_file(index, schedule.MAX_INDEX_BYTES) == snap and signature(root) == initial,
          'schedule changed during audit')
    guard()
    result = dict(entries=n, reports=len(reports), pages=len(pages), classifications=dict(classes),
                classified_bytes=dict(sizes), selected_reports=len(heads),
                repeats_with_same_source_packets=len(reports) - len(packet_sets),
                index_sha256=sha256(snap[0]).hexdigest(), relocation_authorized=False,
                global_consumer_roots_qualified=False, automatic_actuation=False)
    if inspect_pin is not None:
        if packed_routes is not None:
            marker = Path(sample['marker'])
            check(marker.parent == owner / 'forecasts'
                  and packed_routes[marker.name]['marker_sha256'] == sample['digest'],
                  'archived marker route differs')
            result['packed_matches'] = len(options)
            result['packed_marker'] = marker.name
        result['inspected'] = dict(pin=inspect_pin, report=sample['report'], later=head['report'],
                                   signature=tracked[root / (inspect_pin + schedule.SUFFIX)])
    return result
