"""Read original shared-state weather emissions without inventing OH receipts."""
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_contracts import validate_household_state,MAX_STATE_BYTES
from household_observation import _private_file

COMMON=set('schema state_id bundle_id weather_id production_issue_id evidence_id state_bytes_sha256 root_published_at confirmed_at issued publication_target local_coverage_qualified probability_claim automatic_actuation emission_id'.split())
DECLARED={'score_policy_id','evaluation_population','published_rows','score_rows'}


def read_shared_weather_emission(store,emission_id):
    if not isinstance(emission_id,str) or not DIGEST.fullmatch(emission_id):raise ValueError('original shared emission identity required')
    root=Path(store);receipt=loads(_private_file(root/'weather-emissions'/(emission_id+'.json'),16*1024**2)[0])
    version=receipt.get('schema');fields=COMMON if version=='earthship-confirmed-shared-weather-emission/v1' else COMMON|DECLARED
    if (version not in ('earthship-confirmed-shared-weather-emission/v1','earthship-confirmed-shared-weather-emission/v2') or set(receipt)!=fields or
        receipt['emission_id']!=emission_id or identity({k:v for k,v in receipt.items() if k!='emission_id'})!=emission_id or
        receipt['issued'] is not True or receipt['publication_target']!='household_shared_state' or
        any(receipt[k] is not False for k in ('local_coverage_qualified','probability_claim','automatic_actuation'))):
        raise ValueError('original confirmed shared weather emission differs')
    for key in ('state_id','bundle_id','weather_id','production_issue_id','evidence_id','state_bytes_sha256'):
        if not isinstance(receipt[key],str) or not DIGEST.fullmatch(receipt[key]):raise ValueError('original shared dependency identity required')
    raw=_private_file(root/'objects'/(receipt['state_id']+'.json'),MAX_STATE_BYTES)[0]
    state=loads(raw);validate_household_state(state,now=state['published_at'])
    if sha256(raw).hexdigest()!=receipt['state_bytes_sha256'] or canonical(state)!=raw:raise ValueError('original emitted state bytes differ')
    weather=(state.get('forecast') or {}).get('weather')
    if (weather is None or state['state_id']!=receipt['state_id'] or state['forecast']['bundle_id']!=receipt['bundle_id'] or
        weather['weather_id']!=receipt['weather_id'] or weather['production']['issue_id']!=receipt['production_issue_id'] or
        state['published_at']!=receipt['root_published_at'] or
        not clock(state['published_at'])<=clock(receipt['confirmed_at'])<clock(weather['valid_until'])):
        raise ValueError('original shared publication lineage or clocks differ')
    from .weather_originals import read_weather_original
    original=read_weather_original(root,weather)
    if original['evidence_id']!=receipt['evidence_id']:raise ValueError('original shared weather evidence differs')
    if version.endswith('/v2'):
        from .weather_score_targets import declare_shared_weather_targets
        expected=declare_shared_weather_targets(original,weather,confirmed_at=receipt['confirmed_at'])
        if any(receipt[k]!=v for k,v in expected.items()):raise ValueError('original shared scoring declaration differs')
    return receipt,state,original
