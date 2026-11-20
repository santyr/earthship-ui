"""Join retained candidate custody/replay to matched outcome arithmetic.

No query, fit, selection, publication or control. Acquisition remains with the
existing bounded source adapters; original first availability controls eligibility.
"""
from pathlib import Path
from hashlib import sha256
import sys
from .codec import canonical,loads,identity
from .state_fields import clock
from .multiday_replay import replay_retained_candidate
from .state_archive_multiday import bind_multiday_candidates
from .multiday_outcomes import seal_multiday_outcomes,outcome_runtime_manifest,MAX_BYTES
from household_observation import _private_file

SCHEMA='earthship-retained-multiday-outcomes/v1'


def dispatch_runtime_manifest():
    from household_snapshot import _household_source_paths,_read
    import earthship_energy
    root=Path(__file__).resolve().parents[1]
    roots=['household/multiday_outcome_dispatch.py','household_snapshot.py','household_observation.py',
        'household_ac_load_window.py','household_ac_load_model.py','household_ac_load_extension.py','household_profiled_storage.py','household_pv_model.py','advisory_windows.py']
    # The retained scorer includes archive readers as well as the numerical graph.
    max_sources=160
    paths={'openhab/scripts/'+str(p.relative_to(root)):p for p in _household_source_paths(roots,scripts=root,max_sources=max_sources)}
    companion=Path(earthship_energy.__file__).resolve().parent
    paths.update({'companion/earthship_energy/'+name:companion/name for name in
        ('__init__.py','bms_evidence.py','ac_evidence.py','power_evidence.py','power_intervals.py','trough_assessment.py')})
    if len(paths)>max_sources:raise ValueError('bounded retained outcome dispatch source closure required')
    result={name:sha256(_read(path,262144)).hexdigest() for name,path in paths.items()}
    result['runtime/python-executable']=sha256(_read(Path(sys.executable).resolve(),64*1024**2)).hexdigest()
    result['runtime/America-Denver-zoneinfo']=sha256(_read(Path('/usr/share/zoneinfo/America/Denver'),262144)).hexdigest()
    result['runtime/python-version']=identity(dict(version=sys.version))
    from weather_learning.source_bundle import capture_sources
    bundle={name:sha256(raw).hexdigest() for name,raw in capture_sources(root.parent.parent).items()}
    bundle.update({name:pin for name,pin in result.items() if name.startswith('companion/')})
    result['runtime/execution-source-bundle']=identity(bundle)
    return result


def seal_retained_outcomes(*,owner_store,marker_path,marker_sha256,interpreter,scratch,hour_sources,endpoint_sources,
                           outcome_configuration,assessed_at,guard=lambda:None,replay_timeout_seconds=15):
    guard();runtime=dispatch_runtime_manifest()
    binding=bind_multiday_candidates(owner_store=owner_store,markers=[dict(path=str(marker_path),bytes_sha256=marker_sha256)],guard=guard)
    originals={Path(row['path']):_private_file(Path(row['path']),16*1024**2) for row in binding['objects']}
    def unchanged():
        guard()
        for path,pair in originals.items():
            if _private_file(path,16*1024**2)!=pair:raise ValueError('retained outcome original changed')
    marker=loads(originals[Path(marker_path)][0])
    if marker['available_while_fresh'] is not True:raise ValueError('candidate not originally retained while fresh')
    receipt=loads(originals[Path(marker['receipt_path'])][0]);candidate=receipt['candidate'];unchanged()
    replay=replay_retained_candidate(owner_store=owner_store,marker_path=marker_path,marker_sha256=marker_sha256,
        interpreter=interpreter,scratch=scratch,guard=unchanged,timeout_seconds=replay_timeout_seconds)
    availability=dict(schema='earthship-multiday-candidate-availability/v1',candidate_id=candidate['candidate_id'],
        available_at=marker['available_at'],source_ref=marker_sha256,population=marker['population'])
    score=seal_multiday_outcomes(candidate=candidate,state=receipt['inputs']['state'],load_source=receipt['inputs']['load_source'],
        forecast_runtime_id=candidate['runtime_id'],availability=availability,outcome_configuration=outcome_configuration,hour_sources=hour_sources,
        endpoint_sources=endpoint_sources,assessed_at=assessed_at,runtime_manifest=outcome_runtime_manifest(),guard=unchanged,
        forecast_snapshot=receipt['inputs'].get('forecast_snapshot'))
    result=dict(schema=SCHEMA,inputs=dict(owner_store=str(owner_store),marker_path=str(marker_path),marker_sha256=marker_sha256,
        interpreter=str(interpreter)),retention_id=marker['retention_id'],forecast_replay=replay,dispatch_runtime_manifest=runtime,score=score,
        predictive_qualification='not_established',promotion_allowed=False,automatic_actuation=False)
    result['report_id']=identity(result)
    if len(canonical(result))>MAX_BYTES+262144:raise ValueError('bounded retained outcome report required')
    unchanged()
    if runtime!=dispatch_runtime_manifest():raise ValueError('retained outcome dispatch runtime changed')
    return loads(canonical(result))


def replay_retained_outcomes(report,*,scratch,guard=lambda:None):
    if (not isinstance(report,dict) or len(canonical(report))>MAX_BYTES+262144 or report.get('schema')!=SCHEMA
            or report.get('report_id')!=identity({k:v for k,v in report.items() if k!='report_id'})
            or report.get('dispatch_runtime_manifest')!=dispatch_runtime_manifest()):raise ValueError('original retained outcome report/runtime required')
    data=report['score']['inputs']
    repeated=seal_retained_outcomes(**report['inputs'],scratch=scratch,hour_sources=data['hour_sources'],endpoint_sources=data['endpoint_sources'],
        outcome_configuration=data['outcome_configuration'],assessed_at=clock(data['assessed_at']),guard=guard)
    if canonical(repeated)!=canonical(report):raise ValueError('original retained outcome report differs')
    return repeated
