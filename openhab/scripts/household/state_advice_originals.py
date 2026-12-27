"""Original human-advice inputs under the common state's lock and quota."""
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_contracts import validate_household_state,MAX_STATE_BYTES
from .state_policy import replay_effective_advice_policy
from .advisories import coordinate_advice
from household_observation import _private_file

MAX_BYTES=128*1024
RUNTIME_FILES=('state_advice_originals.py','state_policy.py','state_scenarios.py','advisories.py',
               'codec.py','state_fields.py','control_contracts.py','evidence.py','forecast_contracts.py','forecast_views.py',
               'state_contracts.py','weather_view.py','advice/provisional.py','advice/contracts.py','advice/policy.py',
               '../household_observation.py','../household_snapshot.py')
FIELDS={'schema','state_id','state_bytes_sha256','bundle_id','input_snapshot_id','advisory_id',
        'producer_revision','inputs','runtime_manifest','issued','automatic_actuation','evidence_id'}


# The paired source forms differ by one constant in advisories.py.
# These pins are replay identifiers. Neither a file path nor an environment
# variable can select a policy. All other manifest entries must match exactly.
INCLUSIVE_ADVISORIES_SHA256 = '2b6d3359b9a19c4fd279d2a31079522c919e63fb9c9d17588130be5b2d75f5dc'
WITHDRAWN_ADVISORIES_SHA256 = 'b103aa8133dc113432f35342735a995dea51774dbc5b16ddfce74c544e8435de'
_DEADLINE_PAIR = (INCLUSIVE_ADVISORIES_SHA256, WITHDRAWN_ADVISORIES_SHA256)
# Withdraw explanations independently, without changing battery deadlines.
_NO_EXPLANATIONS = '96bf1460e9250da3b3a412c209df59ad7a547e7ce164180aa333f93eaea27180'
_CURRENT_COORDINATORS = (*_DEADLINE_PAIR, _NO_EXPLANATIONS)


# Earlier advice accepted individual flags without a combined result.
# Replay these only with the archived reader and its matching validator.
_INDIVIDUAL_READER = 'd16720376a9079fac9df38bf2d09a0a35ebccf0f7c6b5641d4eb7538c7f4b639'
_INDIVIDUAL_COORDINATORS = (
    'fa720bf808edc272fb8ffa5826ec35d44d6cb5567593075d015278a0e1c6fa4e',
    '409f7b559d57dbc2c2da171835205aa368a04e0c18517917c5fbaac240a242b8',
    '548ddfc4f8c4fea870a734694f282a23ff15b4d1cee468f2fe084bdd937455c0',
)


# The previous reader requires its original validator.
# Retained receipts still have to pass today's parent and replay checks.
_PRE_BINDING_FILES = {
    'state_contracts.py': '87657f26d19c37a665e79e7b8490d75047a83eaab4896c9dea5892e8d530cae9',
    'state_advice_originals.py': '625068d01a3c73b51436209e46dac9dbc1fd4c8b8884041eeedbe22af23e38fb',
}


# Both signed release forms use the same updated advice reader. The
# rollback form restores only the previous state validator. Never accept
# the old reader with the new validator or a change to another file.
_BINDING_CONTRACTS = (
    _PRE_BINDING_FILES['state_contracts.py'],
    'cc92604395f8dfa7000342c15bb684fdeaa379b4f32fb4516951fc85ec87b58c',
)


# Capability-aware receipts before case-insensitive entity conflict checks.
_EXACT_COORDINATORS = (
    'c80b79175d55ad7132dee69e3fadbd222b5a06cc7fb22f5e9a1837b9343042df',
    'cf687c8328a5a6559331c3c1158d11f6e6152de4ad4711f5c977b6e99abd6c62',
    'cb9781dfc23779924ec763eff77b663972280676366e956d86e281014f3f1fb1',
)
_EXACT_FILES = {
    'state_advice_originals.py': 'c381a69ada6ab2141f0dffdfa09ba3290b534496b5bc2c282fdba15704e6db86',
    'advice/policy.py': '084f3a44ff8d08c339e441f056fa01e8254629721644438638ec5232526c5e96',
}


