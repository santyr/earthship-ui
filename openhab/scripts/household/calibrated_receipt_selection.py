"""An explicit, bounded selection of packed receipts for one calibrated owner."""
from pathlib import Path
import os
import re
import stat

from .calibrated_multiday_pack import (MAX_ORIGINAL_BYTES, MAX_RECEIPTS, _absolute, _bound_receipt, _digest,
                                      _open_packed_candidate, _receipt_manifest, _receipt_pin)
from .codec import canonical, identity, loads
from .multiday_receipt import MAX_BYTES
from .state_fields import DIGEST, clock
from .state_storage import _write_new, read_private_file, require_private_directory, signature
from .weather_blob_pack import WeatherBlobPack

SCHEMA = 'earthship-calibrated-receipt-selection/v1'
MAX_PACKS = 256
MAX_ROUTES = 8192
MAX_SELECTION_BYTES = 3 * 1024**2
_MARKER = re.compile(r'[a-f0-9]{64}\.multiday-retention-v[12]\.json')


def plan_receipt_packs(*, owner_store, retained_through, archive_policy=None, guard=lambda: None):
    """Freeze a dated worklist. Actual pack writes must still verify all original bytes."""
    from component_household_capacity import forecast_entry_limit
    owner = _absolute(owner_store)
    forecasts = owner/'forecasts'
    require_private_directory(forecasts)
    cutoff = clock(retained_through)
    entry_limit = forecast_entry_limit(archive_policy)
    before = signature(forecasts)
    marker_names = []
    with os.scandir(forecasts) as entries:
        for count, entry in enumerate(entries, 1):
            guard()
            if count > entry_limit:
                raise ValueError('bounded calibrated forecast namespace required')
            if _MARKER.fullmatch(entry.name):
                marker_names.append(entry.name)
    batches, receipts = [], set()
    members, size = [], 0
    total = 0
    for name in sorted(marker_names):
        guard()
        marker_path = forecasts/name
        raw, _ = read_private_file(marker_path, 32768)
        marker = loads(raw)
        expected_name = (marker['receipt_id']+'.multiday-retention-v2.json'
                         if marker['schema']=='earthship-retained-multiday-candidate/v2'
                         else _digest(raw)+'.multiday-retention-v1.json')
        if (marker['schema'] not in ('earthship-retained-multiday-candidate/v1',
                                     'earthship-retained-multiday-candidate/v2')
                or name != expected_name or marker['retention_id'] != identity(
                    {key:value for key,value in marker.items() if key!='retention_id'})):
            raise ValueError('identified original retention marker required')
        if clock(marker['available_at']) > cutoff:
            continue
        original = _absolute(marker['receipt_path'])
        if _receipt_pin(original, owner) != marker['receipt_bytes_sha256'] or original in receipts:
            raise ValueError('unique original calibrated receipt required')
        receipts.add(original)
        metadata = signature(original)
        if (not stat.S_ISREG(metadata[2]) or stat.S_IMODE(metadata[2]) != 0o600
                or metadata[3] != os.getuid() or metadata[4] != 1 or not 1 <= metadata[5] <= MAX_BYTES):
            raise ValueError('bounded private original receipt required')
        if len(members) == MAX_RECEIPTS or size + metadata[5] > MAX_ORIGINAL_BYTES:
            batches.append(dict(markers=members, original_bytes=size))
            members, size = [], 0
        members.append(dict(path=str(marker_path),bytes_sha256=_digest(raw)))
        size += metadata[5]
        total += metadata[5]
    if members:
        batches.append(dict(markers=members, original_bytes=size))
    guard()
    if signature(forecasts) != before:
        raise ValueError('calibrated forecast inventory changed during its census')
    if len(batches) > MAX_PACKS or len(receipts) > MAX_ROUTES:
        raise ValueError('receipt generation exceeds one bounded selection')
    plan = dict(schema='earthship-calibrated-receipt-pack-plan/v1', owner_store=str(owner),
        retained_through=cutoff.isoformat(), forecast_directory_signature=before,
        referenced_receipts=len(receipts), original_receipt_bytes=total,batches=batches)
    plan['plan_id'] = identity(plan)
    return plan


