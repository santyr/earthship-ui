"""Score confirmed shared-weather originals against mature acquired outcomes."""
from datetime import timedelta
from pathlib import Path
from hashlib import sha256
from .codec import identity
from .state_fields import clock,DIGEST
from .shared_weather_emissions import read_shared_weather_emission
from weather_learning.marginal_outcomes import MarginalObservation,load_observation
from weather_learning.probabilistic import ForecastInput
from weather_learning.probabilistic_retained import prepare_marginal_source
from weather_learning.production_scoring import _local_score,_procedure,scoring_runtime
from weather_learning.probabilistic_evaluation import _raw_score


def score_shared_weather(store,*,emission_id,row_sha256,observation,assessed_at):
    if not isinstance(row_sha256,str) or not DIGEST.fullmatch(row_sha256):raise ValueError('original shared row identity required')
    if not isinstance(observation,MarginalObservation):raise ValueError('original acquired shared-weather observation required')
    emission,state,original=read_shared_weather_emission(store,emission_id)
    if emission['schema']!='earthship-confirmed-shared-weather-emission/v2':
        raise ValueError('shared score targets were not predeclared at publication')
    if row_sha256 not in {r['row_sha256'] for r in emission['score_rows']}:
        raise ValueError('actual published predeclared shared score target required')
    issue=original['production'];row=next(r for r in issue['rows'] if identity(r)==row_sha256)
    body=load_observation(observation.to_dict()).to_dict();args=dict(row['forecast']);input_id=args.pop('input_sha256');frame=ForecastInput(**args)
    if frame.input_sha256!=input_id:raise ValueError('original shared forecast input differs')
    if (body['kind'],body['target_start'],body['target_end'])!=(frame.kind,frame.target_start,frame.target_end):
        raise ValueError('matching acquired shared-weather target required')
    assessed=clock(assessed_at)
    if assessed<clock(frame.target_end)+timedelta(minutes=2) or clock(body['available_at'])>assessed:
        raise ValueError('mature actually available shared-weather observation required')
    source=prepare_marginal_source(issue['source_originals'][frame.forecast_sha256],assessed_at=clock(issue['decision_at']))
    restored=source.forecast(frame.kind,target=clock(frame.target_end),quality=body['quality'],origin=clock(frame.origin))
    compatible=restored is not None and restored.input_sha256==frame.input_sha256
    prediction=row['prediction'];local=None
    if prediction is not None:
        if (prediction['source_input_sha256']!=frame.input_sha256 or prediction['source_forecast_sha256']!=frame.forecast_sha256 or
            (prediction['target_start'],prediction['target_end'])!=(frame.target_start,frame.target_end)):
            raise ValueError('original shared prediction input differs')
        if compatible:local=_local_score(prediction,body['value'])
    runtime=scoring_runtime();manifest={name:sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in
        ('shared_weather_scoring.py','shared_weather_emissions.py','weather_score_targets.py','weather_originals.py','weather_blob_storage.py')}
    from weather_learning import production_scoring as metric_source
    for name in ('production_scoring.py','production_emissions.py','probabilistic.py','probabilistic_evaluation.py','marginal_outcomes.py','probabilistic_retained.py','contracts.py'):
        manifest['weather_learning/'+name]=sha256(Path(metric_source.__file__).with_name(name).read_bytes()).hexdigest()
    result=dict(schema='earthship-confirmed-shared-weather-score/v1',status='scored' if compatible else 'observation_cohort_mismatch',
                publication_target='household_shared_state',emission_id=emission_id,state_id=state['state_id'],
                weather_id=emission['weather_id'],evidence_id=original['evidence_id'],score_policy_id=emission['score_policy_id'],
                issue_sha256=issue['issue_sha256'],row_sha256=row_sha256,
                production_prediction_sha256=None if prediction is None else prediction['prediction_sha256'],
                model_sha256=None if prediction is None else prediction['model_sha256'],
                forecast=row['forecast'],observation={k:v for k,v in body.items() if k!='original'},
                raw=_raw_score(frame,body['value']) if compatible else None,local=local,
                measurement_cohort_compatible=compatible,published_at=emission['confirmed_at'],assessed_at=assessed_at,
                scoring_manifest=manifest,scoring_runtime=runtime,scoring_runtime_sha256=identity(runtime),
                **_procedure(issue,frame,prediction),issued_prediction_used=True,model_retrained=False,
                local_coverage_qualified=False,probability_claim=False,automatic_actuation=False)
    result['score_sha256']=identity(result);return result
