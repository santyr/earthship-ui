"""Read-only projection of cold-replayed reports onto a live candidate schedule."""
from collections import Counter
from gzip import GzipFile
from io import BytesIO
from pathlib import Path
from time import monotonic
import os

from component_household_capacity import capacity
from household.state_storage import signature
from grouped import (schedule, now, check, read, read_private_file, sha256, canonical,
                     identity, loads, clock, retained_candidate_validations, PublicationHeadroom,
                     ReceiptSelection, _write_new, HOUR, GRACE)
from recovery_budget import pending
from multiday_revisions import MAX_ENTRIES


def verify(replay, raw, report):
    check(replay['schema'] == 'earthship-retained-multiday-score-replay/v1'
          and replay['report_id'] == report['report_id']
          and replay['report_bytes_sha256'] == sha256(raw).hexdigest()
          and replay['original_clocks_and_bytes_equal'] is True and replay['scratch_cleaned'] is True
          and replay['operational_selection_changed'] is False and replay['automatic_actuation'] is False
          and replay['observation_acquisition'] is False, 'cold replay evidence differs')


def proposal(folder, owner, key, ref, marker, origin, cutoff):
    proof = folder/(key+'.replay.private.json')
    if not proof.exists():
        return None, 0
    meta = read(folder/'reports'/(key+'.private.json'))
    pin = meta['report_sha256']
    check(schedule.DIGEST.fullmatch(pin), 'invalid private pin')
    name = pin+schedule.SUFFIX
    dest = owner/'outcomes'/name
    check(not dest.exists(), 'report already present, reconcile membership')
    data = read_private_file(folder/'reports'/name, schedule.MAX_BYTES+327680)[0]
    check(sha256(data).hexdigest() == pin, 'changed report bytes')
    with GzipFile(fileobj=BytesIO(data)) as source:
        raw = source.read(schedule.MAX_BYTES+262145)
    check(len(raw) <= schedule.MAX_BYTES+262144, 'oversize report')
    doc = loads(raw)
    verify(read(proof), raw, doc)
    score = doc['score']
    for item, field in ((doc, 'report_id'), (score, 'score_id')):
        check(item[field] == identity({k:v for k,v in item.items() if k != field}), 'different identity')
    inputs = score['inputs']
    check(doc['schema'] == 'earthship-retained-multiday-outcomes/v1'
          and doc['inputs']['owner_store'] == str(owner)
          and doc['inputs']['marker_sha256'] == ref['marker_sha256'] == inputs['availability']['source_ref']
          and doc['retention_id'] == key == marker['retention_id']
          and inputs['candidate_id'] == marker['candidate_id']
          and inputs['availability']['available_at'] == marker['available_at']
          and doc['automatic_actuation'] is False and doc['promotion_allowed'] is False
          and clock(meta['origin']) == origin and clock(meta['assessed']) == clock(inputs['assessed_at']) <= cutoff,
          'projection changed identity or clocks')
    ref.update(report_path=str(dest), report_sha256=pin)
    return doc, len(data)


def main():
    started = monotonic()
    folder = Path.cwd()/'meter-recovery'
    manifest = read(Path.cwd()/'CANDIDATE-MANIFEST.private.json')
    owner = Path(manifest['owner_store'])
    outcomes = owner/'outcomes'
    route = manifest['receipt_selection']
    check(os.statvfs(owner).f_flag & os.ST_RDONLY and
          Path(schedule.__file__).resolve().is_relative_to(Path(manifest['candidate'])), 'read-only scorer required')
    selection = ReceiptSelection(Path(route['path']), manifest_sha256=route['sha256'], owner_store=owner)
    guard = PublicationHeadroom().check
    rows = read(Path.cwd()/'census-182733.private.json')['missing']
    known = {r['retention_id']:r for r in rows}
    check(len(rows) == len(known) == 73, 'fixed census required')
    stamp = signature(outcomes)
    path = outcomes/schedule.INDEX_NAME
    snap = read_private_file(path, schedule.MAX_INDEX_BYTES)
    index = schedule._parse_index(snap[0])
    initial = set(index['origins'])
    cutoff = now()
    stats = Counter()
    used = 0
    with os.scandir(outcomes) as entries:
        for entry in entries:
            used += 1
            check(used <= MAX_ENTRIES, 'owner over limit')
            if used % 64 == 0:
                guard()
    with retained_candidate_validations():
        for key, row in known.items():
            name = row['name']
            check(schedule.MARKER.fullmatch(name) and schedule.DIGEST.fullmatch(key), 'bad census identity')
            check(schedule._enroll_marker(owner,index,name,guard,selection), 'ineligible candidate')
            if key not in index['origins']:
                shard = name[:2]
                archived = schedule._read_archive_page(owner,shard,index['archive'][shard])[1][name]
                check(archived['retention_id'] == key, 'archive differs')
                stats['archived'] += 1
                continue
            check(index['origins'][key]['marker_path'] == str(owner/'forecasts'/name), 'different marker')
            if key in initial:
                stats['active'] += 1
        for key, ref in list(index['origins'].items()):
            marker, origin, previous = schedule._read_scheduled_origin(owner,key,ref,cutoff,guard,selection)
            if key in known:
                check(origin == clock(known[key]['origin']), 'origin differs')
            bucket = 'existing'
            if key not in initial:
                check(previous is None, 'unexpected previous report')
                previous, size = proposal(folder,owner,key,ref,marker,origin,cutoff)
                if previous is None:
                    stats['awaiting_replay'] += 1
                    del index['origins'][key]
                    continue
                bucket = 'replayed'
                stats[bucket] += 1
                stats['compressed_bytes'] += size
            leads = pending(marker,origin,previous)
            next_due = schedule._next_outcome_requirement(marker,origin,previous)
            check((leads[0] if leads else None) == (next_due[1] if next_due else None), 'scheduler mismatch')
            stats[bucket+'_pending'] += len(leads)
            stats[bucket+'_mature'] += sum(origin + h*HOUR + GRACE <= cutoff for h in leads)
    encoded = canonical(index)
    check(len(encoded) <= schedule.MAX_INDEX_BYTES and schedule._parse_index(encoded) == index, 'schedule limit')
    capacity(owner,stats['compressed_bytes']+len(encoded)+16384,guard=guard,reserve_entries=stats['replayed']+4)
    selection.verify()
    guard()
    check(signature(outcomes) == stamp and read_private_file(path,schedule.MAX_INDEX_BYTES) == snap,
          'schedule changed during inspection')
    result = dict(at=cutoff.isoformat(), existing=len(initial), projected=len(index['origins']), counts=dict(stats),
                  entries=used, remaining_after_reports=MAX_ENTRIES-used-stats['replayed'],
                  schedule_bytes=len(encoded), before=sha256(snap[0]).hexdigest(), after=sha256(encoded).hexdigest(),
                  elapsed=monotonic()-started, production_writes=False, activation_authorized=False)
    _write_new(folder/cutoff.strftime('projection-%Y%m%dT%H%M%S.private.json'),canonical(result))
    print(result)


if __name__ == '__main__':
    main()