def write_receipt_selection(*, owner_store, packs, path, guard=lambda: None):
    """Seal exactly the members of explicitly pinned existing private packs."""
    owner, path = _absolute(owner_store), _absolute(path)
    require_private_directory(path.parent)
    if owner == path or owner in path.parents:
        raise ValueError('receipt selection must be outside the live owner')
    if not isinstance(packs, (list, tuple)) or not 1 <= len(packs) <= MAX_PACKS:
        raise ValueError('bounded explicit receipt packs required')
    routes, references = {}, []
    seen = set()
    for index, pack in enumerate(packs):
        guard()
        if not isinstance(pack, dict) or set(pack) != {'directory', 'manifest_sha256'}:
            raise ValueError('closed receipt pack reference required')
        directory = _absolute(pack['directory'])
        if directory in seen or owner in directory.parents:
            raise ValueError('unique external receipt pack directory required')
        seen.add(directory)
        manifest, _ = _receipt_manifest(directory, pack['manifest_sha256'])
        if manifest['owner_store'] != str(owner):
            raise ValueError('same calibrated archive owner required')
        WeatherBlobPack(directory/'data', manifest_sha256=manifest['pack_manifest_sha256']).verify(guard=guard)
        references.append(dict(directory=str(directory), manifest_sha256=pack['manifest_sha256']))
        for receipt_name, row in manifest['objects'].items():
            guard()
            receipt_path = owner/'forecasts'/receipt_name
            _bound_receipt(row, owner, receipt_path)
            marker, = row['original_binding']['markers']
            marker_path = _absolute(marker['path'])
            if (marker_path.parent != owner/'forecasts' or not _MARKER.fullmatch(marker_path.name)
                    or marker_path.name in routes or len(routes) == MAX_ROUTES):
                raise ValueError('unique bounded original marker routing required')
            routes[marker_path.name] = dict(pack=index, receipt=receipt_name, marker_sha256=marker['bytes_sha256'])
    manifest = dict(schema=SCHEMA, owner_store=str(owner), packs=references, routes=routes)
    manifest['selection_id'] = identity(manifest)
    raw = canonical(manifest)
    if len(raw) > MAX_SELECTION_BYTES:
        raise ValueError('bounded receipt selection required')
    guard()
    _write_new(path, raw)
    return dict(selection_id=manifest['selection_id'], manifest_sha256=_digest(raw), routes=len(routes))


class ReceiptSelection:
    """Route only declared markers. A failed selected member never uses loose bytes."""

    def __init__(self, path, *, manifest_sha256, owner_store):
        self.path = _absolute(path)
        require_private_directory(self.path.parent)
        self.owner = _absolute(owner_store)
        if self.owner in self.path.parents:
            raise ValueError('receipt selection must be outside the live owner')
        self.signature = signature(self.path)
        raw, _ = read_private_file(self.path, MAX_SELECTION_BYTES)
        self.verify()
        if _digest(raw) != manifest_sha256:
            raise ValueError('pinned receipt selection required')
        data = loads(raw)
        if (not isinstance(data, dict) or set(data) != {'schema', 'owner_store', 'packs', 'routes', 'selection_id'}
                or data['schema'] != SCHEMA or data['owner_store'] != str(self.owner)
                or data['selection_id'] != identity({key:value for key,value in data.items() if key != 'selection_id'})
                or not isinstance(data['routes'], dict) or not 1 <= len(data['routes']) <= MAX_ROUTES
                or not isinstance(data['packs'], list) or not 1 <= len(data['packs']) <= MAX_PACKS):
            raise ValueError('identified bounded receipt selection required')
        self.id = data['selection_id']
        self._packs = data['packs']
        self._routes = data['routes']
        directories = set()
        for pack in self._packs:
            if (not isinstance(pack, dict) or set(pack) != {'directory', 'manifest_sha256'}
                    or not isinstance(pack['manifest_sha256'], str) or not DIGEST.fullmatch(pack['manifest_sha256'])):
                raise ValueError('closed original pack selection required')
            directory = _absolute(pack['directory'])
            if directory in directories or directory == self.owner or self.owner in directory.parents:
                raise ValueError('unique external receipt pack directory required')
            directories.add(directory)
        for marker, route in self._routes.items():
            if (not _MARKER.fullmatch(marker) or not isinstance(route, dict)
                    or set(route) != {'pack', 'receipt', 'marker_sha256'}
                    or not isinstance(route['marker_sha256'], str) or not DIGEST.fullmatch(route['marker_sha256'])
                    or type(route['pack']) is not int or not 0 <= route['pack'] < len(self._packs)
                    or not isinstance(route['receipt'], str)):
                raise ValueError('closed original packed marker route required')
            _receipt_pin(self.owner/'forecasts'/route['receipt'], self.owner)

    def verify(self):
        if signature(self.path) != self.signature:
            raise ValueError('selected receipt manifest changed')

    def read_candidate(self, owner, marker_path, marker_sha256, guard):
        """Return the verified candidate and its replay callback when explicitly routed."""
        guard()
        self.verify()
        if Path(owner) != self.owner or marker_path.parent != self.owner/'forecasts':
            raise ValueError('same calibrated archive owner required')
        route = self._routes.get(marker_path.name)
        if route is None:
            return None
        if marker_sha256 != route['marker_sha256']:
            raise ValueError('original marker does not match the selected receipt route')
        receipt_raw, binding, marker, package_raw, verify_pack = _open_packed_candidate(
            **self._packs[route['pack']], original_path=self.owner/'forecasts'/route['receipt'], guard=guard)
        if binding['markers'] != [{'path': str(marker_path), 'bytes_sha256': marker_sha256}]:
            raise ValueError('selected packed receipt has a different original marker')

        def verify_custody():
            self.verify()
            verify_pack()
            self.verify()

        def replay(*, interpreter, scratch, timeout_seconds):
            from .multiday_replay import _replay_candidate_bytes
            return _replay_candidate_bytes(receipt_raw=receipt_raw, package=loads(package_raw), marker=marker,
                binding=binding, interpreter=interpreter, workspace=scratch, timeout_seconds=timeout_seconds,
                guard=guard, verify_custody=verify_custody)

        return marker, loads(receipt_raw), replay, verify_custody
