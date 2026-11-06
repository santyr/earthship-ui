#!/usr/bin/env python3
"""Read-only state/retention inspection or isolated shadow rehearsal. No live writes."""
import argparse,json,os
from hashlib import sha256
from pathlib import Path
from datetime import datetime,timezone
from household.codec import canonical,loads,identity
from household_observation import _private_file

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path);p.add_argument('--energy',type=Path);p.add_argument('--component',type=Path)
    p.add_argument('--producer-revision');p.add_argument('--current-selected',action='store_true');p.add_argument('--shadow-store',type=Path)
    p.add_argument('--retention-store',type=Path)
    p.add_argument('--retention-catalog',type=Path,help='completed paged catalog for this exact retention store')
    p.add_argument('--shared-score-owner',type=Path)
    p.add_argument('--shared-thermal-config',type=Path)
    p.add_argument('--shared-weather-census',type=Path)
    p.add_argument('--shared-weather-census-sha256')
    p.add_argument('--weather-observation-custody',action='store_true')
    p.add_argument('--analytics-census',type=Path)
    p.add_argument('--analytics-census-sha256')
    p.add_argument('--retention-partition-rows',type=int)
    p.add_argument('--retention-seconds',type=int)
    p.add_argument('--analytics-snapshot',type=Path);p.add_argument('--analytics-snapshot-sha256')
    p.add_argument('--analytics-row-id',type=int,action='append')
    p.add_argument('--retention-report-dir',type=Path)
    p.add_argument('--state-health-store',type=Path)
    p.add_argument('--compare-preceding-state',action='store_true')
    a=p.parse_args(argv);os.umask(0o077)
    composed_retention=a.weather_observation_custody or any(v is not None for v in (
        a.shared_weather_census,a.shared_weather_census_sha256,a.analytics_census,a.analytics_census_sha256,a.retention_partition_rows,a.retention_seconds))
    if composed_retention:
        if not a.retention_store:p.error('retention options require an explicit retention store')
        from household.state_retention_audit import validate_options
        try:
            validate_options(analytics_census=a.analytics_census,analytics_census_sha256=a.analytics_census_sha256,
                weather_census=a.shared_weather_census,weather_census_sha256=a.shared_weather_census_sha256,
                observations=a.weather_observation_custody,partition_rows=a.retention_partition_rows,
                seconds=60 if a.retention_seconds is None else a.retention_seconds,
                analytics_snapshot=a.analytics_snapshot,analytics_snapshot_sha256=a.analytics_snapshot_sha256,analytics_row_ids=a.analytics_row_id)
        except ValueError as error:p.error(str(error))
    if a.state_health_store:
        if any(value for name,value in vars(a).items() if name not in ('state_health_store','compare_preceding_state')):
            p.error('state health inspection is separate from retention/shadow modes')
        from household.state_publication import read_current
        from household.state_contracts import MAX_STATE_BYTES
        from household.state_monitoring import audit_household_state
        state=read_current(a.state_health_store)
        if state is None:raise ValueError('committed state required for health inspection')
        previous=None
        if a.compare_preceding_state and state['previous_state_id'] is not None:
            previous=loads(_private_file(a.state_health_store/'objects'/(state['previous_state_id']+'.json'),MAX_STATE_BYTES)[0])
        report=audit_household_state(state,now=datetime.now(timezone.utc).isoformat(),previous_state=previous)
        current=read_current(a.state_health_store)
        if current is None or current['state_id']!=state['state_id']:
            raise ValueError('selected state changed during health inspection')
        print(canonical(report).decode());return 0
    if a.compare_preceding_state:p.error('state health store required for predecessor comparison')
    if a.retention_store:
        if any([a.producer_revision,a.current_selected,a.plan,a.energy,a.component,a.shadow_store]):p.error('retention inspection and shadow assembly are separate modes')
        if composed_retention:
            from household.state_retention_audit import run_retention_audit
            report=run_retention_audit(a.retention_store,catalog_directory=a.retention_catalog,
                analytics_census=a.analytics_census,analytics_census_sha256=a.analytics_census_sha256,
                weather_census=a.shared_weather_census,weather_census_sha256=a.shared_weather_census_sha256,
                observations=a.weather_observation_custody,partition_rows=a.retention_partition_rows,
                seconds=60 if a.retention_seconds is None else a.retention_seconds,report_directory=a.retention_report_dir,
                analytics_snapshot=a.analytics_snapshot,analytics_snapshot_sha256=a.analytics_snapshot_sha256,analytics_row_ids=a.analytics_row_id,
                shared_score_owner=a.shared_score_owner,shared_thermal_config=a.shared_thermal_config)
            print(canonical(report).decode());return 0
        if bool(a.analytics_snapshot)!=bool(a.analytics_snapshot_sha256) or a.analytics_row_id is not None and a.analytics_snapshot is None:p.error('explicit snapshot and byte pin required for analytics roots')
        if a.analytics_snapshot_sha256 is not None and (len(a.analytics_snapshot_sha256)!=64 or any(c not in '0123456789abcdef' for c in a.analytics_snapshot_sha256)):
            p.error('analytics snapshot byte pin must be a lowercase SHA-256 digest')
        from household.state_archive_catalog import capture,protected_plan
        from household.state_archive_analytics import bind_analytics_consumers,protected_analytics_plan
        catalog_pages=None
        if a.retention_catalog is None:catalog=capture(a.retention_store)
        else:
            from household.state_archive_catalog_pages import open_catalog
            catalog_pages=open_catalog(a.retention_catalog.absolute());catalog=catalog_pages
            if Path(catalog['store'])!=a.retention_store.absolute():raise ValueError('paged catalog belongs to a different retention store')
        binding=None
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
        plan=protected_plan(catalog,now=now,consumer_roots=roots) if binding is None else protected_analytics_plan(catalog,binding,now=now,consumer_roots=roots)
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
            if catalog_pages is not None:
                metadata=catalog_pages.directory
                if report==metadata or metadata in report.parents or report in metadata.parents:raise ValueError('audit reports must be isolated from catalog pages')
            if a.shared_score_owner is not None:
                owner=a.shared_score_owner.absolute()
                if report==owner or owner in report.parents or report in owner.parents:raise ValueError('audit reports must be isolated from the scorer owner')
            if thermal_proof is not None:
                owner=Path(thermal_proof['owner_store'])
                protected=[owner,Path(thermal_proof['config_path']).parent,Path(thermal_proof['shared_lock']).parent]
                protected.extend(Path(name).parent for name in thermal_proof['external_query_files'])
                if any(report==path or path in report.parents or report in path.parents for path in protected):
                    raise ValueError('audit report must be isolated from thermal evidence')
            report.mkdir(mode=0o700)
            catalog_report=('CATALOG.json',catalog) if catalog_pages is None else ('CATALOG_REFERENCE.json',dict(
                schema='earthship-paged-catalog-reference/v1',directory=str(catalog_pages.directory),catalog_id=catalog['catalog_id'],
                manifest_id=loads(catalog_pages.content)['manifest_id'],manifest_bytes_sha256=sha256(catalog_pages.content).hexdigest()))
            for name,value in [catalog_report,('PLAN.json',plan),*([('ANALYTICS_BINDING.json',binding)] if binding is not None else []),*([('SHARED_SCORE_ROOTS.json',score_proof)] if score_proof is not None else []),*([('SHARED_THERMAL_ROOTS.json',thermal_proof)] if thermal_proof is not None else [])]:
                with (report/name).open('xb') as stream:stream.write(canonical(value))
        print(json.dumps(dict(schema='earthship-state-retention-audit/v4' if catalog_pages is not None else 'earthship-state-retention-audit/v3' if thermal_proof is not None else 'earthship-state-retention-audit/v1' if score_proof is None else 'earthship-state-retention-audit/v2',assessed_at=now,catalog_id=catalog['catalog_id'],objects=len(catalog['objects']),bytes=catalog['total_bytes'],
            plan_id=plan['plan_id'],analytics_binding_id=None if binding is None else binding['binding_id'],analytics_snapshot_at=None if binding is None else binding['snapshot_at'],
            analytics_rows=0 if binding is None else len(binding['selected_rows']),analytics_snapshot_claims_complete=False if binding is None else binding['snapshot_claims_complete'],
            **({} if score_proof is None else dict(shared_score_proof_id=score_proof['proof_id'],shared_score_indexed_origins=score_proof['indexed_origins'],shared_score_retained_revisions=score_proof['retained_score_revisions'],global_consumer_inventory_qualified=False)),
            **({} if thermal_proof is None else dict(shared_thermal_proof_id=thermal_proof['proof_id'],shared_thermal_indexed_origins=thermal_proof['indexed_origins'],shared_thermal_retained_revisions=thermal_proof['retained_score_revisions'],shared_thermal_query_files=len(thermal_proof['external_query_files']),global_thermal_consumer_inventory_qualified=False)),
            **({} if catalog_pages is None else dict(catalog_manifest_id=loads(catalog_pages.content)['manifest_id'],catalog_pages=len(loads(catalog_pages.content)['pages']))),
            collection_candidates=len(plan['collection_candidates']),execution_authorized=False,live_database_inventory_qualified=False,production_changed=False,automatic_actuation=False)))
        return 0
    if any([a.analytics_snapshot,a.analytics_snapshot_sha256,a.analytics_row_id,a.retention_report_dir,a.shared_score_owner,a.shared_thermal_config,a.retention_catalog]):p.error('retention options require an explicit retention store')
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
