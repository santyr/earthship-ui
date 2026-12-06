"""Claim observation readiness before one existing bounded admission attempt."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json,os,sys,time
from .capture_dispatch import _launch

FLAG='--shared-dispatch-observations'


def dispatch(argv,*,launch=_launch,clock_now=lambda:datetime.now(timezone.utc)):
    from .observation_ready import claim
    from .state_fields import clock
    if (not isinstance(argv,list) or not 1<=len(argv)<=256
            or any(not isinstance(a,str) or '\x00' in a for a in argv) or sum(map(len,argv))>32768):
        raise ValueError('bounded observation dispatch arguments required')
    if any(argv.count(flag)!=1 for flag in (FLAG,'--publish','--shared-observations','--shared-state-store')):
        raise ValueError('one explicit existing observation dispatch required')
    forbidden=('--shared-observation-capture','--shared-observation-request','--shared-common-capture','--shared-common-prepare',
        '--shared-common-request-checkpoint','--shared-dispatch-common-prepare','--shared-independent-capture',
        '--multiday-receipt-selection','--multiday-receipt-selection-sha256',
        '--shared-independent-prepare','--shared-extended-pv','--shared-multiday-candidates','--shared-thermal-weather-selection')
    if any(arg.split('=',1)[0] in forbidden for arg in argv):raise ValueError('separate observation dispatch mode required')
    from .packed_archive_rollover import add_publication_selection_arguments, selected_packed_publication
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument('--shared-state-store',type=Path,required=True)
    add_publication_selection_arguments(parser)
    args,_=parser.parse_known_args(argv)
    deadline=time.monotonic()+10
    def guard():
        if time.monotonic()>=deadline:raise TimeoutError('bounded observation signal claim elapsed')
    with selected_packed_publication(args.shared_state_store,args.shared_archive_journal,
            intent_sha256=args.shared_archive_intent_sha256,guard=guard):
     request=claim(store=args.shared_state_store,guard=guard)
    if request is None:return dict(status='awaiting_observation_dispatch',exit_code=0,automatic_actuation=False)
    if clock(clock_now().isoformat())>=clock(request['expires_at']):
        return dict(status='observation_dispatch_expired',request=request,exit_code=0,models_executed=False,
            production_states_written=False,automatic_actuation=False)
    worker=Path(__file__).resolve().parents[1]/'component_household_worker.py'
    child=[a for a in argv if a!=FLAG]+['--shared-observation-request',request['request_sha256']]
    command=['--production','--minimum-mib','256','--preferred-mib','768','--tasks','24','--seconds','90',
        '--',sys.executable,str(worker),*child]
    status=launch(command)
    if type(status) is not int:raise ValueError('original observation launcher terminal status required')
    return dict(status='observation_dispatch_attempt_finished',request=request,exit_code=status,
        models_executed=None,production_states_written=None,automatic_actuation=False)


def main(argv=None):
    os.umask(0o077);sys.dont_write_bytecode=True;os.environ['PYTHONDONTWRITEBYTECODE']='1'
    try:result=dispatch(list(sys.argv[1:] if argv is None else argv))
    except (OSError,ValueError,TimeoutError) as error:
        result=dict(status='observation_dispatch_refused',exit_code=1,reason=type(error).__name__,automatic_actuation=False)
    print(json.dumps(result),flush=True);return result['exit_code']