# Before action capability evidence and the protected policy import.
_UNBOUND_READER = 'b8e9a1f46ce96ca1692695e286d8e6e3a1d1b1db12df13f6392cbbfa8e13b24d'
_UNBOUND_INCLUSIVE = '35183cb6b816df8cb67f1777dd7c94fc62b0efd73d1946849fcf0d02a8475d32'
_UNBOUND_WITHDRAWN = '0face0b8d5f727c37bcff320cd5f7246d6be132e3184cf3ca8a90de5c4612d15'
_UNBOUND_NO_EXPLANATIONS = '97703b8c05fa7402aba53921bdbb1a59a9ebe9faed845c1fdaefb970bc1c4c80'
_UNBOUND_COORDINATORS = (_UNBOUND_INCLUSIVE, _UNBOUND_WITHDRAWN, _UNBOUND_NO_EXPLANATIONS)


# Before configuration and sensor changes were explained in advice.
_PRIOR_READER = 'ffc8f972a4368ff55621a6566cff05cd0b67d4456c47bde685479f0e465bcaa4'
_PRIOR_INCLUSIVE_ADVISORIES_SHA256 = '2d7cb9c73c94e00de0aa97c18bafb90055e1ca185981d668b0bf03c1d4fd02fa'
_PRIOR_WITHDRAWN_ADVISORIES_SHA256 = '9607d524099f11f5d248c4bd601f0c8ff3dfbcacd17649f1776a6e98eede8cfb'
_PRIOR_DEADLINE_PAIR = (_PRIOR_INCLUSIVE_ADVISORIES_SHA256, _PRIOR_WITHDRAWN_ADVISORIES_SHA256)


# The installed event-only release evaluated advice with identical policy,
# forecast and recommendation modules. These two files gained support for
# outcome metadata and for recognizing that exact predecessor during replay.
# The last issue-hysteresis runtime selected the first storage product.
# Reproduce that behavior only when the entire original file set matches.
SCOPED_STORAGE_RUNTIME = {
    'advisories.py': '6ca3933cd68ed20c9eceba414c16c7942669fed06e438194182ae200e8f0c813',
    'state_advice_originals.py': 'be4789ae75568c5d7e3ea13a18317af6105d485f3f9dac8d5d5824de61081b9a',
}
FIRST_STORAGE_RUNTIME = {
    'advisories.py': '86451d72fe42527248651f012686d774bf1d6d0dfa8fea7b6c7503a2b8985b1d',
    'state_advice_originals.py': '3000422ad8da14573e4d2a6d863ac8b87936f5f450983fdfaf2aa290cd983e95',
}
PREVIOUS_ADVICE_RUNTIME = {
    'advisories.py': 'd20526cbb806b2aa468ee62ce38e4625855edb3bf3597c03d2367f977d02b194',
    'state_advice_originals.py': 'e7ee348af0bebf362a9d57a066fddaec57b4e3e43528a749970779c2ad0f4ef0',
}
EVENT_ONLY_ADVICE_RUNTIME = {
    'advisories.py': PREVIOUS_ADVICE_RUNTIME['advisories.py'],
    'state_advice_originals.py': '1e595c00624297685e640b70e0590d9c4f2e15534b4f297780029dd813f6e286',
    'state_contracts.py': 'a6a7d07d9ac82178dde2afc3351be41b8d543449143488e80182c5fc4ac554a1',
}


def runtime_manifest():
    from household_snapshot import _read
    root=Path(__file__).resolve().parent
    return {name:sha256(_read(root/name,262144)).hexdigest() for name in RUNTIME_FILES}


