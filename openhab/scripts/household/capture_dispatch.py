"""Lightweight lifecycle entry for the existing common numerical worker.

Claim only the operational signal, then call the unchanged resource launcher
once. No models, source acquisition, new scheduler or automatic retry lives here.
"""
from pathlib import Path
import argparse,json,os,re,secrets,sys,time

FLAG='--shared-dispatch-common-prepare'


ATTEMPT = '--shared-dispatch-attempt'
RESULT_LIMIT = 16 * 1024
_REASONS = frozenset("""
    oom_or_worker_limit resource_admission
    source_opportunity_expired forecast_opportunity_expired checkpoint_opportunity_expired
    worker_opportunity_expired thermal_source_opportunity_expired thermal_initial_receipt_expired
    thermal_execution_sources_changed thermal_node_unavailable extended_pv_support_unavailable
    extended_pv_geometry_or_owner_unavailable extended_pv_weather_hour_unavailable
    extended_pv_complete_day_unavailable preissue_inputs_unavailable
""".split())


def tag_result(checkpoint, attempt, *, maximum_bytes):
    """The original result and hourly offer have priority over diagnostics."""
    from .codec import canonical
    if not isinstance(attempt, str) or not re.fullmatch('[0-9a-f]{32}', attempt):
        return checkpoint
    tagged = dict(checkpoint, dispatch_attempt=attempt)
    return tagged if len(canonical(tagged)) <= maximum_bytes else checkpoint


def _outcome(owner, attempt):
    """Read only the new child's atomic checkpoint. Never export arbitrary worker text."""
    from .codec import loads
    from .state_storage import read_private_file, require_private_directory
    try:
        require_private_directory(owner)
        checkpoint = loads(read_private_file(owner / 'last-result.json', RESULT_LIMIT)[0])
        if checkpoint.get('dispatch_attempt') != attempt or checkpoint.get('automatic_actuation') is not False:
            return None
        stage = checkpoint.get('independent_forecast_preparation', {})
        failure = stage.get('failure', {})
        phase = failure.get('phase')
        code = failure.get('code', stage.get('reason'))
        kind = stage.get('reason')
        forecast = stage.get('forecast_published')
        status = stage.get('status', checkpoint.get('status'))
        if status not in ('published', 'prepared', 'unavailable', 'failed_after_source_publication',
                          'awaiting_completed_common_capture', 'awaiting_fresh_common_capture',
                          'source_state_already_published', 'source_state_retained_for_forecast',
                          'source_state_published'):
            return None
        if status == 'published':
            if (forecast is not True or checkpoint.get('forecast_reissued') is not True
                    or checkpoint.get('production_states_written') is not True):
                return None
        elif forecast is not False and forecast is not None:
            return None
        result = dict(status=status, forecast_published=forecast)
        if status == 'published':
            shared = checkpoint.get('shared_state')
            if isinstance(shared, dict):
                retry = shared.get('confirmation_retry')
                if retry in ('confirmed', 'superseded', 'different_forecast', 'timeout', 'io_error', 'validation_refused'):
                    result['confirmation_retry'] = retry
                if shared.get('publication_retention_status') == 'FAILED_AFTER_PUBLICATION':
                    result['confirmation_missing'] = True
            thermal = stage.get('thermal_failure')
            if isinstance(thermal, dict):
                cause = thermal.get('code')
                result['thermal_failure'] = cause if isinstance(cause, str) and cause in _REASONS else 'unclassified'
        if status in ('failed_after_source_publication', 'unavailable'):
            result.update(phase=phase if phase in ('qualification', 'preparation', 'publication',
                                                    'confirmation') else 'unknown',
                          code=code if code in _REASONS else 'unclassified')
            if kind in ('TimeoutError', 'ValueError', 'OSError', 'MemoryError', 'KeyError', 'TypeError'):
                result['error_type'] = kind
        return result
    except (OSError, ValueError, TypeError, AttributeError, RecursionError, OverflowError):
        return None


def _launch(arguments):
    # Reuse the original admission, startup permission, pressure monitoring,
    # scope cancellation and SIGTERM handling without a second launch process.
    from household_job_run import main
    original=sys.argv
    try:
        sys.argv=[str(Path(__file__).resolve().parents[3]/'scripts/run-household-job.py'),*arguments]
        return main()
    finally:sys.argv=original


def dispatch(argv,*,launch=_launch):
    from .forecast_opportunity import claim_capture_ready
    if (not isinstance(argv,list) or not 1<=len(argv)<=256 or
            any(not isinstance(a,str) or '\x00' in a for a in argv) or sum(map(len,argv))>32768):
        raise ValueError('bounded common dispatch arguments required')
    required=(FLAG,'--publish','--shared-common-prepare','--shared-independent-capture','--shared-independent-prepare','--shared-state-store')
    if (any(argv.count(flag)!=1 for flag in required) or '--shared-common-capture' in argv or
            any(a.split('=',1)[0] in ('--shared-common-request-checkpoint', ATTEMPT) for a in argv)):
        raise ValueError('one explicit separate common numerical dispatch required')
    if any(arg.split('=',1)[0] in ('--shared-observations','--shared-observation-capture',
            '--shared-observation-request','--shared-dispatch-observations') for arg in argv):
        raise ValueError('observation and common forecast dispatch require separate modes')
    from .packed_archive_rollover import add_publication_selection_arguments, selected_packed_publication
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument('--shared-state-store',type=Path,required=True)
    parser.add_argument('--state',type=Path,default=Path.home()/'.local/state/household-intel/calibrated-energy')
    add_publication_selection_arguments(parser)
    args,_=parser.parse_known_args(argv)
    attempt=secrets.token_hex(16)
    deadline=time.monotonic()+10
    def guard():
        if time.monotonic()>=deadline:raise TimeoutError('bounded capture signal claim elapsed')
    with selected_packed_publication(args.shared_state_store,args.shared_archive_journal,
            intent_sha256=args.shared_archive_intent_sha256,guard=guard):
     request=claim_capture_ready(store=args.shared_state_store,guard=guard)
    if request is None:return dict(status='awaiting_common_dispatch',exit_code=0,automatic_actuation=False)
    worker=Path(__file__).resolve().parents[1]/'component_household_worker.py'
    child=[a for a in argv if a!=FLAG]+[ATTEMPT,attempt,'--shared-common-request-checkpoint',request['checkpoint_sha256']]
    # Reserve 384 MiB for forecast publication, which peaked at 301 MiB. No admission
    # second spawn is allowed. The launcher waits only before first admission.
    command=['--production','--minimum-mib','384','--preferred-mib','768','--tasks','24','--seconds','90',
        '--admission-wait-seconds','10','--',sys.executable,str(worker),*child]
    status=launch(command)
    if type(status) is not int:raise ValueError('original launcher terminal status required')
    return dict(status='common_dispatch_attempt_finished',request=request,exit_code=status,
        worker_outcome=_outcome(args.state,attempt) if status==0 else None,
        models_executed=None,production_states_written=None,automatic_actuation=False)


def main(argv=None):
    os.umask(0o077);sys.dont_write_bytecode=True
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    try:result=dispatch(list(sys.argv[1:] if argv is None else argv))
    except (OSError,ValueError,TimeoutError) as error:
        result=dict(status='common_dispatch_refused',exit_code=1,reason=type(error).__name__,automatic_actuation=False)
    print(json.dumps(result),flush=True)
    return result['exit_code']
