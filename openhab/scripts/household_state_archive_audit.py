#!/usr/bin/env python3
"""Bounded read-only archive audit; no locks held across catalog parsing.

Run through scripts/run-household-job.py with the existing resource limits.
Catalog mode is optimistic: concurrent publication refuses the entire capture.
Reports are new private files outside the original store. No policy is selected.
"""
import argparse
from datetime import datetime,timezone
from pathlib import Path
import os,time
from household.codec import canonical,identity
from household.state_archive_scan import begin_capture,capture_segment,finish_capture,MAX_SEGMENT_OBJECTS
from household.state_monitoring import audit_state_archive
from household.state_storage import MAX_ARCHIVE_BYTES


def inspect_archive(store,*,mode,maximum_store_bytes,segment_objects=128,seconds=60,monotonic=time.monotonic):
    if mode not in ('health','catalog') or type(seconds) is not int or not 1<=seconds<=90:
        raise ValueError('explicit bounded read-only audit required')
    if type(segment_objects) is not int or not 1<=segment_objects<=MAX_SEGMENT_OBJECTS:
        raise ValueError('bounded archive segment size required')
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('explicit installed archive budget required')
    started=monotonic();deadline=started+seconds
    def guard():
        if monotonic()>=deadline:raise TimeoutError('archive audit deadline')
    now=lambda:datetime.now(timezone.utc).isoformat()
    guard();health=audit_state_archive(store,maximum_store_bytes=maximum_store_bytes,now=now());guard()
    catalog=None;segments=[]
    if mode=='catalog':
        index=begin_capture(store,guard=guard)
        for start in range(0,len(index['files']),segment_objects):
            segments.append(capture_segment(index,start=start,stop=min(start+segment_objects,len(index['files'])),guard=guard))
        catalog=finish_capture(index,segments,guard=guard)
    guard()
    report=dict(schema='earthship-household-archive-audit/v1',checked_at=now(),mode=mode,
        elapsed_seconds=monotonic()-started,health=health,catalog_id=None if catalog is None else catalog['catalog_id'],
        catalog_objects=None if catalog is None else len(catalog['objects']),
        catalog_bytes=None if catalog is None else catalog['total_bytes'],segment_count=len(segments),
        external_consumer_inventory_qualified=False,lifecycle_qualified=False,
        execution_authorized=False,archive_modified=False,automatic_actuation=False)
    report['audit_id']=identity(report)
    return report,catalog


def run_audit(store,report_directory,**options):
    root=Path(store);output=Path(report_directory)
    if not root.is_absolute() or root.resolve()!=root or not output.is_absolute() or output.resolve()!=output:
        raise ValueError('literal absolute audit paths required')
    if output==root or root in output.parents or output in root.parents:
        raise ValueError('audit reports must be separate from original archive')
    if output.exists():raise ValueError('new audit report directory required')
    # Complete the read-only body before creating a report directory. Failures
    # leave neither partial catalog nor a misleading successful report.
    report,catalog=inspect_archive(root,**options)
    output.mkdir(mode=0o700)
    # The completed report is the final output, after any private catalog.
    for name,value in [*([('CATALOG.json',catalog)] if catalog is not None else []),('REPORT.json',report)]:
        fd=os.open(output/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as stream:stream.write(canonical(value))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--store',type=Path,required=True)
    p.add_argument('--report-directory',type=Path,required=True)
    p.add_argument('--maximum-store-bytes',type=int,required=True)
    p.add_argument('--mode',choices=['health','catalog'],default='health')
    p.add_argument('--segment-objects',type=int,default=128)
    p.add_argument('--seconds',type=int,default=60)
    args=p.parse_args()
    try:
        report=run_audit(args.store,args.report_directory,mode=args.mode,
            maximum_store_bytes=args.maximum_store_bytes,segment_objects=args.segment_objects,seconds=args.seconds)
    except (OSError,ValueError,TimeoutError) as error:
        print('Archive audit refused: '+str(error));return 1
    print(canonical(report).decode());return 0


if __name__=='__main__':raise SystemExit(main())
