#!/usr/bin/env python3
"""Capture one bounded private archive evidence copy; no live file collection.

Use the existing resource-admission launcher. The shared production read lock
is nonblocking and is released before any private catalog parsing.
"""
import argparse,time
from pathlib import Path
from household.codec import canonical
from household.state_archive_snapshot import capture_snapshot


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--store',type=Path,required=True)
    p.add_argument('--destination',type=Path,required=True)
    p.add_argument('--maximum-store-bytes',type=int,required=True)
    p.add_argument('--seconds',type=int,default=50)
    args=p.parse_args()
    if not 1<=args.seconds<=50:p.error('snapshot acquisition must be bounded to 1..50 seconds')
    deadline=time.monotonic()+args.seconds
    def guard():
        if time.monotonic()>=deadline:raise TimeoutError('archive snapshot acquisition deadline')
    try:
        value=capture_snapshot(args.store,destination=args.destination,
            maximum_store_bytes=args.maximum_store_bytes,guard=guard)
    except (OSError,ValueError,TimeoutError) as error:
        print('Archive snapshot refused: '+str(error));return 1
    print(canonical(dict(snapshot_id=value['snapshot_id'],objects=len(value['file_sha256']),
        bytes=value['source_index']['total_bytes'],source_lease_active=False,
        collection_authorized=False,source_archive_modified=False)).decode());return 0


if __name__=='__main__':raise SystemExit(main())
