#!/usr/bin/env python3
"""Read-only retention inspection or isolated shadow rehearsal. No live writes."""
import argparse,json,os
from pathlib import Path
from datetime import datetime,timezone
from household.codec import canonical,loads,identity
from household_observation import _private_file

def history_write_capacity(root, *, max_segments, guard, membership_pack=None):
    """Inspect a checkpoint-producing catalog without changing the writer or its index."""
    from household.state_history import HistoryStore, _ledger_lock
    from household.state_history_catalog import (
        _directory, history_membership_capacity, open_history_catalog,
    )
    from household.state_storage import MAX_OBJECTS, iter_entries

    # Use the same shared, nonblocking leases as the readers. Keep the
    # checkpoint inventory stable through the nested membership read.
    with open_history_catalog(root, max_segments=max_segments, guard=guard) as (pin, selection):
        checkpoints = _directory(Path(root) / 'checkpoints')
        with _ledger_lock(checkpoints, exclusive=False, writable=False):
            occupied = 0
            for _ in iter_entries(checkpoints):
                if occupied % 128 == 0:
                    guard()
                # The writer reserves a directory entry before creating a new
                # watermark. The lock file consumes an entry in this same scan.
                occupied += 1
            report = history_membership_capacity(
                root, max_segments=max_segments, guard=guard, membership_pack=membership_pack)
            if report['catalog_sha256'] != pin:
                raise ValueError('catalog changed during history capacity inspection')
            active = HistoryStore(selection['active'], read_only=True).capacity_status(guard=guard)
            guard()

    originals, index = active['originals'], active['index']
    segments = len(selection['retained']) + 1
    retained = sum(row['history']['event_count'] for row in selection['retained'])
    return dict(
        schema='earthship-household-history-write-capacity/v1',
        catalog_sha256=pin,
        membership_manifest_sha256=None if membership_pack is None else membership_pack.manifest_sha256,
        retained_declared_records=retained,
        total_records=retained + active['history']['event_count'],
        segments=dict(used=segments, maximum=max_segments, unassigned=max_segments-segments),
        checkpoint_entries=dict(occupied=occupied, maximum=MAX_OBJECTS, remaining=MAX_OBJECTS-occupied),
        membership=report['membership'], filesystem=report['filesystem'],
        active=dict(history=active['history'], profile_sha256=active['profile_sha256'],
                    originals=originals, index=index,
                    remaining_records=max(0, originals['max_count']-originals['count']),
                    remaining_original_bytes=max(0, originals['max_bytes']-originals['bytes']),
                    remaining_index_bytes=max(0, index['max_bytes']-index['bytes'])),
        automatic_actuation=False,
    )


