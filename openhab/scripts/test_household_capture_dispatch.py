"""Lifecycle failures are synthetic; original captured files and claims are real."""
from pathlib import Path
import sys,subprocess,os
import pytest
from test_household_forecast_opportunity_storage import captured
from household.forecast_opportunity import transition,mark_capture_ready,read_capture_ready,read_capture_checkpoint,REQUEST
from household.capture_dispatch import dispatch,FLAG


def ready(tmp_path,monkeypatch):
    c,args=captured(tmp_path,monkeypatch);pin,_=transition(**args)
    mark_capture_ready(store=c.store,document=c.document,clock_now=c.args['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    argv=[FLAG,'--publish','--shared-common-prepare','--shared-independent-prepare','--shared-independent-capture',
        '--shared-state-store',str(c.store)]
    return c,args,pin,argv


@pytest.mark.parametrize('status',[0,1,75,130,-9])
def test_one_claim_one_launcher_call_for_every_terminal_outcome(tmp_path,monkeypatch,status):
    c,args,pin,argv=ready(tmp_path,monkeypatch);calls=[]
    originals={p:p.read_bytes() for p in (c.store/'weather-blobs').iterdir()}
    def launch(command):
        calls.append(command)
        assert read_capture_ready(c.store) is None
        assert read_capture_checkpoint(c.store,pin)[2].content==args['frozen'].content
        assert command[:13]==['--production','--minimum-mib','384','--preferred-mib','768','--tasks','24','--seconds','90','--admission-wait-seconds','10','--',sys.executable]
        assert command[-2:]==['--shared-common-request-checkpoint',pin] and FLAG not in command
        return status
    result=dispatch(argv,launch=launch)
    assert len(calls)==1 and result['exit_code']==status and result['models_executed'] is None
    assert read_capture_ready(c.store) is None and (c.store/REQUEST).exists()
    assert all(p.read_bytes()==raw for p,raw in originals.items())


def test_interrupted_supervisor_retains_request_for_explicit_recovery_without_reacquisition(tmp_path,monkeypatch):
    c,args,pin,argv=ready(tmp_path,monkeypatch)
    def killed(command):raise KeyboardInterrupt('synthetic supervisor interruption')
    with pytest.raises(KeyboardInterrupt):dispatch(argv,launch=killed)
    assert read_capture_ready(c.store) is None and (c.store/REQUEST).exists()
    calls=[]
    result=dispatch(argv,launch=lambda command:calls.append(command) or 0)
    assert len(calls)==1 and result['request']==dict(status='recovered_request',checkpoint_sha256=pin)
    assert read_capture_checkpoint(c.store,pin)[2].content==args['frozen'].content


def test_new_pending_signal_during_attempt_survives_older_terminal_result(tmp_path,monkeypatch):
    c,args,pin,argv=ready(tmp_path,monkeypatch)
    def deferred(command):
        # An independent producer marks another activation while this service
        # runs. Same-input retry is enough to prove the signal is not consumed.
        mark_capture_ready(store=c.store,document=c.document,clock_now=c.args['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
        return 75
    result=dispatch(argv,launch=deferred)
    assert result['exit_code']==75 and read_capture_ready(c.store)[0]==pin


def test_claim_is_bounded_metadata_and_remains_in_archive_quota_and_custody_graph(tmp_path,monkeypatch):
    from household.forecast_opportunity import claim_capture_ready,read_head
    import household.weather_originals as originals
    from household.state_publication import assemble_household_state,publish_household_state
    from household.state_archive_catalog import capture
    c,args,pin,argv=ready(tmp_path,monkeypatch)
    before=sum(n for _,n in originals.archive_inventory(c.store));head=read_head(c.store)
    with monkeypatch.context() as patch:
        patch.setattr(originals,'read_forecast_inputs',lambda *a,**kw:pytest.fail('forecast capsule decoded before admission'))
        assert claim_capture_ready(store=c.store,guard=lambda:None)['checkpoint_sha256']==pin
    assert sum(n for _,n in originals.archive_inventory(c.store))==before
    assert read_head(c.store)==head
    state=assemble_household_state(snapshot=args['frozen'].to_dict()['input_snapshot'],forecast=None,advisories=None,
        history={},applicability={},previous_state=None,now=c.now[0].isoformat())
    publish_household_state(state,store=c.store,expected_current_id=None,guard=lambda:None)
    rows={row['path']:row for row in capture(c.store)['objects']}
    assert rows[REQUEST]['required_paths']==['weather-blobs/'+pin+'.json']


def test_claim_guard_refusal_keeps_unclaimed_signal_and_immutable_inputs(tmp_path,monkeypatch):
    from household.forecast_opportunity import claim_capture_ready
    c,args,pin,argv=ready(tmp_path,monkeypatch)
    def fail():raise TimeoutError('claim guard')
    with pytest.raises(TimeoutError):claim_capture_ready(store=c.store,guard=fail)
    assert read_capture_ready(c.store)[0]==pin and not (c.store/REQUEST).exists()


def test_no_signal_or_previous_request_does_not_call_admission(tmp_path,monkeypatch):
    c,args=captured(tmp_path,monkeypatch)
    argv=[FLAG,'--publish','--shared-common-prepare','--shared-independent-prepare','--shared-independent-capture','--shared-state-store',str(c.store)]
    assert dispatch(argv,launch=lambda command:pytest.fail('unexpected launch'))['status']=='awaiting_common_dispatch'


def test_resource_main_is_reused_with_original_arguments_and_argv_is_restored(monkeypatch):
    import household_job_run
    from household.capture_dispatch import _launch
    original=sys.argv;seen=[]
    monkeypatch.setattr(household_job_run,'main',lambda:seen.append(list(sys.argv)) or 75)
    assert _launch(['--production','--','/private/synthetic-command'])==75
    assert seen[0][1:]==['--production','--','/private/synthetic-command'] and sys.argv is original


def test_entry_dispatches_before_model_imports_and_disables_bytecode(tmp_path):
    source=Path(__file__).with_name('component_household_worker.py')
    (tmp_path/source.name).write_bytes(source.read_bytes())
    package=tmp_path/'household';package.mkdir();(package/'__init__.py').write_text('')
    (package/'capture_dispatch.py').write_text("import sys\ndef main():\n assert 'component_household_files' not in sys.modules\n assert 'weather_learning.production_pv_runtime' not in sys.modules\n return 75\n")
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONDONTWRITEBYTECODE','PYTHONPATH')}
    result=subprocess.run([sys.executable,str(tmp_path/source.name),FLAG],env=env,capture_output=True,timeout=10)
    assert result.returncode==75,result.stderr
    assert not list(tmp_path.rglob('__pycache__'))


def test_actual_claim_import_does_not_load_numpy_or_numerical_worker_modules():
    code="from household.forecast_opportunity import claim_capture_ready;import sys;assert 'numpy' not in sys.modules;assert 'household_observation' not in sys.modules;assert 'component_household_files' not in sys.modules"
    result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,timeout=10)
    assert result.returncode==0,result.stderr


@pytest.mark.parametrize('damage',['none','mode','large','hardlink','symlink','directory'])
def test_lightweight_private_reader_preserves_frozen_reader_contract(tmp_path,damage):
    from household.state_storage import read_private_file,require_private_directory
    from household_observation import _private_file,_directory
    root=tmp_path/'private';root.mkdir(mode=0o700);path=root/'input';path.write_bytes(b'original');path.chmod(0o600)
    if damage=='mode':path.chmod(0o644)
    elif damage=='hardlink':os.link(path,root/'other')
    elif damage=='symlink':path.rename(root/'original');path.symlink_to(root/'original')
    elif damage=='directory':path.unlink();path.mkdir()
    bound=2 if damage=='large' else 100
    def observed(reader):
        try:return 'ok',reader(path,bound)
        except (ValueError,OSError) as error:return type(error),str(error)
    assert observed(read_private_file)==observed(_private_file)
    assert require_private_directory(root)==_directory(root)


def test_signal_visible_before_producer_unlock_waits_then_launches_once(tmp_path,monkeypatch):
    import fcntl,threading
    c,args,pin,argv=ready(tmp_path,monkeypatch)
    fd=os.open(c.store/'publication.lock',os.O_RDWR)
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    released=threading.Event();calls=[]
    def release():fcntl.flock(fd,fcntl.LOCK_UN);released.set()
    timer=threading.Timer(.15,release);timer.start()
    try:
        def launch(command):
            assert released.is_set();calls.append(command)
            assert read_capture_ready(c.store) is None
            return 75
        result=dispatch(argv,launch=launch)
        assert result['exit_code']==75 and len(calls)==1
        assert result['request']['checkpoint_sha256']==pin
    finally:
        timer.join(timeout=2);os.close(fd)


@pytest.mark.parametrize('failure',['deadline','guard','interrupt'])
def test_contended_claim_is_bounded_and_never_consumes_signal(tmp_path,monkeypatch,failure):
    import fcntl
    from types import SimpleNamespace
    import household.forecast_opportunity as opportunity
    c,args,pin,argv=ready(tmp_path,monkeypatch)
    fd=os.open(c.store/'publication.lock',os.O_RDWR);fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    now=[0.];checks=[]
    def guard():
        checks.append(1)
        if failure=='guard' and len(checks)>1:raise ValueError('claim source refused')
    def sleep(seconds):
        assert 0<seconds<=.025
        if failure=='interrupt':raise KeyboardInterrupt('claim interrupted')
        now[0]+=5
    monkeypatch.setattr(opportunity,'time',SimpleNamespace(monotonic=lambda:now[0],sleep=sleep))
    try:
        expected={'deadline':TimeoutError,'guard':ValueError,'interrupt':KeyboardInterrupt}[failure]
        with pytest.raises(expected):opportunity.claim_capture_ready(store=c.store,guard=guard)
        assert read_capture_ready(c.store)[0]==pin and not (c.store/REQUEST).exists()
    finally:os.close(fd)


def test_dispatch_distinguishes_physical_success_from_forecast_failure(tmp_path, monkeypatch):
    from household.capture_dispatch import ATTEMPT, tag_result
    from household.codec import canonical
    c, _, pin, argv = ready(tmp_path, monkeypatch)
    owner = tmp_path/'owner'
    owner.mkdir(mode=0o700)
    path = owner/'last-result.json'
    argv += ['--state', str(owner)]
    attempts = []

    def run(command):
        attempt = command[command.index(ATTEMPT)+1]
        attempts.append(attempt)
        if len(attempts) == 1:
            record = dict(status='source_state_published', production_states_written=True,
                          automatic_actuation=False, forecast_reissued=False,
                          independent_forecast_preparation=dict(
                              status='failed_after_source_publication', reason='ValueError',
                              failure=dict(phase='preparation', code='forecast_opportunity_expired',
                                           frames=['private text']), forecast_published=False))
            path.write_bytes(canonical(tag_result(record, attempt, maximum_bytes=16384)))
            path.chmod(0o600)
        return 0

    result = dispatch(argv, launch=run)
    assert result['exit_code'] == 0 and result['request']['checkpoint_sha256'] == pin
    assert result['worker_outcome'] == dict(status='failed_after_source_publication',
        phase='preparation', code='forecast_opportunity_expired', error_type='ValueError',
        forecast_published=False)
    assert 'private text' not in str(result)
    # Even the same checkpoint cannot reuse another process's completion.
    again = dispatch(argv, launch=run)
    assert again['request']['checkpoint_sha256'] == pin and again['worker_outcome'] is None
    assert len(set(attempts)) == 2


def test_outcome_does_not_displace_offer_or_expose_arbitrary_fields(tmp_path):
    from household.capture_dispatch import _outcome, tag_result
    from household.codec import canonical
    owner = tmp_path/'owner'
    owner.mkdir(mode=0o700)
    path = owner/'last-result.json'
    attempt = 'a'*32
    stage = dict(status='published', forecast_published=True)
    row = dict(automatic_actuation=False, forecast_reissued=True, production_states_written=True,
               independent_forecast_preparation=stage, hourly_candidate_offer={'example': 'unchanged'})
    assert tag_result(row, attempt, maximum_bytes=len(canonical(row))) is row
    assert tag_result(row, 'wrong', maximum_bytes=16384) is row

    def read():
        path.write_bytes(canonical(tag_result(row, attempt, maximum_bytes=16384)))
        path.chmod(0o600)
        return _outcome(owner, attempt)

    assert read() == dict(status='published', forecast_published=True)
    row['shared_state'] = dict(publication_retention_status='FAILED_AFTER_PUBLICATION',
                               confirmation_retry='timeout')
    stage['thermal_failure'] = dict(code='thermal_source_opportunity_expired', frames=['private text'])
    assert read() == dict(status='published', forecast_published=True, confirmation_missing=True,
                          confirmation_retry='timeout', thermal_failure='thermal_source_opportunity_expired')
    row['shared_state'] = dict(confirmation_retry='private text')
    stage['thermal_failure'] = dict(code=['private text'])
    assert read() == dict(status='published', forecast_published=True, thermal_failure='unclassified')
    del row['shared_state'], stage['thermal_failure']
    row['forecast_reissued'] = False
    assert read() is None
    stage.update(status='failed_after_source_publication', forecast_published=None,
                 reason='private text', failure=dict(phase='private text', code='private text'))
    assert read() == dict(status='failed_after_source_publication', forecast_published=None,
                          phase='unknown', code='unclassified')
    for raw in (b'{', b' ' * 16385, b'{"dispatch_attempt":"a","dispatch_attempt":"b"}'):
        path.write_bytes(raw)
        assert _outcome(owner, attempt) is None


@pytest.mark.parametrize('option', ['--shared-dispatch-attempt', '--shared-dispatch-attempt=other',
                                    '--shared-common-request-checkpoint=other'])
def test_external_attempt_identity_rejected_before_claim(tmp_path, monkeypatch, option):
    c, _, pin, argv = ready(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        dispatch([*argv, option], launch=lambda _: pytest.fail('unexpected launch'))
    assert read_capture_ready(c.store)[0] == pin


def test_dispatch_worker_argument_and_receipt_round_trip(tmp_path, monkeypatch):
    import component_household_worker as worker
    _, _, pin, argv = ready(tmp_path, monkeypatch)
    owner = tmp_path/'owner'
    owner.mkdir(mode=0o700)
    argv += ['--state', str(owner), '--profile', str(tmp_path/'profile'), '--profile-sha256', 'a'*64]
    calls = []

    def publish(**kwargs):
        calls.append(kwargs['shared_common_request_checkpoint'])
        return dict(status='source_state_published', automatic_actuation=False,
                    forecast_reissued=True, production_states_written=True,
                    independent_forecast_preparation=dict(status='published', forecast_published=True))

    monkeypatch.setattr(worker, 'run', publish)
    previous = os.umask(0o077)
    try:
        result = dispatch(argv, launch=lambda cmd: worker.main(cmd[cmd.index('--')+3:]))
    finally:
        os.umask(previous)
    assert calls == [pin]
    assert result['exit_code'] == 0
    assert result['worker_outcome'] == dict(status='published', forecast_published=True)


@pytest.mark.parametrize('message,code', [
    ('publication host OOM or worker memory-limit counters changed', 'oom_or_worker_limit'),
    ('verified publication resources required', 'resource_admission'),
    ('publication host OOM or worker memory-limit counters changed: private', 'unclassified'),
])
def test_preparation_refusal_reaches_matching_dispatch_only(tmp_path, message, code):
    from household.capture_dispatch import _outcome, tag_result
    from household.codec import canonical
    from household.source_handoff_worker import _preparation_failure

    owner = tmp_path/'owner'
    owner.mkdir(mode=0o700)
    attempt = 'a'*32
    try:
        raise ValueError(message)
    except ValueError as error:
        failure = _preparation_failure(error, 'preparation')
    assert failure['code'] == code and message not in str(failure)
    stage = dict(status='failed_after_source_publication', reason='ValueError', failure=failure)
    row = dict(automatic_actuation=False, independent_forecast_preparation=stage)
    path = owner/'last-result.json'
    path.write_bytes(canonical(tag_result(row, attempt, maximum_bytes=16384)))
    path.chmod(0o600)
    assert _outcome(owner, 'b'*32) is None
    assert _outcome(owner, attempt) == dict(status=stage['status'], forecast_published=None,
                                             phase='preparation', code=code, error_type='ValueError')
