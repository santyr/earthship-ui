"""Admission for a staged packed rollover using the existing archive quota."""
from pathlib import Path
import os

from .packed_archive_rollover import BUCKETS, _bucket
from .state_archive_collection import DISK_RESERVE
from .state_archive_exclusion import OwnerExclusion
from .state_storage import MAX_ARCHIVE_BYTES, MAX_ARCHIVE_OBJECTS, MAX_DIRECTORY_OBJECTS
from .weather_blob_pack import PackedWeatherBlobIndex
from .weather_originals import _archive_entries


def _checked_packed_files(store,index,*,guard,visit=None):
    retained = _bucket(store/BUCKETS[1], guard, include_member_digest=False, visit=visit)
    packed = index.storage_inventory(store,guard=guard)
    device = store.stat().st_dev
    if retained['directory'][0] != device or any(
            path.is_relative_to(store) or path.stat().st_dev != device for path,_ in packed):
        raise ValueError('distinct packed storage on the archive filesystem required')
    return retained,packed


def packed_archive_files(store,index,*,guard):
    """Read charged standby and pack files on the archive filesystem."""
    standby = []
    _, packed = _checked_packed_files(store,index,guard=guard,
                                      visit=lambda path,size: standby.append((path,size)))
    return standby,packed


def packed_archive_group_totals(store,index,*,guard):
    """Count packed carriers and standby originals by group without collecting standby paths."""
    standby,packed=_checked_packed_files(store,index,guard=guard)
    return (standby['objects'],standby['bytes']), (len(packed),sum(size for _,size in packed))


def packed_archive_totals(store,index,*,guard):
    """Validate the same originals without materializing standby paths."""
    standby,packed=packed_archive_group_totals(store,index,guard=guard)
    return standby[0]+packed[0],standby[1]+packed[1]


def admit(store, index, *, maximum_store_bytes, append_bytes, append_objects,
          owner_exclusion, guard=lambda: None):
    """Charge the live archive, standby originals, packed files and next append."""
    store = Path(store)
    if type(owner_exclusion) is not OwnerExclusion or not isinstance(index,PackedWeatherBlobIndex):
        raise ValueError('existing owner exclusion and pinned packed index required')
    if (type(maximum_store_bytes) is not int or not 1 <= maximum_store_bytes <= MAX_ARCHIVE_BYTES
            or type(append_bytes) is not int or not 0 <= append_bytes <= maximum_store_bytes
            or type(append_objects) is not int or not 0 <= append_objects <= MAX_ARCHIVE_OBJECTS):
        raise ValueError('bounded rollover archive quota and append reserve required')
    owner_exclusion.require(store/'publication.lock')
    guard()
    active = _bucket(store/BUCKETS[0],guard)
    ordinary_bytes=ordinary_count=active_bytes=active_count=0
    for path,size in _archive_entries(store,0,include_packed=False):
        guard()
        ordinary_bytes+=size
        ordinary_count+=1
        if path.parent==store/BUCKETS[0]:
            active_bytes+=size
            active_count+=1
    if (active_count,active_bytes)!=(active['objects'],active['bytes']):
        raise ValueError('same active weather bucket required for archive quota')
    standby,files = packed_archive_files(store,index,guard=guard)
    if active['directory'][0] != store.stat().st_dev:
        raise ValueError('same-filesystem weather rollover buckets required')
    standby_bytes = sum(size for _,size in standby)
    packed_bytes = sum(size for _,size in files)
    retained_bytes = ordinary_bytes + standby_bytes + packed_bytes
    retained_objects = ordinary_count + len(standby) + len(files)
    if (active['objects'] + append_objects > MAX_DIRECTORY_OBJECTS
            or retained_objects + append_objects > MAX_ARCHIVE_OBJECTS):
        raise ValueError('packed rollover object quota exhausted')
    if retained_bytes + append_bytes > maximum_store_bytes:
        raise ValueError('packed rollover byte quota exhausted')
    disk = os.statvfs(store)
    if disk.f_bavail * disk.f_frsize < DISK_RESERVE + append_bytes or disk.f_favail < append_objects:
        raise ValueError('packed rollover filesystem reserve unavailable')
    guard()
    owner_exclusion.require(store/'publication.lock')
    return dict(ordinary_archive=dict(objects=ordinary_count,bytes=ordinary_bytes),
                standby=dict(objects=len(standby),bytes=standby_bytes),
                packed=dict(objects=len(files),bytes=packed_bytes),
                retained_objects=retained_objects,retained_bytes=retained_bytes,
                append_objects=append_objects,append_bytes=append_bytes,
                maximum_store_bytes=maximum_store_bytes,maximum_archive_objects=MAX_ARCHIVE_OBJECTS,
                maximum_directory_objects=MAX_DIRECTORY_OBJECTS)