def _same_advice_runtime(original, state):
    from .state_outcome_checkpoint import STATUS

    current = runtime_manifest()
    if original == current:
        return True
    if current['state_contracts.py'] not in _BINDING_CONTRACTS:
        return False
    for contract in _BINDING_CONTRACTS:
        if original == {**current, 'state_contracts.py': contract}:
            return True
    previous = {**current, **_PRE_BINDING_FILES}
    # Historical readers never imported the protected equipment list.
    legacy = {k:v for k,v in previous.items() if k != 'advice/policy.py'}
    if current['advisories.py'] in _CURRENT_COORDINATORS:
        for peer in _CURRENT_COORDINATORS:
            if original == {**current, 'advisories.py': peer}:
                return True
        for peer in _INDIVIDUAL_COORDINATORS:
            for contract in _BINDING_CONTRACTS:
                if original == {**current, 'advisories.py': peer, 'state_contracts.py': contract,
                                'state_advice_originals.py': _INDIVIDUAL_READER}:
                    return True
            if original == {**previous, 'advisories.py': peer}:
                return True
        for peer in _EXACT_COORDINATORS:
            if original == {**previous, **_EXACT_FILES, 'advisories.py': peer}:
                return True
        for peer in _UNBOUND_COORDINATORS:
            if original == {**legacy, 'advisories.py': peer, 'state_advice_originals.py': _UNBOUND_READER}:
                return True
        for peer in _PRIOR_DEADLINE_PAIR:
            if original == {**legacy, 'advisories.py': peer, 'state_advice_originals.py': _PRIOR_READER}:
                return True
    if original in ({**legacy, **SCOPED_STORAGE_RUNTIME}, {**legacy, **PREVIOUS_ADVICE_RUNTIME}, {**legacy, **FIRST_STORAGE_RUNTIME}):
        return True
    return (STATUS not in state['component_status']
            and original == {**legacy, **EVENT_ONLY_ADVICE_RUNTIME})


def prepare_advice_original(state,*,policy_context,previous_state,candidate_scenarios=None,capability_registry=None,baseline_thermal_enabled=True,forecast_snapshot=None):
    validate_household_state(state,now=state['published_at'])
    if state['advisories'] is None or state['forecast'] is None:raise ValueError('issued advice and original forecast required')
    if state['previous_state_id']!=(None if previous_state is None else previous_state['state_id']):raise ValueError('original advisory predecessor differs')
    inputs=dict(policy_context=policy_context,previous_report=None if previous_state is None else previous_state['advisories'],
                candidate_scenarios=[] if candidate_scenarios is None else candidate_scenarios,
                capability_registry={} if capability_registry is None else capability_registry,baseline_thermal_enabled=baseline_thermal_enabled)
    body=dict(schema='earthship-household-advice-original/v2',state_id=state['state_id'],state_bytes_sha256=sha256(canonical(state)).hexdigest(),
              bundle_id=state['forecast']['bundle_id'],input_snapshot_id=state['forecast']['input_snapshot_id'],
              advisory_id=state['advisories']['advisory_id'],producer_revision=state['producer_revision'],inputs=inputs,
              runtime_manifest=runtime_manifest(),issued=False,automatic_actuation=False)
    if forecast_snapshot is not None:
        body.update(schema='earthship-household-advice-original/v3');inputs['forecast_snapshot']=forecast_snapshot
    value={**body,'evidence_id':identity(body)}
    replay_advice_original(value,state=state)
    return loads(canonical(value))


