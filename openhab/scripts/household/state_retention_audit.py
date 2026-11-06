"""Bounded operator audit over explicitly pinned, dated consumer evidence.

Only new private reports are written. Original consumer clocks, ownership,
unknown lifetimes and collection refusal survive report composition.
"""
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
import os,time
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import read_private_file
from .state_archive_catalog import capture,protected_plan,revalidate as revalidate_catalog,signature,MAX_FILE


def validate_options(*,analytics_census=None,analytics_census_sha256=None,weather_census=None,weather_census_sha256=None,
                     observations=False,partition_rows=None,seconds=60,analytics_snapshot=None,analytics_snapshot_sha256=None,analytics_row_ids=None):
    for path,pin in ((analytics_census,analytics_census_sha256),(weather_census,weather_census_sha256),(analytics_snapshot,analytics_snapshot_sha256)):
        if (path is None)!=(pin is None) or pin is not None and (not isinstance(pin,str) or not DIGEST.fullmatch(pin)):
            raise ValueError('paired input path and lowercase SHA-256 required')
    if analytics_census is not None and analytics_snapshot is not None:raise ValueError('one analytics evidence mode required')
    if analytics_row_ids is not None and analytics_snapshot is None:raise ValueError('row selection requires the legacy analytics snapshot')
    if observations and weather_census is None:raise ValueError('weather observations require an explicit weather census')
    if partition_rows is not None and (type(partition_rows) is not int or not 1<=partition_rows<=4096):raise ValueError('bounded explicit partition size required')
    if type(seconds) is not int or not 1<=seconds<=180:raise ValueError('bounded audit deadline required')


def _literal(value):
    path=Path(value).absolute()
    if path.resolve()!=path:raise ValueError('literal audit input/output path required')
    return path


def _separate(output,paths):
    if any(output==path or path in output.parents or output in path.parents for path in paths):
        raise ValueError('audit reports must be isolated from every input and owner namespace')


