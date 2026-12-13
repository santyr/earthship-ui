"""Production orchestration of the existing native capture, fit and handoff APIs."""
import contextlib
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import time
from uuid import uuid4

from household_cycle_pressure import PublicationHeadroom
from household_native_daily import capture_windows, retained_parts,long_part_prefix
from zoneinfo import ZoneInfo
from thermal_model.runtime_bundle import _owned_bytes

RETRY_FILES=('activation-input.json','final-selection.json','final-config.json',
    'score-history-window.json','model-admission.json','score-dispatch.json')
RETRY_CONTROL_SOURCES=frozenset('openhab/scripts/'+name for name in
    ('household_native_training.py','household_native_daily.py','household_native_history.py'))


def read(path, maximum=131072):
    return json.loads(_owned_bytes(Path(path), maximum))


def save(path, value):
    """Atomic private checkpoint; never truncate a checkpoint on interruption."""
    path = Path(path)
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    temporary = path.with_name('.' + path.name + '-' + uuid4().hex)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def directory(path):
    from thermal_model.forcing_capture import _private_directory
    path = Path(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return _private_directory(path)


@contextlib.contextmanager
def daily_lock(path):
    """Create only this worker's private lock; retain its inode across runs."""
    from thermal_model.capture_guard import SharedScoreLock
    from thermal_model.forcing_capture import _private_directory
    path = Path(path)
    _private_directory(path.parent)
    try:
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        pass
    else:
        os.close(fd)
    with SharedScoreLock(path) as lock:
        yield lock


class RamGuard:
    def __init__(self, seconds=1800):
        self.pressure = PublicationHeadroom()
        self.deadline = time.monotonic() + seconds
        self.last = 0.
        self()

    def __call__(self):
        now = time.monotonic()
        if now >= self.deadline:
            raise TimeoutError('daily native refresh deadline exceeded')
        if now - self.last >= .25:
            self.pressure.check()
            self.last = now


def effective_selection():
    raw = subprocess.check_output(['systemctl', '--user', 'show',
        'thermal-provisional-forecast.service', '-p', 'ExecStart', '--value'], text=True, timeout=10)
    matches = re.findall(r'--stage ([^\s;]+) --deployment-sha256 ([0-9a-f]{64})(?=\s|;)', raw)
    if len(matches) != 1:
        raise ValueError('one effective native deployment selection required')
    stage, pin = matches[0]
    return dict(stage=stage, deployment_sha256=pin)


def build_deployment_candidate(*, originals, runtime, previous, created_at, guard):
    """Keep verified model identity when only its deployment changes."""
    from native_thermal_artifact import build_native_candidate, _references
    guard()
    same_model = (previous['runtime'] == runtime and
                  previous['originals'] == _references(originals))
    model_time = datetime.fromisoformat(previous['created_at']) if same_model else created_at
    candidate = build_native_candidate(originals=originals, runtime=runtime,
        created_at=model_time, guard=guard)
    if same_model and candidate != previous:
        raise ValueError('previous model differs from rederived original evidence')
    return candidate


def retained_model_admission(candidate, *, selections, guard):
    """Reuse the earliest externally pinned admission of this exact model."""
    from household_cycle_deploy import verify_stage
    from household_dispatch_validation import MAX_HISTORICAL_SCORE_SELECTIONS
    from native_model_serving_receipt import load_serving_selection, read_serving_model
    # Admission may compare the installed stage as well as its full dispatch.
    if not isinstance(selections,(list,tuple)) or not 1<=len(selections)<=MAX_HISTORICAL_SCORE_SELECTIONS+1:
        raise ValueError('bounded retained admission selections required')
    best=None;seen=set()
    for reference in selections:
        guard();stage=Path(reference['stage']);pin=reference['deployment_sha256']
        if str(stage) in seen:raise ValueError('unique retained admission stages required')
        seen.add(str(stage));record=verify_stage(stage,expected_deployment_sha256=pin)
        if record.get('artifact_sha256')!=candidate['artifact_sha256']:continue
        if record.get('runtime_sha256')!=candidate['runtime_sha256']:
            raise ValueError('retained admission runtime differs')
        now=datetime.now(timezone.utc)
        selection=load_serving_selection(stage,expected_deployment_sha256=pin,assessed_at=now,guard=guard)
        model=read_serving_model(selection,assessed_at=now,guard=guard)
        if model.candidate!=candidate:raise ValueError('retained admission candidate differs')
        receipt=json.loads(model._encoded)['receipt'];owned=json.loads(selection._encoded)
        key=(datetime.fromisoformat(receipt['verified_at']),str(stage))
        if best is None or key<best[0]:best=(key,model,owned,receipt)
    if best is None:return None
    _,model,owned,receipt=best
    model.verify_bindings(assessed_at=datetime.now(timezone.utc),guard=guard);guard()
    return dict(candidate_path=owned['candidate_path'],receipt_path=owned['receipt']['path'],
        receipt_sha256=owned['receipt']['sha256'],verified_at=receipt['verified_at'],
        source_stage=owned['stage'],source_deployment_sha256=owned['deployment_sha256'])


def selected_family_interpreter(selection,*,guard):
    from household_native_family import selected_interpreter
    return selected_interpreter(Path(selection['stage']),deployment_sha256=selection['deployment_sha256'],guard=guard)


def prepare_successor_family(stage,libraries,output,*,previous,deployment_sha256,guard,previous_observation_schedule=None):
    """Preserve verified operational choices when packaging a newly fitted stage."""
    from household_native_family import prepare,selected_shared_state_store,selected_common_capture
    interpreter=selected_family_interpreter(previous,guard=guard)
    shared_store=selected_shared_state_store(Path(previous['stage']),deployment_sha256=previous['deployment_sha256'],guard=guard)
    capture=selected_common_capture(Path(previous['stage']),deployment_sha256=previous['deployment_sha256'],guard=guard)
    result=prepare(stage,libraries,output,guard=guard,deployment_sha256=deployment_sha256,
        interpreter=interpreter,shared_state_store=shared_store,common_capture=capture)
    if previous_observation_schedule is not None:
        from household_native_observation_training import prepare_successor
        reference=prepare_successor(previous_observation_schedule,output,previous=previous,
            selection=dict(stage=str(stage),deployment_sha256=deployment_sha256),guard=guard)
        result=dict(result,observation_schedule=reference)
    return result


def retained_retry_revision(repo,record,original_revision,*,guard):
    """Permit only a proven controller repair around the unchanged fitted code."""
    import io,tarfile
    import household_cycle_deploy as deploy
    guard()
    if (not isinstance(original_revision,str) or re.fullmatch('[0-9a-f]{40}',original_revision) is None or
        record['code_revision']!=original_revision):
        raise ValueError('retained activation original source revision changed')
    commit=deploy._git(repo,'rev-parse','HEAD').decode().strip()
    if deploy._git(repo,'status','--porcelain').strip():raise ValueError('clean retained retry source required')
    if commit!=original_revision:
        try:deploy._git(repo,'merge-base','--is-ancestor',original_revision,commit)
        except subprocess.CalledProcessError:raise ValueError('retained source must precede repaired source') from None
        changed=deploy._git(repo,'diff','--name-only','-z',original_revision,commit,'--').decode().split('\0')
        if any(name and name not in RETRY_CONTROL_SOURCES and
            re.fullmatch(r'openhab/scripts/test_[^/]+\.py',name) is None for name in changed):
            raise ValueError('retained activation source revision changed outside retry controller')
    # Bind the original stage's complete manifest to its actual original Git
    # object as well as to the unchanged current non-controller bytes.
    manifest=record['source_manifest']
    archived=deploy._git(repo,'archive','--format=tar',original_revision,'--',*manifest)
    if len(archived)>32*1024*1024:raise ValueError('bounded retained source archive required')
    found={}
    with tarfile.open(fileobj=io.BytesIO(archived),mode='r:') as archive:
        for member in archive:
            if member.isdir():continue
            guard()
            if member.name not in manifest or member.name in found or not member.isfile() or member.size>deploy.MAX_BYTES:
                raise ValueError('original retained source archive differs')
            found[member.name]=sha256(archive.extractfile(member).read(deploy.MAX_BYTES+1)).hexdigest()
    if found!=manifest:raise ValueError('retained stage differs from original Git source')
    for name,pin in manifest.items():
        guard()
        if (commit==original_revision or name not in RETRY_CONTROL_SOURCES) and sha256(deploy._bytes(repo/name)).hexdigest()!=pin:
            raise ValueError('retained fitted or policy source changed')
    guard();return commit


class NativeTraining:
    def __init__(self, config):
        if config.get('training_cadence','daily') not in ('daily','six_hourly'):raise ValueError('supported native training cadence required')
        self.config = config
        self.repo = Path(__file__).resolve().parents[2]
        self.state = directory(config['state_directory'])
        self.guard = RamGuard()
        self.capture_config = read(config['capture_config'], 8192)
        self.inputs = read(config['staging_inputs'])

    def prepare_ac_load(self, cutoff):
        """Independent read-only AC-output model in the existing morning job."""
        from household_ac_load_store import refresh_profile, AC_LOAD_ROOT, ENERGY_READER_CONFIG
        from household_capture import _connection
        deadline = time.monotonic() + 120.
        def remaining():
            self.guard()
            value = deadline - time.monotonic()
            if value < 1: raise TimeoutError('daily load profile deadline elapsed')
            return min(15., value)
        result = dict(status='deferred', reason='load_profile_refresh_failed', automatic_actuation=False)
        try:
            connect = _connection(str(ENERGY_READER_CONFIG), 'energy_power_reader')
            result = refresh_profile(root=AC_LOAD_ROOT, connect=connect, cutoff=cutoff,
                clock=lambda: datetime.now(timezone.utc), remaining=remaining, guard=remaining)
            return result
        finally:
            save(self.state / 'last-ac-load-result.json', result)

    def current(self):
        from native_model_serving_receipt import load_serving_selection, read_serving_model
        selected = effective_selection()
        now = datetime.now(timezone.utc)
        selection = load_serving_selection(Path(selected['stage']),
            expected_deployment_sha256=selected['deployment_sha256'], assessed_at=now, guard=self.guard)
        model = read_serving_model(selection, assessed_at=datetime.now(timezone.utc), guard=self.guard)
        self.selected_profile = ('observed-hallway-v1' if model.candidate['fit'].get('model_rule') ==
                                 'observed-hallway-hourly-response/v1' else 'irradiance-v4')
        return dict(selected, trained_through=model.candidate['fit']['training_end'])

    def worker(self, command, seconds=90):
        from thermal_model.training_pressure_guard import run_training_worker
        env = dict(os.environ, EARTHSHIP_THERMAL_INPUT_CAPTURE='1',
            EARTHSHIP_GUARDED_CAPTURE_WORKER='1', EARTHSHIP_QUALIFICATION_FIT='0',
            EARTHSHIP_REMOTE_QUALIFICATION_FIT='0')
        scoped=['/usr/bin/python3',str(Path(__file__).with_name('household_job_run.py')),
            '--production','--collection','--minimum-mib','256','--preferred-mib','256',
            '--tasks','24','--seconds',str(seconds),'--',*command]
        status, output = run_training_worker(scoped, check=self.guard, seconds=seconds, env=env)
        if status:
            if status==75:
                from household_job_budget import AdmissionDeferred
                raise AdmissionDeferred('measurement worker resource admission deferred')
            # The public CLI intentionally omits credential values from errors.
            raise RuntimeError('daily measurement worker failed: ' + output.decode(errors='replace')[-800:])

    def capture_index(self,cutoff):
        if getattr(self,'config',{}).get('training_cadence','daily')=='daily':return self.state/'raw-parts.json',None
        day=cutoff.astimezone(ZoneInfo(self.config['timezone'])).date()
        root=directory(self.state/'capture-days'/day.isoformat());index=root/'raw-parts.json'
        if index.exists():return index,None
        previous=self.state/'capture-days'/(day-timedelta(days=1)).isoformat()/'raw-parts.json'
        anchor=previous if previous.exists() else self.state/'raw-parts.json'
        return index,anchor if anchor.exists() else None

    def raw_parts(self, cutoff):
        from thermal_model.training_inputs import read_training_inputs_v2
        index,anchor=self.capture_index(cutoff)
        existing=index.exists()
        rows=read(index) if existing else read(anchor) if anchor is not None else []
        if not rows:
            for path in self.config['seed_parts']:
                record = read_training_inputs_v2(Path(path))
                rows.append(dict(path=path, start=record['start'], end=record['end'],
                                 sha256=sha256(Path(path).read_bytes()).hexdigest()))
        rows = retained_parts(rows, cutoff)
        if not existing and getattr(self,'config',{}).get('training_cadence','daily')=='six_hourly':rows=long_part_prefix(rows)
        for row in rows:
            if sha256(_owned_bytes(Path(row['path']),32000000)).hexdigest()!=row['sha256']:raise ValueError('retained raw measurement bytes changed')
        start = datetime.fromisoformat(rows[-1]['end']) if rows else max(
            cutoff - timedelta(days=7), datetime.fromisoformat(self.capture_config['native_cutover']))
        for left, right in capture_windows(start, cutoff):
            self.guard()
            attempt = directory(self.state / ('capture-' + uuid4().hex))
            config_path = attempt / 'config.json'
            save(config_path, dict(self.capture_config, start=left.isoformat(), end=right.isoformat()))
            output = directory(attempt / 'output')
            self.worker(['/usr/bin/python3', str(self.repo / 'scripts/capture-thermal-inputs.py'),
                '--config', str(config_path), '--destination', str(output), '--receipt-version', '2',
                '--worker', '--expected-config-digest', sha256(config_path.read_bytes()).hexdigest()])
            receipt = read(output / 'capture-receipt.json')
            path = output / (receipt['snapshot_sha256'] + '.training-inputs-v2.json')
            record = read_training_inputs_v2(path)
            if (datetime.fromisoformat(record['start']), datetime.fromisoformat(record['end'])) != (left, right):
                raise ValueError('captured history differs from requested interval')
            rows.append(dict(path=str(path), start=record['start'], end=record['end'],
                             sha256=sha256(path.read_bytes()).hexdigest()))
            rows = retained_parts(rows, cutoff)
            save(index, rows)
        for row in rows:
            if sha256(_owned_bytes(Path(row['path']), 32000000)).hexdigest() != row['sha256']:
                raise ValueError('retained raw measurement bytes changed')
        save(index, rows)
        return [Path(row['path']) for row in rows]

    def snapshot(self, run, cutoff):
        paths = self.raw_parts(cutoff)
        if len(paths) < 2:
            raise ValueError('at least two raw measurement intervals required')
        script = self.repo / 'scripts/assemble-thermal-inputs.py'
        spec = importlib.util.spec_from_file_location('native_daily_assembly', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        destination = directory(run / 'assembly')
        dsn = Path(self.capture_config['journal_dsn_file'])
        _, _, digest = module._context(paths, dsn, destination)
        command = ['/usr/bin/python3', str(script), '--journal-dsn-file', str(dsn),
            '--destination', str(destination), '--receipt-version', '2', '--worker',
            '--expected-context-digest', digest]
        for path in paths:
            command.extend(['--part', str(path)])
        self.worker(command)
        receipt = read(destination / 'assembly-receipt.json')
        return destination / (receipt['snapshot_sha256'] + '.training-inputs-v2.json')

    def geometry(self, run, record, previous):
        from astro_geometry_series import build_series_request, split_series_request, build_series
        from astro_geometry import build_source
        from astro_geometry_worker import capture_batch, runtime_identity
        import openhab_sanity_check as oh
        settings = read(Path(previous['stage']).parent / 'geometry-libraries.json', 8192)
        libraries = {k: Path(v) for k, v in settings['library_paths'].items()}
        def metadata():
            thing = oh.get('/things/astro:sun:local', timeout=3)
            addon = oh.get('/addons/binding-astro', timeout=3)
            context = json.loads(oh.get('/items/Astro_Forecast_Context_JSON', timeout=3)['state'])
            return dict(binding_version=addon['version'], installed=addon['installed'],
                status=thing['statusInfo']['status'], geolocation=thing['configuration']['geolocation'],
                timezone=context['timezone'])
        source = metadata()
        if not (source['installed'] and source['status'] == 'ONLINE' and source['timezone'] == self.config['timezone']):
            raise ValueError('native Astro source unavailable or timezone differs')
        latitude, longitude = map(float, source['geolocation'].split(','))
        runtime = runtime_identity(libraries, binding_version=source['binding_version'], guard=self.guard)
        points = []
        at, end = datetime.fromisoformat(record['start']), datetime.fromisoformat(record['end'])
        while at < end:
            points.append(at)
            at += timedelta(minutes=5)
        request = build_series_request(points, requested_at=datetime.now(timezone.utc),
            latitude=latitude, longitude=longitude, timezone_name=source['timezone'])
        scratch = directory(run / 'geometry')
        caches = []
        chunks = split_series_request(request)
        for index, chunk in enumerate(chunks):
            self.guard()
            origin = build_source(chunk, observed_at=datetime.now(timezone.utc), native_runtime=runtime,
                source_status=source['status'], latitude=latitude, longitude=longitude,
                timezone_name=source['timezone'], altitude_m=None)
            from household_cycle_resources import publication_geometry_policy
            with publication_geometry_policy():
                cache = capture_batch(chunk, origin, library_paths=libraries, scratch=scratch, guard=self.guard)
            caches.append(cache)
            print(json.dumps(dict(status='training_geometry', completed=index + 1, total=len(chunks))), flush=True)
        if metadata() != source:
            raise ValueError('native Astro metadata changed during training acquisition')
        geometry = build_series(request, caches, expected_native_runtime=runtime)
        path = scratch / (geometry.sha256 + '.native-geometry-series-v1.json')
        save(path, geometry.to_dict())
        return geometry, path, settings

    def prepare(self, cutoff, previous):
        from thermal_model.training_inputs import read_training_inputs_v2
        from native_thermal_inputs import build_native_development
        from native_thermal_fit import fit_native_development
        from native_thermal_artifact import current_native_runtime
        run = directory(self.state / (cutoff.strftime('%Y%m%d') + '-' + uuid4().hex))
        save(self.state / 'current-run.json', dict(run=str(run), cutoff=cutoff.isoformat(), previous=previous))
        snapshot = self.snapshot(run, cutoff)
        record = read_training_inputs_v2(snapshot)
        if datetime.fromisoformat(record['end']) != cutoff:
            raise ValueError('assembled training history does not reach daily cutoff')
        geometry, geometry_path, libraries = self.geometry(run, record, previous)
        runtime = current_native_runtime(guard=self.guard)
        os.environ['EARTHSHIP_QUALIFICATION_FIT'] = '1'
        os.environ['EARTHSHIP_REMOTE_QUALIFICATION_FIT'] = '0'
        profile = os.environ.get('EARTHSHIP_NATIVE_THERMAL_PROFILE', getattr(self, 'selected_profile', 'irradiance-v4'))
        if profile == 'observed-hallway-v1':
            from native_hallway_training import preceding_windows, train
            history = preceding_windows(self.state, snapshot, geometry_path, record, guard=self.guard)
            manifest, fit = train(history, assessed_at=datetime.now(timezone.utc),
                                  guard=self.guard, deadline=time.monotonic()+85)
            dataset = run / (fit['dataset_sha256'] + '.hallway-history-v1.json')
            save(dataset, manifest)
        elif profile == 'irradiance-v4':
            phases = {role: info['sensor_epoch'] for role, info in record['temperature_evidence']['roles'].items()}
            data = build_native_development(record, expected_snapshot_sha256=record['snapshot_sha256'],
                sensor_epochs=phases, geometry=geometry, expected_series_sha256=geometry.sha256,
                assessed_at=datetime.now(timezone.utc))
            dataset = run / (data.sha256 + '.native-development-data-v1.json')
            save(dataset, data.to_dict())
            fit = fit_native_development(data, expected_dataset_sha256=data.sha256,
                training_start=data.development.start, training_end=data.development.end,
                guard=self.guard, timeout_seconds=85, joint=True, irradiance=True)
        else:
            raise ValueError('unsupported thermal training profile')
        if current_native_runtime(guard=self.guard) != runtime:
            raise ValueError('native fitted runtime changed during training')
        commit = subprocess.check_output(['git', '-C', str(self.repo), 'rev-parse', 'HEAD'], text=True).strip()
        from native_thermal_artifact import fit_profile, evidence_schema
        evidence = dict(schema=evidence_schema(fit_profile(fit)),
            created_at=datetime.now(timezone.utc).isoformat(), code_revision=commit, fit_runtime=runtime,
            fit=fit, release_authorized=False, production_model_changed=False)
        evidence_path = run / 'fit-evidence.json'
        save(evidence_path, evidence)
        originals = dict(snapshot=snapshot, dataset=dataset, geometry=geometry_path, fit_evidence=evidence_path)
        return self.package(run, originals, runtime, previous, libraries, commit)

    def active_score_history(self,references,*,now):
        from household_native_history import assess
        return tuple(assess(references,now=now,guard=self.guard)['retained'])

    def close_reservation(self):
        reservation=getattr(self,'reservation',None)
        if reservation is not None:
            self.reservation=None
            reservation.close()

    def retry_selection(self,cutoff,previous,*,requested_run=None):
        """At most one retry before the next cutoff; never refit on a miss."""
        path=self.state/'activation-retry.json'
        if not path.exists():return None
        retry=read(path)
        if (not isinstance(retry,dict) or set(retry)!={'selection','previous','cutoff','code_revision','attempts','files'} or
            type(retry['attempts']) is not int or retry['attempts']<1 or
            not isinstance(retry['files'],dict) or set(retry['files']) not in (set(RETRY_FILES),set(RETRY_FILES)|{'observation-transition.json'}) or
            any(not isinstance(pin,str) or re.fullmatch('[0-9a-f]{64}',pin) is None for pin in retry['files'].values())):
            raise ValueError('complete original retained retry checkpoint required')
        if retry['cutoff']!=cutoff.isoformat():return None
        if retry['attempts']>=2:raise ValueError('retained activation retry exhausted')
        if retry['previous']!=previous:raise ValueError('retained activation previous selection changed')
        if retry['selection']['trained_through']!=retry['cutoff']:raise ValueError('retained activation cutoff differs')
        run=Path(retry['selection']['stage']).parent
        if run.parent!=self.state or run.resolve()!=run:raise ValueError('retained activation outside original state')
        if requested_run is not None and Path(requested_run)!=run:raise ValueError('exact original retained activation run required')
        if (run/'handoff').exists() or (run/'handoff').is_symlink():raise ValueError('begun handoff requires explicit reconciliation')
        from household_cycle_deploy import verify_stage
        from household_native_family import verify
        record=verify_stage(Path(retry['selection']['stage']),expected_deployment_sha256=retry['selection']['deployment_sha256'])
        commit=retained_retry_revision(self.repo,record,retry['code_revision'],guard=self.guard)
        if verify(run/'family',guard=self.guard)['deployment_sha256']!=retry['selection']['deployment_sha256']:
            raise ValueError('retained package family or source changed')
        for name,pin in retry['files'].items():
            if sha256(_owned_bytes(run/name,32000000)).hexdigest()!=pin:raise ValueError('retained package original changed')
        from household_native_observation_training import read_transition
        observation_transition=read_transition(run,previous=previous,selection=retry['selection'],guard=self.guard)
        if (observation_transition is not None)!=('observation-transition.json' in retry['files']):
            raise ValueError('retained observation transition scope differs')
        if (read(run/'activation-input.json')!=dict(selection=retry['selection'],previous=previous) or
            read(run/'final-selection.json')!=retry['selection']):raise ValueError('retained package selection differs')
        from household_native_history import validate_partition
        from household_forecast_score import read_score_dispatch
        proof=read(run/'score-history-window.json',32000000);validate_partition(proof)
        old=read_score_dispatch(Path(previous['stage']),deployment_sha256=previous['deployment_sha256'],guard=self.guard)
        incumbent={key:previous[key] for key in ('stage','deployment_sha256')}
        original_dispatch=read_score_dispatch(Path(retry['selection']['stage']),deployment_sha256=retry['selection']['deployment_sha256'],guard=self.guard)
        if (proof['references']!=[*old['historical'],incumbent] or
            original_dispatch['historical']!=[row for row in old['historical'] if row in proof['retained']]+[incumbent]):
            raise ValueError('retained history must bind original dispatch and partition')
        from native_model_serving_receipt import load_serving_selection,read_serving_model
        from native_thermal_artifact import current_native_runtime
        model=read_serving_model(load_serving_selection(Path(retry['selection']['stage']),
            expected_deployment_sha256=retry['selection']['deployment_sha256'],assessed_at=datetime.now(timezone.utc),guard=self.guard),
            assessed_at=datetime.now(timezone.utc),guard=self.guard)
        candidate=model.candidate
        if (candidate['artifact_sha256']!=retry['selection']['artifact_sha256'] or candidate['fit']['training_end']!=retry['cutoff'] or
            candidate['runtime']!=current_native_runtime(guard=self.guard)):
            raise ValueError('retained fit or current numerical runtime differs')
        originals={key:Path(ref['path']) for key,ref in candidate['originals'].items()}
        if read(originals['fit_evidence'])['code_revision']!=retry['code_revision']:
            raise ValueError('retained fit original source revision differs')
        retained=dict(selection=retry['selection'],candidate=candidate,proof=proof,observation_transition=observation_transition)
        # Keep the attempt available until admission can actually start an
        # activation owner. Ambiguous starts still spend the sole retry.
        attempted=dict(retry,attempts=retry['attempts']+1)
        def spend_attempt():
            if read(path)!=retry:raise ValueError('retained activation checkpoint changed')
            save(path,attempted)
        output=self.state/(run.name+'-retry-'+uuid4().hex);output.mkdir(mode=0o700)
        selection=self.package(output,originals,candidate['runtime'],previous,read(run/'geometry-libraries.json',8192),
                               commit,retained=retained,before_reservation_launch=spend_attempt)
        self.reservation.check()
        if read(path)!=attempted or (run/'handoff').exists() or (run/'handoff').is_symlink():
            raise ValueError('retained activation ownership changed during assembly')
        for name,pin in retry['files'].items():
            if sha256(_owned_bytes(run/name,32000000)).hexdigest()!=pin:raise ValueError('retained package original changed')
        if read_transition(run,previous=previous,selection=retry['selection'],guard=self.guard)!=observation_transition:
            raise ValueError('retained observation originals changed during assembly')
        save(output/'retained-fit.json',dict(schema='earthship-native-retained-fit-activation/v1',
            original_retry=retry,activation_code_revision=commit,selection=selection,fit_executed=False,automatic_actuation=False))
        return selection

    def package(self, run, originals, runtime, previous, libraries, commit,*,retained=None,
                before_reservation_launch=lambda:None):
        from native_thermal_artifact import write_native_candidate
        from native_model_serving_receipt import admit_model
        import household_cycle_deploy as deploy
        from household_native_family import prepare_score_dispatch
        from household_forecast_score import read_score_dispatch
        from household_native_lifecycle import Reservation
        from household_native_observation_training import capture_installed_schedule
        observation=capture_installed_schedule(previous,run/'previous-observation-schedule',guard=self.guard)
        if retained is not None:
            from household_native_lifecycle import _observation_reference
            expected=retained.get('observation_transition')
            if ((observation is None)!=(expected is None) or observation is not None and
                    _observation_reference(observation)['sha256']!=expected['previous']['sha256']):
                raise ValueError('retained original observation selection changed')
        lifecycle={} if observation is None else dict(manage_observations=True,previous_observation_schedule=observation)
        self.reservation=Reservation(self.state,run,previous,guard=self.guard,before_launch=before_reservation_launch,**lifecycle)
        checked=self.reservation.check
        cycle = read(Path(previous['stage']) / 'cycle.json')
        settings = read(cycle['forecast_config'], 8192)
        previous_candidate = read(settings['candidate_path'])
        if previous_candidate['artifact_sha256'] != settings['artifact_sha256']:
            raise ValueError('previous model selection differs')
        if retained is not None:previous_candidate=retained['candidate']
        candidate = build_deployment_candidate(originals=originals, runtime=runtime,
            previous=previous_candidate, created_at=datetime.now(timezone.utc), guard=checked)
        old = read_score_dispatch(Path(previous['stage']),
            deployment_sha256=previous['deployment_sha256'], guard=checked)
        selections=[{k:previous[k] for k in ('stage','deployment_sha256')},*old['historical']] if retained is None else [
            {k:retained['selection'][k] for k in ('stage','deployment_sha256')}]
        admission = retained_model_admission(candidate,selections=selections,guard=checked)
        if retained is not None and (candidate!=retained['candidate'] or admission is None):
            raise ValueError('exact original retained model admission required')
        if admission is None:
            path = write_native_candidate(directory(run / 'candidate'), candidate,
                assessed_at=datetime.now(timezone.utc), runtime=runtime,
                expected_artifact_sha256=candidate['artifact_sha256'], guard=checked)
            receipt = admit_model(path, runtime=runtime, expected_artifact_sha256=candidate['artifact_sha256'],
                directory=directory(run / 'receipts'), clock=lambda: datetime.now(timezone.utc), guard=checked)
            receipt_pin = sha256(receipt.read_bytes()).hexdigest()
        else:
            path=Path(admission['candidate_path']);receipt=Path(admission['receipt_path'])
            receipt_pin=admission['receipt_sha256']
        save(run / 'model-admission.json',dict(reused=admission is not None,original=admission))
        settings.update(candidate_path=str(path), artifact_sha256=candidate['artifact_sha256'],
            runtime_sha256=candidate['runtime_sha256'], model_receipt_path=str(receipt),
            model_receipt_sha256=receipt_pin, geometry_directory=str(directory(run / 'geometry-live')))
        config = run / 'final-config.json'
        save(config, settings)
        save(run / 'geometry-libraries.json', libraries)
        from household_native_history import assess,refresh
        references=[*old['historical'],{k:previous[k] for k in ('stage','deployment_sha256')}]
        if retained is not None and retained['proof']['references']!=references:
            raise ValueError('retained activation current dispatch changed')
        proof=(assess(references,now=datetime.now(timezone.utc),guard=checked) if retained is None else
            refresh(retained['proof'],now=datetime.now(timezone.utc),guard=checked))
        active=[row for row in old['historical'] if row in proof['retained']]
        save(run/'score-history-window.json',proof)
        historical = tuple([*active, {k: previous[k] for k in ('stage', 'deployment_sha256')}])
        dispatch = prepare_score_dispatch(historical_selections=historical,
            output=run / 'score-dispatch.json', guard=checked)
        stage = run / 'final'
        source_options={} if 'source_handoff_store' not in cycle else dict(source_handoff_store=Path(cycle['source_handoff_store']))
        if 'source_handoff_storage' in cycle:source_options['source_handoff_storage']=cycle['source_handoff_storage']
        deploy.stage_deployment(repo_root=self.repo, stage=stage, forecast_config=config,
            parameters=Path(self.inputs['parameters']), parameters_sha256=self.inputs['parameters_sha256'],
            observation_cache=Path(self.inputs['observation_cache']), service_file=Path(self.inputs['service_file']),
            code_revision=commit, service_forecast_config=Path(self.inputs['service_base_config']),
            model_receipt_path=receipt, model_receipt_sha256=receipt_pin,
            score_dispatch_path=Path(dispatch['path']), score_dispatch_sha256=dispatch['sha256'],**source_options)
        pin = sha256((stage / 'deployment.json').read_bytes()).hexdigest()
        prepare_successor_family(stage, run / 'geometry-libraries.json', run / 'family',
            previous=previous,guard=checked,deployment_sha256=pin,
            **({} if observation is None else dict(previous_observation_schedule=observation)))
        selection = dict(stage=str(stage), deployment_sha256=pin, artifact_sha256=candidate['artifact_sha256'],
                         trained_through=candidate['fit']['training_end'])
        save(run / 'final-selection.json', selection)
        save(run / 'activation-input.json', dict(selection=selection, previous=previous))
        if retained is None:
            save(self.state/'activation-retry.json',dict(selection=selection,previous=previous,cutoff=selection['trained_through'],code_revision=commit,attempts=1,
                files={name:sha256(_owned_bytes(run/name,32000000)).hexdigest() for name in
                    (*RETRY_FILES,*(() if observation is None else ('observation-transition.json',)))}))
        return selection

    def activate(self, selection, previous):
        # The transaction executes from the exact newly packaged source closure.
        run = Path(selection['stage']).parent
        environment = dict(os.environ, PYTHONPATH=str(Path(selection['stage']) / 'sources/openhab/scripts')
                           + ':/home/sat/Solar_PV/analytics/src')
        interpreter=selected_family_interpreter(selection,guard=self.guard)
        if interpreter is None:raise ValueError('retained verified family interpreter required')
        lock=self.learner_lock;lock.verify()
        environment.update(EARTHSHIP_NATIVE_DAILY_LOCK_FD=str(lock.fd),
            EARTHSHIP_NATIVE_RESERVATION=str(self.reservation.directory))
        from household_native_lifecycle import run_activation_child
        from household_native_daily import activation_failure_path,FAILURE_TYPES,FAILURE_REASONS
        failure_path=activation_failure_path(run,self.reservation.directory)
        if failure_path.exists() or failure_path.is_symlink():raise ValueError('activation attempt failure evidence already exists')
        try:
            run_activation_child([interpreter['path'],'-B','-m','household_native_daily','--activate',str(run)],
                environment=environment,lock=lock,guard=self.reservation.check)
        except subprocess.CalledProcessError as error:
            # Preserve the child's fixed primary cause without scraping journal
            # text or publishing private command/stdout contents.
            if failure_path.exists():
                try:
                    value=read(failure_path,8192);failure=value['failure']
                    if (set(value)=={'schema','run','nonce','failure'} and
                        value['schema']=='earthship-native-activation-failure/v1' and value['run']==str(run) and
                        value['nonce']==self.reservation.directory.name and isinstance(failure,dict) and
                        set(failure)=={'error','reason'} and failure['error'] in FAILURE_TYPES and failure['reason'] in FAILURE_REASONS):
                        error.native_primary_failure=failure
                except (OSError,ValueError,KeyError,TypeError):pass
            raise
        return read(run / 'activation-result.json')


def wait_for_handoff_window(*,guard,read_pids,clock=lambda:datetime.now(timezone.utc),
                            monotonic=time.monotonic,sleep=time.sleep,seconds=240,minimum_lead=150,qualify=None,
                            protected_issue=None):
    """Wait before private preparation; never retry a begun handoff.

    The preparer reserves the last120s before the next original issue. Allow
    150s for its75s budget, the protected35s boundary and transaction overhead.
    Keep checking worker idleness and resource pressure through the wait.
    A deferred read-only qualifier may try again within the same wait budget.
    A managed handoff that has paused triggers must keep its admitted issue.
    """
    from household_job_budget import AdmissionDeferred
    from thermal_model.native_operational_io import _next_issue
    if type(seconds) not in (int,float) or not 0<seconds<=240:
        raise ValueError('bounded native handoff wait required')
    if minimum_lead not in (150,195):raise ValueError('original or qualification handoff lead required')
    deadline=monotonic()+seconds
    deferred=None
    while True:
        guard()
        if monotonic()>=deadline:
            if deferred is not None:raise deferred
            raise TimeoutError('owned serving preparation window did not become idle')
        pids=read_pids();now=clock();issue=_next_issue(now)
        if not isinstance(pids,list) or len(pids)!=3 or any(not isinstance(p,str) or not p.isdecimal() for p in pids):
            raise ValueError('three original serving worker identities required')
        if protected_issue is not None and (issue != protected_issue or
                issue - now < timedelta(seconds=minimum_lead)):
            if deferred is not None:raise deferred
            raise TimeoutError('protected serving window elapsed')
        if pids==['0','0','0'] and issue-now>=timedelta(seconds=minimum_lead):
            if qualify is None:return issue
            try:
                qualify()
            except AdmissionDeferred as error:
                deferred=error
            else:
                return issue
        sleep(1)


def activate(run):
    """Use the existing five-file handoff, restoring the owned timer states."""
    import household_native_handoff as handoff
    import household_native_install as install
    from thermal_model.capture_guard import SharedScoreLock
    run = Path(run)
    context = read(run / 'activation-input.json')
    selection, previous = context['selection'], context['previous']
    stage = Path(selection['stage'])
    if Path(handoff.__file__).resolve() != stage / 'sources/openhab/scripts/household_native_handoff.py':
        raise ValueError('exact selected transaction source required')
    resource_guard = RamGuard(seconds=540)
    from household_native_lifecycle import attach
    reservation=attach(Path(os.environ['EARTHSHIP_NATIVE_RESERVATION']),guard=resource_guard)
    if reservation.data['run']!=str(run) or reservation.data['previous']!=previous:
        raise ValueError('activation reservation belongs to another package or selection')
    guard=reservation.check
    units = ('thermal-provisional-forecast.service', 'thermal-provisional-score.service',
             'thermal-native-geometry-prepare.service')
    opportunity_deadline=time.monotonic()+240
    expected = {k: previous[k] for k in ('stage', 'deployment_sha256')}
    settings = read(run / 'final-config.json', 8192)
    from household_cycle_deploy import _qualify,verify_stage
    record = verify_stage(stage, expected_deployment_sha256=selection['deployment_sha256'])
    unit_root = Path(record['service_file']).parent
    def qualify():
        _qualify(stage,deployment_sha256=selection['deployment_sha256'],
                 interpreter=selected_family_interpreter(selection,guard=guard))
    remaining=opportunity_deadline-time.monotonic()
    if remaining<=0:raise TimeoutError('qualified handoff opportunity elapsed')
    opportunity=wait_for_handoff_window(guard=guard,minimum_lead=195,seconds=remaining,qualify=qualify,read_pids=lambda:[
        subprocess.check_output(['systemctl','--user','show',u,'-p','MainPID','--value'],
                                text=True,timeout=10).strip() for u in units])
    if time.monotonic()>=opportunity_deadline or opportunity-datetime.now(timezone.utc)<timedelta(seconds=150):
        raise TimeoutError('qualified handoff opportunity elapsed')
    guard()
    # The old preparer's last packet belongs to the old artifact. Warm this
    # exact staged model before replacing its source or pausing serving timers.
    from household_native_geometry_prepare import run as prepare_geometry
    from native_thermal_live import geometry_path, read_geometry, GEOMETRY_MAX
    from thermal_model.native_operational_io import _next_issue
    prepared = prepare_geometry(run / 'final-config.json', run / 'geometry-libraries.json',
        stage=stage, deployment_sha256=selection['deployment_sha256'], previous=expected)
    issue = _next_issue(datetime.now(timezone.utc))
    geometry = geometry_path(settings, issue)
    if prepared.get('status') != 'prepared' or prepared.get('path') != str(geometry):
        raise ValueError('next-issue model-bound geometry required before handoff')
    geometry_original = _owned_bytes(geometry, GEOMETRY_MAX)
    with SharedScoreLock(settings['shared_lock']) as lock:
        def check():
            lock.verify()
            guard()
            # Preserve the preparer's existing 35-second boundary, before the
            # forecast warm slot. A late transaction must restore the old files.
            if datetime.now(timezone.utc) >= issue - timedelta(seconds=35):
                raise ValueError('prepared geometry handoff window elapsed')
            if _owned_bytes(geometry, GEOMETRY_MAX) != geometry_original:
                raise ValueError('prepared handoff geometry changed')
        read_geometry(settings, issue=issue, guard=check)
        from household_native_observation_training import activation_options
        observation_quiesce,observation_handoff=activation_options(run,reservation,previous=previous,selection=selection,guard=check)
        reservation.quiesce(run/'family',**observation_quiesce)
        install._services_inactive(unit_root)
        from household_cycle_deploy import _inactive_capped,_service_state
        _inactive_capped(_service_state(unit_root/'thermal-native-geometry-prepare.service'))
        with contextlib.nullcontext({'safe':True}) as restoration:
            try:
                if effective_selection() != expected:
                    raise ValueError('active model changed while daily training was running')
                from native_model_serving_receipt import load_serving_selection, read_serving_model
                model = read_serving_model(load_serving_selection(stage,
                    expected_deployment_sha256=selection['deployment_sha256'],
                    assessed_at=datetime.now(timezone.utc), guard=check),
                    assessed_at=datetime.now(timezone.utc), guard=check)
                if datetime.fromisoformat(model.candidate['fit']['training_end']) <= datetime.fromisoformat(previous['trained_through']):
                    raise ValueError('daily training coverage must advance')
                handoff.prepare(run / 'family', previous_forecast_stage=Path(previous['stage']),
                    previous_score_stage=Path(previous['stage']), previous_family=Path(previous['stage']).parent / 'family',
                    previous_deployment_sha256=previous['deployment_sha256'], output=run / 'handoff', guard=check,history_proof=run/'score-history-window.json',**observation_handoff)
                result = install._activate_handoff(run / 'handoff', guard=check,_reservation=reservation)
            except BaseException as error:
                if isinstance(error, install.PreparerReconciliationRequired) or any(
                    'quiescent' in note or 'cleanup unproven' in note.lower() or 'Concurrent changes' in note
                    for note in getattr(error, '__notes__', [])):
                    restoration['safe'] = False
                raise
    save(run / 'activation-result.json', result)
    return result
