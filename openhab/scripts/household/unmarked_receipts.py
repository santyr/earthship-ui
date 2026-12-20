"""Account for receipt files without claiming an availability clock."""
from hashlib import sha256
from pathlib import Path
import os

from household_observation import _private_file, _directory
from component_household_capacity import reader_entry_limit
from .calibrated_multiday_pack import _receipt_pin
from .codec import canonical, identity, loads
from .multiday_receipt import MAX_BYTES, SCHEMA, SCHEMA_V2
from .state_archive_runtime import RuntimeFiles
from .state_archive_schedule import _candidate_names
from .state_retention import plan_retention
from .state_storage import signature


def inspect_unmarked_receipts(*, owner_store, now, archive_policy=None, guard=lambda: None):
    """Preserve interrupted evidence independently of scheduled and published roots."""
    owner = Path(owner_store)
    folder, packages = owner/'forecasts', owner/'packages'
    names, before, limit = _candidate_names(owner, archive_policy, guard)
    _directory(packages)
    package_start = signature(packages)
    available, marker_files = set(), {}
    for name in names:
        guard()
        path = folder/name
        marker_files[path] = signature(path)
        raw = _private_file(path, 32768)[0]
        marker = loads(raw)
        expected = (marker['receipt_id']+'.multiday-retention-v2.json' if name.endswith('-v2.json')
                    else sha256(raw).hexdigest()+'.multiday-retention-v1.json')
        receipt = Path(marker['receipt_path'])
        if (name != expected or _receipt_pin(receipt, owner) != marker['receipt_bytes_sha256']
                or marker['retention_id'] != identity({k:v for k,v in marker.items() if k!='retention_id'})):
            raise ValueError('original marker identity differs')
        available.add(receipt.name)

    def members(directory, fragment, maximum):
        with os.scandir(directory) as entries:
            for number, entry in enumerate(entries):
                guard()
                if number >= maximum:
                    raise ValueError('receipt inventory entry limit exceeded')
                if fragment in entry.name:
                    yield directory/entry.name

    files = RuntimeFiles(guard)
    sources, roots, unmatched = {}, [], 0
    # A manifest match describes possible replay inputs only. There is no
    # retention marker to prove historical availability or the selection time.
    for path in sorted(members(packages,'.multiday-source-',reader_entry_limit('packages',archive_policy))):
        raw = _private_file(path,16*1024**2)[0]
        pin = sha256(raw).hexdigest()
        package = loads(raw)
        if path.name != pin+'.multiday-source-v1.json' or package['schema']!='earthship-multiday-runtime-source/v1':
            raise ValueError('original multiday source identity differs')
        node = files.add(path,pin,role='retained_source_inventory',maximum=16*1024**2,private=True)
        sources.setdefault(identity(package['runtime_manifest']),[]).append(node['id'])
    for path in sorted(members(folder,'.multiday-energy-',limit)):
        pin = _receipt_pin(path,owner)
        if path.name in available:
            continue
        raw = _private_file(path,MAX_BYTES)[0]
        receipt = loads(raw)
        if (receipt['schema'] not in (SCHEMA,SCHEMA_V2) or canonical(receipt)!=raw
                or receipt['receipt_id']!=identity({k:v for k,v in receipt.items() if k!='receipt_id'})
                or receipt['issued'] is not False or receipt['prospective_available_at'] is not None
                or receipt['automatic_actuation'] is not False or receipt['promotion_allowed'] is not False):
            raise ValueError('original unissued multiday receipt required')
        node = files.add(path,pin,role='unmarked_receipt',maximum=MAX_BYTES,private=True)
        node['dependencies'] = sorted(sources.get(identity(receipt['runtime_manifest']),[]))
        if not node['dependencies']:
            unmatched += 1
        roots.append(node['id'])
    objects = [dict(id=node['id'],bytes=node['bytes'],dependencies=node['dependencies'],retain_until=None)
               for node in files.rows.values()]
    plan = plan_retention(objects,roots={'pending_outcome':roots},now=now)
    files.verify()
    for path, sig in marker_files.items():
        guard()
        if signature(path)!=sig:
            raise ValueError('original marker changed during inspection')
    if signature(folder)!=before or signature(packages)!=package_start:
        raise ValueError('receipt namespace changed during inspection')
    if len(plan['retained'])!=len(objects) or plan['collection_candidates']:
        raise ValueError('unmarked evidence retention incomplete')
    result = dict(schema='earthship-unmarked-receipt-inventory/v1', assessed_at=now,
                  markers=len(names), unmarked=len(roots), unmarked_ids=sorted(roots),
                  without_matching_manifest=unmatched, source_packages=len(objects)-len(roots),
                  retained=len(objects), retained_bytes=plan['retained_bytes'], plan_id=plan['plan_id'],
                  collection_candidates=[], availability_established=False, execution_authorized=False,
                  numerical_replay_executed=False, automatic_actuation=False)
    result['report_id'] = identity(result)
    return result
