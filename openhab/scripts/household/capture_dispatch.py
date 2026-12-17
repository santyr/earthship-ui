"""Lightweight lifecycle entry for the existing common numerical worker.

Claim only the operational signal, then call the unchanged resource launcher
once. No models, source acquisition, new scheduler or automatic retry lives here.
"""
from pathlib import Path
import argparse,json,os,sys,time

FLAG='--shared-dispatch-common-prepare'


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
            '--shared-common-request-checkpoint' in argv):
        raise ValueError('one explicit separate common numerical dispatch required')
    if any(arg.split('=',1)[0] in ('--shared-observations','--shared-observation-capture',
            '--shared-observation-request','--shared-dispatch-observations') for arg in argv):
        raise ValueError('observation and common forecast dispatch require separate modes')
    from .packed_archive_rollover import add_publication_selection_arguments, selected_packed_publication
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument('--shared-state-store',type=Path,required=True)
    add_publication_selection_arguments(parser)
    args,_=parser.parse_known_args(argv)
    deadline=time.monotonic()+10
    def guard():
        if time.monotonic()>=deadline:raise TimeoutError('bounded capture signal claim elapsed')
    with selected_packed_publication(args.shared_state_store,args.shared_archive_journal,
            intent_sha256=args.shared_archive_intent_sha256,guard=guard):
     request=claim_capture_ready(store=args.shared_state_store,guard=guard)
    if request is None:return dict(status='awaiting_common_dispatch',exit_code=0,automatic_actuation=False)
    worker=Path(__file__).resolve().parents[1]/'component_household_worker.py'
    child=[a for a in argv if a!=FLAG]+['--shared-common-request-checkpoint',request['checkpoint_sha256']]
    # Reserve 384 MiB for forecast publication, which peaked at 301 MiB. No admission
    # second spawn is allowed. The launcher waits only before first admission.
    command=['--production','--minimum-mib','384','--preferred-mib','768','--tasks','24','--seconds','90',
        '--admission-wait-seconds','10','--',sys.executable,str(worker),*child]
    status=launch(command)
    if type(status) is not int:raise ValueError('original launcher terminal status required')
    return dict(status='common_dispatch_attempt_finished',request=request,exit_code=status,
        models_executed=None,production_states_written=None,automatic_actuation=False)


def main(argv=None):
    os.umask(0o077);sys.dont_write_bytecode=True
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    try:result=dispatch(list(sys.argv[1:] if argv is None else argv))
    except (OSError,ValueError,TimeoutError) as error:
        result=dict(status='common_dispatch_refused',exit_code=1,reason=type(error).__name__,automatic_actuation=False)
    print(json.dumps(result),flush=True)
    return result['exit_code']