def score_continuity(owner, shared_store, *, start, hours, now, guard):
    """Inspect indexed UTC samples. Never fill missing hours from newer forecasts."""
    from datetime import timedelta
    from hashlib import sha256
    from household import shared_energy_schedule as schedule
    from household.state_fields import clock
    from household.state_storage import read_private_file, require_private_directory

    if (type(hours) is not int or not 1 <= hours <= 48 or
            start.tzinfo is None or now.tzinfo is None):
        raise ValueError('bounded offset-aware score window required')
    start = start.astimezone(timezone.utc)
    if (start != start.replace(minute=0, second=0, microsecond=0) or
            start + timedelta(hours=hours-1) > now or start < now-timedelta(days=7)):
        raise ValueError('use whole UTC issuance hours within the retained week')
    outcomes = owner / 'outcomes'
    require_private_directory(outcomes)
    path = outcomes / 'shared-index.json'
    original = read_private_file(path, schedule.INDEX_MAX)[0]
    guard()
    index = schedule._index(path, shared_store, now)
    if canonical(index) != original:
        raise ValueError('score index changed or noncanonical')
    rows = []
    for i in range(hours):
        guard()
        hour = (start + timedelta(hours=i)).isoformat()
        row = index['origins'].get(hour)
        if row is None:
            rows.append(dict(hour=hour, status='not_indexed'))
            continue
        issue = clock(row['issued_at'])
        assessed = None
        if row['score_file_sha256'] is not None:
            score = schedule.read_score(outcomes, row)
            assessed = clock(score['inputs']['assessed_at'])
            if assessed > now:
                raise ValueError('future score assessment')
        targets = {}
        for h in schedule.HORIZONS:
            due = issue + timedelta(hours=h, minutes=5)
            if assessed is None or assessed < due:
                status = 'not_mature' if now < due else 'awaiting_assessment'
                soc = load = status
            else:
                target = score['output']['by_horizon'][str(h)]
                soc, load = target['soc']['status'], target['load']['status']
            targets[str(h)] = dict(due_at=due.isoformat(), soc=soc, load=load)
        rows.append(dict(hour=hour, status='indexed', **row, targets=targets,
                         assessed_at=assessed.isoformat() if assessed else None))
    guard()
    if read_private_file(path, schedule.INDEX_MAX)[0] != original:
        raise ValueError('score index changed during audit')
    report = dict(schema='earthship-shared-score-continuity/v1',
                  sampling_policy=index['sampling_policy'], inspected_at=now.isoformat(),
                  index_sha256=sha256(original).hexdigest(), rows=rows)
    if len(canonical(report)) > 65536:
        raise ValueError('bounded score continuity report required')
    return report


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path);p.add_argument('--energy',type=Path);p.add_argument('--component',type=Path)
    p.add_argument('--producer-revision');p.add_argument('--current-selected',action='store_true');p.add_argument('--shadow-store',type=Path)
    p.add_argument('--retention-store',type=Path)
    p.add_argument('--retention-history-catalog',type=Path)
    p.add_argument('--retention-history-max-segments',type=int)
    p.add_argument('--retention-history-membership-pack',type=Path)
    p.add_argument('--retention-history-membership-sha256')
    p.add_argument('--shared-score-owner',type=Path)
    p.add_argument('--shared-thermal-config',type=Path)
    p.add_argument('--analytics-snapshot',type=Path);p.add_argument('--analytics-snapshot-sha256')
    p.add_argument('--analytics-row-id',type=int,action='append')
    p.add_argument('--retention-report-dir',type=Path)
    p.add_argument('--history-write-capacity', action='store_true',
                   help='include active ledger, assigned segments and checkpoint entry budget')
    p.add_argument('--history-membership-catalog',type=Path)
    p.add_argument('--history-membership-max-segments',type=int)
    p.add_argument('--history-membership-pack',type=Path)
    p.add_argument('--history-membership-sha256')
    p.add_argument('--confirmed-health', type=Path)
    p.add_argument('--retained-state-id')
    p.add_argument('--unmarked-receipt-store',type=Path,help='inspect unissued receipts without an availability marker')
    p.add_argument('--candidate-inventory-store',type=Path,help='read-only partitioned marker inventory at scan start')
    p.add_argument('--candidate-schedule-store', type=Path, help='read-only multiday schedule capacity or pinned retention graph')
    p.add_argument('--candidate-schedule-index-sha256')
    p.add_argument('--candidate-schedule-receipt-selection', type=Path)
    p.add_argument('--candidate-schedule-receipt-selection-sha256')
    p.add_argument('--retention-seconds',type=int,help='deadline for pinned candidate schedule inspection (default 150s, maximum 180s)')
    p.add_argument('--score-continuity-store', type=Path, help='shared state store for private hourly coverage audit')
    p.add_argument('--score-hour-start', help='first issuance hour with UTC offset')
    p.add_argument('--score-hours', type=int, help='1 to 48 elapsed issuance hours')
    a=p.parse_args(argv);os.umask(0o077)
    continuity = {'score_continuity_store', 'score_hour_start', 'score_hours'}
    if any(getattr(a, key) is not None for key in continuity):
        from time import monotonic
        from household.state_fields import clock
        required = continuity | {'shared_score_owner'}
        if (any(getattr(a, key) is None for key in required) or
                any(v is not None and v is not False for k,v in vars(a).items() if k not in required)):
            p.error('score continuity needs only the score owner, shared store, start and hour count')
        deadline = monotonic() + 30
        def score_guard():
            if monotonic() >= deadline:
                raise TimeoutError('score continuity audit deadline')
        report = score_continuity(a.shared_score_owner, a.score_continuity_store,
                                  start=clock(a.score_hour_start), hours=a.score_hours,
                                  now=datetime.now(timezone.utc), guard=score_guard)
        print(canonical(report).decode())
        return 0
    schedule_options = {'candidate_schedule_store', 'candidate_schedule_index_sha256',
                        'candidate_schedule_receipt_selection', 'candidate_schedule_receipt_selection_sha256'}
    if a.unmarked_receipt_store is not None:
        from time import monotonic
        from household.unmarked_receipts import inspect_unmarked_receipts

        if any(value is not None and value is not False for key,value in vars(a).items() if key!='unmarked_receipt_store'):
            p.error('unmarked receipts require a separate inspection')
        deadline = monotonic() + 120

        def receipt_guard():
            if monotonic() >= deadline:
                raise TimeoutError('unmarked receipt inspection deadline')

        report = inspect_unmarked_receipts(owner_store=a.unmarked_receipt_store,
            now=datetime.now(timezone.utc).isoformat(),guard=receipt_guard)
        print(canonical(report).decode())
        return 0
    if a.candidate_inventory_store is not None:
        from time import monotonic
        from household.candidate_inventory import inspect_candidate_inventory
        from household.state_fields import DIGEST

        allowed = {'candidate_inventory_store', 'candidate_schedule_receipt_selection',
                   'candidate_schedule_receipt_selection_sha256'}
        if any(value is not None and value is not False for key,value in vars(a).items() if key not in allowed):
            p.error('candidate inventory is a separate inspection')
        path = a.candidate_schedule_receipt_selection
        pin = a.candidate_schedule_receipt_selection_sha256
        if (path is None) != (pin is None) or (pin is not None and not DIGEST.fullmatch(pin)):
            p.error('paired receipt selection and digest required')
        selection = None if path is None else dict(path=str(path), sha256=pin)
        deadline = monotonic() + 1200

        def inventory_guard():
            if monotonic() >= deadline:
                raise TimeoutError('candidate inventory inspection deadline')

        report = inspect_candidate_inventory(owner_store=a.candidate_inventory_store,
            now=datetime.now(timezone.utc).isoformat(),receipt_selection=selection,guard=inventory_guard)
        print(canonical(report).decode())
        return 0
    if a.retention_seconds is not None or any(getattr(a, key) is not None for key in schedule_options):
        from household.state_fields import DIGEST

        if a.candidate_schedule_store is None:
            p.error('candidate schedule owner store required')
        allowed = schedule_options | ({'retention_seconds'} if a.candidate_schedule_index_sha256 is not None else set())
        if any(value is not None and value is not False for key, value in vars(a).items() if key not in allowed):
            p.error('candidate schedule inspection is separate from other audit modes')
        selection_path = a.candidate_schedule_receipt_selection
        selection_pin = a.candidate_schedule_receipt_selection_sha256
        index_pin = a.candidate_schedule_index_sha256
        if ((selection_path is None) != (selection_pin is None)
                or (selection_pin is not None and (index_pin is None or not DIGEST.fullmatch(selection_pin)))):
            p.error('pinned index and paired receipt selection required')
        if index_pin is not None:
            if not DIGEST.fullmatch(index_pin):
                p.error('candidate schedule index must have a lowercase SHA-256 pin')
            seconds = 150 if a.retention_seconds is None else a.retention_seconds
            if not 1 <= seconds <= 180:
                p.error('bounded candidate schedule inspection deadline required')
            from time import monotonic
            from household.state_archive_schedule import inspect_candidate_schedule

            deadline = monotonic() + seconds

            def guard():
                if monotonic() >= deadline:
                    raise TimeoutError('candidate schedule retention inspection deadline')

            selection = None if selection_path is None else dict(path=str(selection_path), sha256=selection_pin)
            report = inspect_candidate_schedule(owner_store=a.candidate_schedule_store, index_sha256=index_pin,
                                                now=datetime.now(timezone.utc).isoformat(),
                                                receipt_selection=selection, guard=guard)
            print(canonical(report).decode())
            return 0
        from household.multiday_schedule import audit_schedule_capacity

        report = audit_schedule_capacity(a.candidate_schedule_store)
        report.update(schema='earthship-multiday-candidate-schedule-capacity/v1',
                      evaluated_at=datetime.now(timezone.utc).isoformat(), automatic_actuation=False)
        print(canonical(report).decode())
        return 0
    if a.retained_state_id is not None and a.confirmed_health is None:
        p.error('retained state id requires confirmed health')
    if a.confirmed_health is not None:
        if any(value is not None and value is not False for key,value in vars(a).items()
               if key not in ('confirmed_health','retained_state_id')):
            p.error('confirmed health is a separate read-only mode')
        from household.state_monitoring import confirmed_health
        from time import monotonic
        deadline = monotonic()+5
        def check():
            if monotonic() >= deadline:
                raise TimeoutError('confirmed health inspection deadline')
        report = confirmed_health(a.confirmed_health, retained_id=a.retained_state_id, now=datetime.now(timezone.utc).isoformat(), guard=check)
        raw = canonical(report)
        if len(raw)>1048576:
            raise ValueError('confirmed health report too large')
        check()
        print(raw.decode())
        return 0
    membership_options={'history_membership_catalog','history_membership_max_segments',
                        'history_membership_pack','history_membership_sha256'}
    if a.history_write_capacity or any(getattr(a,name) is not None for name in membership_options):
        if a.history_membership_catalog is None or not a.history_membership_max_segments or a.history_membership_max_segments<1:
            p.error('membership capacity inspection requires the catalog and its positive segment bound')
        if (a.history_membership_pack is None)!=(a.history_membership_sha256 is None):
            p.error('paired membership pack and manifest SHA-256 required')
        if any(value for name,value in vars(a).items() if name not in membership_options and name != 'history_write_capacity'):
            p.error('membership capacity inspection is separate from other audit modes')
        from time import monotonic
        from household.state_history_catalog import history_membership_capacity
        archive=None
        if a.history_membership_pack is not None:
            from household.state_history_membership_pack import HistoryMembershipPack
            archive=HistoryMembershipPack(a.history_membership_pack,catalog=a.history_membership_catalog,
                                          manifest_sha256=a.history_membership_sha256)
        deadline=monotonic()+5

        def guard():
            if monotonic()>=deadline:
                raise TimeoutError('history membership capacity inspection deadline')

        inspect=history_write_capacity if a.history_write_capacity else history_membership_capacity
        report=inspect(a.history_membership_catalog,
            max_segments=a.history_membership_max_segments,guard=guard,membership_pack=archive)
        report['evaluated_at']=datetime.now(timezone.utc).isoformat()
        print(canonical(report).decode())
        return 0
    history_requested=a.retention_history_catalog is not None or a.retention_history_max_segments is not None
    if history_requested and (a.retention_store is None or a.retention_history_catalog is None
            or a.retention_history_max_segments is None or a.retention_history_max_segments<1):
        p.error('paired history catalog and positive segment bound require a retention store')
    if (a.retention_history_membership_pack is None)!=(a.retention_history_membership_sha256 is None):
        p.error('paired history membership archive directory and digest required')
    if a.retention_history_membership_pack is not None and not history_requested:
        p.error('packed membership requires the exact retention history catalog')
    if a.retention_store:
        if any([a.producer_revision,a.current_selected,a.plan,a.energy,a.component,a.shadow_store]):p.error('retention inspection and shadow assembly are separate modes')
        if bool(a.analytics_snapshot)!=bool(a.analytics_snapshot_sha256) or a.analytics_row_id is not None and a.analytics_snapshot is None:p.error('explicit snapshot and byte pin required for analytics roots')
        if a.analytics_snapshot_sha256 is not None and (len(a.analytics_snapshot_sha256)!=64 or any(c not in '0123456789abcdef' for c in a.analytics_snapshot_sha256)):
            p.error('analytics snapshot byte pin must be a lowercase SHA-256 digest')
        from household.state_archive_catalog import capture,protected_plan
        from household.state_archive_analytics import bind_analytics_consumers,protected_analytics_plan
        catalog=capture(a.retention_store);binding=None
        if a.analytics_snapshot is not None:
            binding=bind_analytics_consumers(catalog,snapshot_path=a.analytics_snapshot,snapshot_sha256=a.analytics_snapshot_sha256,row_ids=a.analytics_row_id)
        now=datetime.now(timezone.utc).isoformat()
        score_proof=None;roots=None
        if a.shared_score_owner is not None:
            from household.shared_energy_retention import capture as capture_scores,revalidate as revalidate_scores
            score_proof=capture_scores(a.shared_score_owner,catalog=catalog,now=now)
            roots=score_proof['roots']
        thermal_proof=None
        if a.shared_thermal_config is not None:
            from household.shared_thermal_retention import capture as capture_thermal,revalidate as revalidate_thermal
            thermal_proof=capture_thermal(a.shared_thermal_config,catalog=catalog,now=now)
            roots={} if roots is None else {k:list(v) for k,v in roots.items()}
            for kind,values in thermal_proof['roots'].items():roots[kind]=list(dict.fromkeys([*roots.get(kind,[]),*values]))
        membership_pack=None
        if a.retention_history_membership_pack is not None:
            from household.state_history_membership_pack import HistoryMembershipPack
            membership_pack=HistoryMembershipPack(a.retention_history_membership_pack,
                catalog=a.retention_history_catalog,manifest_sha256=a.retention_history_membership_sha256)
        history_options=dict(history_catalog=a.retention_history_catalog,history_max_segments=a.retention_history_max_segments,
                             history_membership_pack=membership_pack)
        plan=protected_plan(catalog,now=now,consumer_roots=roots,**history_options) if binding is None else protected_analytics_plan(catalog,binding,now=now,consumer_roots=roots,**history_options)
        history_proof=plan.get('history_retention')
        if score_proof is not None:
            revalidate_scores(score_proof,catalog=catalog)
            plan['shared_score_consumer_proof_id']=score_proof['proof_id']
            plan.pop('plan_id');plan['plan_id']=identity(plan)
        if thermal_proof is not None:
            revalidate_thermal(thermal_proof,catalog=catalog)
            plan['shared_thermal_consumer_proof_id']=thermal_proof['proof_id']
            plan.pop('plan_id');plan['plan_id']=identity(plan)
        if a.retention_report_dir:
            report=a.retention_report_dir.absolute();store=a.retention_store.absolute();live=Path.home()/'.local/state/household-intel'
            if (report.resolve()!=report or report==store or store in report.parents or report in store.parents
                    or report==live or live in report.parents):raise ValueError('isolated new audit report namespace required')
            if a.shared_score_owner is not None:
                owner=a.shared_score_owner.absolute()
                if report==owner or owner in report.parents or report in owner.parents:raise ValueError('audit reports must be isolated from the scorer owner')
            if thermal_proof is not None:
                owner=Path(thermal_proof['owner_store'])
                protected=[owner,Path(thermal_proof['config_path']).parent,Path(thermal_proof['shared_lock']).parent]
                protected.extend(Path(name).parent for name in thermal_proof['external_query_files'])
                if any(report==path or path in report.parents or report in path.parents for path in protected):
                    raise ValueError('audit report must be isolated from thermal evidence')
            if history_proof is not None:
                protected=[Path(history_proof['history_catalog']),*map(Path,history_proof['ledger_directories'])]
                if membership_pack is not None:
                    protected.append(membership_pack.directory)
                if any(report==path or path in report.parents or report in path.parents for path in protected):
                    raise ValueError('audit report must be isolated from retained history')
                from household.state_history_retention import capture_history_retention
                if capture_history_retention(a.retention_history_catalog,watermarks=set(history_proof['checkpoints']),
                        max_segments=a.retention_history_max_segments,guard=lambda:None,membership_pack=membership_pack)!=history_proof:
                    raise ValueError('history custody changed before report publication')
            report.mkdir(mode=0o700)
            if history_proof is not None:
                with (report/'HISTORY_RETENTION.json').open('xb') as stream:stream.write(canonical(history_proof))
            for name,value in [('CATALOG.json',catalog),('PLAN.json',plan),*([('ANALYTICS_BINDING.json',binding)] if binding is not None else []),*([('SHARED_SCORE_ROOTS.json',score_proof)] if score_proof is not None else []),*([('SHARED_THERMAL_ROOTS.json',thermal_proof)] if thermal_proof is not None else [])]:
                with (report/name).open('xb') as stream:stream.write(canonical(value))
        print(json.dumps(dict(schema='earthship-state-retention-audit/v3' if thermal_proof is not None else 'earthship-state-retention-audit/v1' if score_proof is None else 'earthship-state-retention-audit/v2',assessed_at=now,catalog_id=catalog['catalog_id'],objects=len(catalog['objects']),bytes=catalog['total_bytes'],
            plan_id=plan['plan_id'],analytics_binding_id=None if binding is None else binding['binding_id'],analytics_snapshot_at=None if binding is None else binding['snapshot_at'],
            analytics_rows=0 if binding is None else len(binding['selected_rows']),analytics_snapshot_claims_complete=False if binding is None else binding['snapshot_claims_complete'],
            **({} if score_proof is None else dict(shared_score_proof_id=score_proof['proof_id'],shared_score_indexed_origins=score_proof['indexed_origins'],shared_score_retained_revisions=score_proof['retained_score_revisions'],global_consumer_inventory_qualified=False)),
            **({} if thermal_proof is None else dict(shared_thermal_proof_id=thermal_proof['proof_id'],shared_thermal_indexed_origins=thermal_proof['indexed_origins'],shared_thermal_retained_revisions=thermal_proof['retained_score_revisions'],shared_thermal_query_files=len(thermal_proof['external_query_files']),global_thermal_consumer_inventory_qualified=False)),
            **({} if history_proof is None else dict(history_retention_proof_id=history_proof['proof_id'],history_retained_checkpoints=len(history_proof['checkpoints']))),
            collection_candidates=len(plan['collection_candidates']),execution_authorized=False,live_database_inventory_qualified=False,production_changed=False,automatic_actuation=False)))
        return 0
    if any([a.analytics_snapshot,a.analytics_snapshot_sha256,a.analytics_row_id,a.retention_report_dir,a.shared_score_owner,a.shared_thermal_config]):p.error('retention options require an explicit retention store')
    if not a.producer_revision or not a.shadow_store:p.error('shadow rehearsal requires producer revision and isolated shadow store')
    from household.state_cycle import assemble_cycle_state
    from household.state_publication import publish_household_state,read_current
    target=a.shadow_store.absolute()
    # Shadow rehearsal cannot overwrite the operational household-intel namespace.
    live=Path.home()/'.local/state/household-intel'
    if target==live or live in target.parents:raise ValueError('isolated shadow namespace required')
    originals=[]
    def read(path,limit):
        original=_private_file(path,limit);originals.append((path,original));return loads(original[0])
    def guard():
        for path,original in originals:
            if _private_file(path,len(original[0])+1)!=original:raise ValueError('retained audit source changed')
    if a.current_selected:
        if a.plan or a.energy:raise ValueError('one source selection mode required')
        from household_native_training import effective_selection
        from component_household_files import read_current_originals,unchanged_current
        before=effective_selection();current=read_current_originals(before['stage'],live/'observation.json',guard=guard)
        if current is None:raise ValueError('current completed cycle unavailable')
        plan=current['plan'];energy=current['energy']
        originals.extend([(current['originals'][0],current['originals'][1]),(current['originals'][2],current['originals'][3])])
        def selected_guard():
            guard();unchanged_current(current)
            if effective_selection()!=before:raise ValueError('selected owner changed')
    else:
        if not a.plan or not a.energy:raise ValueError('explicit immutable plan and energy originals required')
        plan=read(a.plan,2097152);energy=read(a.energy,262144);selected_guard=guard
    component=None if a.component is None else read(a.component,2097152)
    previous=read_current(target)
    state=assemble_cycle_state(record=plan,energy=energy,component=component,previous_state=previous,producer_revision=a.producer_revision,now=datetime.now(timezone.utc).isoformat())
    publish_household_state(state,store=target,expected_current_id=None if previous is None else previous['state_id'],guard=selected_guard)
    print(json.dumps({'status':'shadow_assembled','state_id':state['state_id'],'bundle_id':state['forecast']['bundle_id'],
      'origin':state['forecast']['origin'],'product_count':len(state['forecast']['products']),
      'custody_checked':True,'numerical_replay_performed':False,'production_changed':False,'automatic_actuation':False}))
    return 0
if __name__=='__main__':raise SystemExit(main())