def replay_advice_original(value,*,state):
    validate_household_state(state,now=state['published_at'])
    if (not isinstance(value,dict) or set(value)!=FIELDS or value['schema'] not in ('earthship-household-advice-original/v2','earthship-household-advice-original/v3') or
        value['automatic_actuation'] is not False or value['issued'] is not False or len(canonical(value))>MAX_BYTES or
        identity({k:v for k,v in value.items() if k!='evidence_id'})!=value['evidence_id'] or
        not _same_advice_runtime(value['runtime_manifest'],state)):raise ValueError('original advice context/runtime differs')
    a=state['advisories'];b=state['forecast']
    if (a is None or b is None or value['state_id']!=state['state_id'] or value['state_bytes_sha256']!=sha256(canonical(state)).hexdigest() or
        value['producer_revision']!=state['producer_revision'] or value['bundle_id']!=b['bundle_id'] or
        value['input_snapshot_id']!=b['input_snapshot_id'] or value['advisory_id']!=a['advisory_id']):
        raise ValueError('original advisory state/bundle differs')
    inputs=value['inputs']
    expected={'policy_context','previous_report','candidate_scenarios','capability_registry','baseline_thermal_enabled'}
    if value['schema']=='earthship-household-advice-original/v3':expected|={'forecast_snapshot'}
    if not isinstance(inputs,dict) or set(inputs)!=expected:
        raise ValueError('closed advisory input context required')
    if value['schema']=='earthship-household-advice-original/v3':
        from .state_fields import restore_shared_snapshot
        original=inputs['forecast_snapshot'];restore_shared_snapshot(original)
        if original['snapshot_id']!=b['input_snapshot_id']:raise ValueError('original advisory forecast snapshot differs')
    if not isinstance(inputs['capability_registry'],dict) or len(inputs['capability_registry'])>256:
        raise ValueError('bounded original advisory capabilities required')
    policy=replay_effective_advice_policy(inputs['policy_context'])
    if clock(inputs['policy_context']['read_at'])>clock(a['evaluated_at']):raise ValueError('policy context was not available for original advice')
    # Select historical behavior only after the exact runtime and all
    # original inputs have been checked. New publications use current rules.
    legacy = value['runtime_manifest']['advisories.py'] == PREVIOUS_ADVICE_RUNTIME['advisories.py']
    previous_selection = value['runtime_manifest']['advisories.py'] == FIRST_STORAGE_RUNTIME['advisories.py']
    previous_scenarios = value['runtime_manifest']['advisories.py'] == SCOPED_STORAGE_RUNTIME['advisories.py']
    coordinator = value['runtime_manifest']['advisories.py']
    inclusive_age = coordinator in (_INDIVIDUAL_COORDINATORS[0], _INDIVIDUAL_COORDINATORS[2],
                                    _EXACT_COORDINATORS[0], _EXACT_COORDINATORS[2], _NO_EXPLANATIONS, INCLUSIVE_ADVISORIES_SHA256, _PRIOR_INCLUSIVE_ADVISORIES_SHA256,
                                    _UNBOUND_INCLUSIVE, _UNBOUND_NO_EXPLANATIONS)
    report=coordinate_advice(_explain_thermal=coordinator in (*_DEADLINE_PAIR, *_INDIVIDUAL_COORDINATORS[:2], *_EXACT_COORDINATORS[:2], _UNBOUND_INCLUSIVE, _UNBOUND_WITHDRAWN),
        _replay_individual_effects=coordinator in _INDIVIDUAL_COORDINATORS,
        _replay_exact_names=coordinator in _EXACT_COORDINATORS,
        _replay_unbound=coordinator in (*_UNBOUND_COORDINATORS, *_PRIOR_DEADLINE_PAIR),
        _inclusive_age=inclusive_age,_replay_v1=legacy,_replay_v2=previous_selection,_replay_v3=previous_scenarios,snapshot=state['snapshot'],forecast_bundle=b,policy=policy,
        candidate_scenarios=inputs['candidate_scenarios'],capability_registry=inputs['capability_registry'],
        previous_report=inputs['previous_report'],now=a['evaluated_at'],baseline_thermal_enabled=inputs['baseline_thermal_enabled'],forecast_snapshot=inputs.get('forecast_snapshot'))
    if canonical(report)!=canonical(a):raise ValueError('original advisory replay differs')
    return report


def read_advice_original(store,state_id):
    if not isinstance(state_id,str) or not DIGEST.fullmatch(state_id):raise ValueError('original state identity required')
    root=Path(store)
    state=loads(_private_file(root/'objects'/(state_id+'.json'),MAX_STATE_BYTES)[0])
    value=loads(_private_file(root/'advice-originals'/(state_id+'.json'),MAX_BYTES)[0])
    if state['state_id']!=state_id:raise ValueError('original archived state differs')
    return value,replay_advice_original(value,state=state)


def advice_confirmation(value,*,state):
    """Deterministic readback marker. Caller must verify the actual root first.

    root_published_at is copied, not a newly asserted observation/freshness clock.
    The prepared capsule alone is never evidence of delivery.
    """
    body=dict(schema='earthship-confirmed-shared-advice/v1',issued=True,state_id=state['state_id'],
              state_bytes_sha256=sha256(canonical(state)).hexdigest(),advisory_id=state['advisories']['advisory_id'],
              evidence_id=value['evidence_id'],root_published_at=state['published_at'],
              root_readback_verified=True,automatic_actuation=False)
    return {**body,'confirmation_id':identity(body)}


def read_confirmed_advice(store,state_id):
    value,report=read_advice_original(store,state_id)
    root=Path(store);state=loads(_private_file(root/'objects'/(state_id+'.json'),MAX_STATE_BYTES)[0])
    expected=advice_confirmation(value,state=state)
    marker=loads(_private_file(root/'advice-originals'/(expected['confirmation_id']+'.json'),4096)[0])
    if canonical(marker)!=canonical(expected):raise ValueError('actual advice readback confirmation differs')
    return marker,report