def run_retention_audit(store,*,catalog_directory=None,analytics_census=None,analytics_census_sha256=None,
        weather_census=None,weather_census_sha256=None,observations=False,partition_rows=None,seconds=60,
        report_directory=None,analytics_snapshot=None,analytics_snapshot_sha256=None,analytics_row_ids=None,
        shared_score_owner=None,shared_thermal_config=None,monotonic=None):
    validate_options(analytics_census=analytics_census,analytics_census_sha256=analytics_census_sha256,
        weather_census=weather_census,weather_census_sha256=weather_census_sha256,observations=observations,
        partition_rows=partition_rows,seconds=seconds,analytics_snapshot=analytics_snapshot,
        analytics_snapshot_sha256=analytics_snapshot_sha256,analytics_row_ids=analytics_row_ids)
    monotonic=time.monotonic if monotonic is None else monotonic;started=monotonic()
    def guard():
        if monotonic()-started>=seconds:raise TimeoutError('retention audit deadline')
    guard();store=_literal(store);output=None if report_directory is None else _literal(report_directory)
    protected=[store,Path.home()/'.local/state/household-intel'];watched={};pins={}
    if catalog_directory is not None:protected.append(_literal(catalog_directory))
    if shared_score_owner is not None:protected.append(_literal(shared_score_owner))
    if shared_thermal_config is not None:protected.append(_literal(shared_thermal_config).parent)
    for path in (analytics_census,weather_census,analytics_snapshot):
        if path is not None:protected.append(_literal(path).parent)
    def isolate():
        if output is not None:_separate(output,protected)
    isolate()
    if output is not None and output.exists():raise FileExistsError('new isolated audit report directory required')
    def read_input(path,pin):
        guard();path=_literal(path);before=signature(path);raw=read_private_file(path,MAX_FILE)[0]
        if signature(path)!=before or sha256(raw).hexdigest()!=pin:raise ValueError('pinned audit input changed or bytes differ')
        watched[str(path)]=before;pins[str(path)]=pin
        return loads(raw)
    def watch(rows):
        for row in rows:
            guard();name=row['path'];sig=row['signature']
            if name in watched and watched[name]!=sig:raise ValueError('audit evidence changed between bindings')
            watched[name]=sig;protected.append(Path(name).parent)
    weather=None;analytics_data=None
    if weather_census is not None:
        from .shared_weather_retention import _snapshot
        weather=_snapshot(read_input(weather_census,weather_census_sha256));protected.append(_literal(weather['database']).parent)
    if analytics_census is not None:analytics_data=read_input(analytics_census,analytics_census_sha256)
    if analytics_snapshot is not None:analytics_data=read_input(analytics_snapshot,analytics_snapshot_sha256)
    isolate();guard();pages=None
    if catalog_directory is None:catalog=capture(store,guard=guard)
    else:
        from .state_archive_catalog_pages import open_catalog
        pages=open_catalog(_literal(catalog_directory),guard=guard);catalog=pages
        if Path(catalog['store'])!=store:raise ValueError('paged catalog belongs to a different retention store')
    now=datetime.now(timezone.utc).isoformat();roots={};binding=None;weather_proof=None;observation_proof=None;score_proof=None;thermal_proof=None
    def merge(values):
        for kind,ids in values.items():roots[kind]=list(dict.fromkeys([*roots.get(kind,[]),*ids]))
    if analytics_census is not None:
        from .state_archive_analytics_census import bind_census_roots
        if clock(analytics_data['snapshot_at'])>clock(now):raise ValueError('analytics census cannot postdate audit')
        binding=bind_census_roots(catalog,census_path=_literal(analytics_census),census_sha256=analytics_census_sha256,guard=guard)
        watch(binding.get('manifest_files',[]))
        for page in binding['page_bindings']:watch(page['files'])
        merge(binding['roots'])
    elif analytics_snapshot is not None:
        from .state_archive_analytics import bind_analytics_consumers
        if clock(analytics_data['snapshot_at'])>clock(now):raise ValueError('analytics snapshot cannot postdate audit')
        binding=bind_analytics_consumers(catalog,snapshot_path=_literal(analytics_snapshot),snapshot_sha256=analytics_snapshot_sha256,row_ids=analytics_row_ids,guard=guard)
        watch(binding['files']);merge(binding['roots'])
    if shared_score_owner is not None:
        from .shared_energy_retention import capture as capture_scores
        score_proof=capture_scores(_literal(shared_score_owner),catalog=catalog,now=now,guard=guard);merge(score_proof['roots'])
    if shared_thermal_config is not None:
        from .shared_thermal_retention import capture as capture_thermal
        thermal_proof=capture_thermal(_literal(shared_thermal_config),catalog=catalog,now=now,guard=guard);merge(thermal_proof['roots'])
        protected.extend([Path(thermal_proof['owner_store']),Path(thermal_proof['shared_lock']).parent])
        protected.extend(Path(name).parent for name in thermal_proof['external_query_files'])
    if weather is not None:
        from .shared_weather_retention import bind_census
        if clock(weather['captured_at'])>clock(now):raise ValueError('weather census cannot postdate audit')
        weather_proof=bind_census(weather,catalog=catalog,guard=guard);merge(weather_proof['roots'])
    observation_composition=observation_plan=None
    if observations:
        from .shared_weather_observation_custody import capture as capture_observations
        from .state_retention_partitions import compose_custody_partitions,plan_partitioned_retention
        observation_proof=capture_observations(weather,catalog=catalog,guard=guard)
        if observation_proof['consumer_proof_id']!=weather_proof['proof_id']:raise ValueError('same weather consumer/measurement binding required')
        protected.append(Path(observation_proof['observation_directory']))
        observation_composition=compose_custody_partitions([dict(authority='weather_observations',artifact=observation_proof,artifact_sha256=identity(observation_proof))],guard=guard)
        observation_plan=plan_partitioned_retention(observation_composition,now=now,guard=guard)
    isolate();plan=protected_plan(catalog,now=now,consumer_roots=roots,guard=guard,
        **({} if partition_rows is None else dict(partition_rows=partition_rows)))
    if binding is not None:plan['analytics_binding_id']=binding['binding_id']
    if score_proof is not None:
        from .shared_energy_retention import revalidate as revalidate_scores
        revalidate_scores(score_proof,catalog=catalog,guard=guard);plan['shared_score_consumer_proof_id']=score_proof['proof_id']
    if thermal_proof is not None:
        from .shared_thermal_retention import revalidate as revalidate_thermal
        revalidate_thermal(thermal_proof,catalog=catalog,guard=guard);plan['shared_thermal_consumer_proof_id']=thermal_proof['proof_id']
    if weather_proof is not None:plan.update(shared_weather_consumer_proof_id=weather_proof['proof_id'],shared_weather_live_consumer_inventory_qualified=False)
    if observation_proof is not None:
        from .shared_weather_observation_custody import revalidate as revalidate_observations
        revalidate_observations(observation_proof,guard=guard);plan['weather_observation_custody_id']=observation_proof['custody_id']
    plan.pop('plan_id');plan['plan_id']=identity(plan)
    for name,sig in watched.items():
        guard()
        if signature(Path(name))!=sig:raise ValueError('pinned audit input changed after binding')
    revalidate_catalog(catalog,guard=guard);isolate();guard()
    report=dict(schema='earthship-state-retention-audit/v5',assessed_at=now,elapsed_seconds=monotonic()-started,
        catalog_id=catalog['catalog_id'],objects=len(catalog['objects']),bytes=catalog['total_bytes'],plan_id=plan['plan_id'],
        catalog_manifest_id=None if pages is None else loads(pages.content)['manifest_id'],
        analytics_binding_id=None if binding is None else binding['binding_id'],analytics_rows=0 if binding is None else binding.get('census_rows',len(binding.get('selected_rows',[]))),
        analytics_snapshot_at=None if analytics_data is None else analytics_data['snapshot_at'],
        analytics_census_pages_complete=False if analytics_census is None else binding['census_pages_complete'],
        analytics_snapshot_claims_complete=False if analytics_snapshot is None else binding['snapshot_claims_complete'],
        shared_score_proof_id=None if score_proof is None else score_proof['proof_id'],
        shared_score_indexed_origins=0 if score_proof is None else score_proof['indexed_origins'],
        shared_score_retained_revisions=0 if score_proof is None else score_proof['retained_score_revisions'],
        shared_thermal_proof_id=None if thermal_proof is None else thermal_proof['proof_id'],
        shared_thermal_indexed_origins=0 if thermal_proof is None else thermal_proof['indexed_origins'],
        shared_thermal_retained_revisions=0 if thermal_proof is None else thermal_proof['retained_score_revisions'],
        shared_thermal_query_files=0 if thermal_proof is None else len(thermal_proof['external_query_files']),
        shared_weather_proof_id=None if weather_proof is None else weather_proof['proof_id'],
        shared_weather_registered_emissions=0 if weather_proof is None else weather_proof['registered_emissions'],
        shared_weather_recovery_receipts=0 if weather_proof is None else len(weather_proof['recovery_discovery_emission_ids']),
        shared_weather_retained_scores=0 if weather_proof is None else weather_proof['retained_score_revisions'],
        weather_observation_custody_id=None if observation_proof is None else observation_proof['custody_id'],
        weather_observation_files=0 if observation_proof is None else len(observation_proof['objects']),
        weather_observation_score_claims=0 if observation_proof is None else observation_proof['retained_score_revisions'],
        weather_observation_retained_nodes=0 if observation_plan is None else len(observation_plan['retained']),
        catalog_partitions=plan.get('catalog_partition_count'),source_input_pins=pins,
        collection_candidates=len(plan['collection_candidates']),execution_authorized=False,live_database_inventory_qualified=False,
        global_consumer_inventory_qualified=False,lifecycle_qualified=False,production_changed=False,automatic_actuation=False)
    report['audit_id']=identity(report)
    if output is not None:
        output.mkdir(mode=0o700)
        catalog_report=('CATALOG.json',catalog) if pages is None else ('CATALOG_REFERENCE.json',dict(
            schema='earthship-paged-catalog-reference/v1',directory=str(pages.directory),catalog_id=catalog['catalog_id'],
            manifest_id=loads(pages.content)['manifest_id'],manifest_bytes_sha256=sha256(pages.content).hexdigest()))
        artifacts=[catalog_report,('PLAN.json',plan)]
        for name,value in [('ANALYTICS_BINDING.json',binding),('SHARED_SCORE_ROOTS.json',score_proof),('SHARED_THERMAL_ROOTS.json',thermal_proof),
                ('SHARED_WEATHER_ROOTS.json',weather_proof),('WEATHER_OBSERVATION_CUSTODY.json',observation_proof),
                ('WEATHER_OBSERVATION_COMPOSITION.json',observation_composition),('WEATHER_OBSERVATION_PLAN.json',observation_plan)]:
            if value is not None:artifacts.append((name,value))
        for name,value in [*artifacts,('REPORT.json',report)]:
            guard();fd=os.open(output/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'wb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
    return report
