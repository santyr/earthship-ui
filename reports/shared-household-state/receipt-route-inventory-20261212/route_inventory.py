"""Count captured namespace occupancy and packed overlap, never authorize removal."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from household.codec import canonical, identity, loads
from household.state_archive_owner_pages import (PAGE_FILES, PAGE_BYTES, TOTAL_METADATA,
                                                   NAMESPACE_RECOVERY_POLICY, archive_limits)
from household.calibrated_receipt_selection import MAX_ROUTES, MAX_PACKS
from household.state_fields import DIGEST


def check(ok):
    if not ok:
        raise ValueError("inconsistent sealed owner inventory or route")


def survey(manifest, *, expected, owner, selection, read, guard, read_marker=None, read_receipt=None):
    check(expected == manifest['inventory_id'] ==
          identity({k: v for k, v in manifest.items() if k != 'inventory_id'}))
    check(manifest['schema'] == 'earthship-calibrated-owner-inventory-pages/v1'
          and manifest['archive_policy'] == NAMESPACE_RECOVERY_POLICY
          and manifest['file_inventory_complete'] is True and manifest['execution_authorized'] is False
          and manifest['store'] == str(owner) and selection.owner == owner)
    entries, byte_limit = archive_limits(NAMESPACE_RECOVERY_POLICY)
    check(len(manifest['pages']) <= (entries + PAGE_FILES - 1)//PAGE_FILES)
    counts, sizes, types = Counter(), Counter(), Counter()
    files, metadata = {}, 0
    selection.verify()
    for ordinal, pin in enumerate(manifest['pages']):
        guard()
        check(DIGEST.fullmatch(pin))
        raw = read(pin, PAGE_BYTES)
        metadata += len(raw)
        check(len(raw) <= PAGE_BYTES and metadata <= TOTAL_METADATA and sha256(raw).hexdigest() == pin)
        page = loads(raw)
        check(page['ordinal'] == ordinal and canonical(page) == raw and 0 < len(page['objects']) <= PAGE_FILES)
        for row in page['objects']:
            name = row['owner_relative_path']
            path = Path(name)
            check(name not in files and not path.is_absolute() and '..' not in path.parts
                  and str(owner/path) == row['path'] and len(files) < entries)
            files[name] = row['bytes_sha256']
            key = re.sub(r'^[0-9a-f]{64}(?=\.)', '*', path.name)
            family = str(path.parent/key) if key.startswith('*.') else 'control-or-other'
            counts[family] += 1
            types[row['owner_classification']] += 1
            sizes[family] += row['bytes']
    check(metadata == manifest['metadata_bytes'] and sum(sizes.values()) == manifest['total_bytes'] <= byte_limit
          and types == manifest['counts'] and len(files)+len(manifest['directories'])-1 == manifest['entries'] <= entries)
    overlap = Counter()
    for i, (marker, route) in enumerate(selection._routes.items()):
        if i % 64 == 0:
            guard()
        check(files.get('forecasts/'+marker) == route['marker_sha256'])
        receipt = 'forecasts/'+route['receipt']
        present = receipt in files
        if present:
            check(files[receipt] == route['receipt'][:64])
        overlap[(marker[-7:-5], present)] += 1
    selection.verify()
    guard()
    detail = links(owner, files, selection._routes, read_marker, guard, read_receipt) if read_marker else None
    selection.verify()
    return dict(detail=detail, families={k:[n, sizes[k]] for k,n in counts.items()},
                selected_by_version_and_loose={f'{v}-{flag}':n for (v,flag),n in overlap.items()},
                remaining_routes=MAX_ROUTES-len(selection._routes),
                remaining_packs=MAX_PACKS-len(selection._packs), execution_authorized=False)


def links(owner, files, routes, read_marker, guard, read_receipt=None):
    """Check each v2 marker against captured originals, including source packages."""
    prefix = 'forecasts/'
    loose = {name for name in files if name.endswith(('.multiday-energy-v1.json','.multiday-energy-v2.json'))}
    claimed, packed = set(), set()
    for name, pin in files.items():
        if not name.endswith('.multiday-retention-v2.json'):
            continue
        if len(claimed) % 32 == 0:
            guard()
        raw = read_marker(owner/name, 32768)
        check(sha256(raw).hexdigest() == pin)
        marker = loads(raw)
        check(marker['schema'] == 'earthship-retained-multiday-candidate/v2'
              and marker['retention_id'] == identity({k:v for k,v in marker.items() if k!='retention_id'})
              and name == prefix+marker['receipt_id']+'.multiday-retention-v2.json')
        receipt = prefix+Path(marker['receipt_path']).name
        if receipt not in {prefix+marker['receipt_bytes_sha256']+suffix for suffix in
                           ('.multiday-energy-v1.json','.multiday-energy-v2.json')}:
            raise ValueError('receipt basename mismatch')
        source = 'packages/'+marker['runtime_source_bytes_sha256']+'.multiday-source-v1.json'
        if receipt in claimed:
            raise ValueError('duplicate receipt reference')
        if marker['receipt_path'] != str(owner/receipt):
            raise ValueError('different original owner')
        if marker['runtime_source_path'] != str(owner/source):
            raise ValueError('different original source path')
        if files.get(source) != marker['runtime_source_bytes_sha256']:
            raise ValueError('source archive digest or membership differs')
        claimed.add(receipt)
        route = routes.get(Path(name).name)
        if route is None:
            check(files.get(receipt) == marker['receipt_bytes_sha256'])
        else:
            check(route['marker_sha256'] == pin and receipt == prefix+route['receipt'])
            packed.add(receipt)
    guard()
    check(len(packed) == len(routes))
    extra = None
    if read_receipt:
        extra = unclaimed_files(owner, files, loose - claimed, read_receipt, guard)
    return dict(unclaimed=extra, claimed=len(claimed), packed=len(packed), loose_claimed=len(loose & claimed),
                loose_without_marker=len(loose - claimed), double_present=len(loose & packed),
                execution_authorized=False)


def unclaimed_files(owner, files, names, read, guard):
    """Inspect unmarked bodies, without fabricating original delivery evidence."""
    from household.multiday_receipt import SCHEMA, SCHEMA_V2, MAX_BYTES
    from household.state_fields import clock
    check(len(names) <= 256)
    days, seen = Counter(), set()
    total = 0
    for name in sorted(names):
        guard()
        raw = read(owner/name, MAX_BYTES)
        pin = sha256(raw).hexdigest()
        check(len(raw) <= MAX_BYTES and pin == files[name])
        doc = loads(raw)
        check(doc['schema'] in (SCHEMA, SCHEMA_V2) and raw == canonical(doc))
        suffix = '.multiday-energy-v2.json' if doc['schema']==SCHEMA_V2 else '.multiday-energy-v1.json'
        check(name == 'forecasts/'+pin+suffix)
        key = doc['receipt_id']
        check(key not in seen and key == identity({k:v for k,v in doc.items() if k!='receipt_id'}))
        check('forecasts/'+key+'.multiday-retention-v2.json' not in files)
        check(doc['issued'] is False and doc['prospective_available_at'] is None
              and doc['promotion_allowed'] is False and doc['automatic_actuation'] is False)
        seen.add(key)
        days[clock(doc['inputs']['completed_at']).date().isoformat()] += 1
        total += len(raw)
    guard()
    return dict(receipts=len(seen), bytes=total, by_completion_day=dict(days), execution_authorized=False)
