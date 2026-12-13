"""Derived common-cycle weather parent and original thermal-kernel orchestration.

This is not an already-published preissue thermal context. Original selected
weather kernels compute the parent after issue; original admitted thermal model
classes consume those points once. Fitted/runtime files remain unchanged.
"""
from bisect import bisect_left
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from .codec import canonical, loads, identity
from .state_fields import clock

PARENT_SCHEMA = 'earthship-common-thermal-weather-parent/v1'
CAPTURE_SCHEMA = 'earthship-common-thermal-origin/v1'
PARENT_FIELDS = set('schema thermal_inputs_id prefix provider production numerical_policy runtime_manifest solar_policy automatic_actuation parent_id'.split())
PREFIX_FIELDS = set('schema inputs_id input_snapshot_id source_receipt_sha256 provider_sha256 origin computed_at inputs_available_by valid_until points issued automatic_actuation prefix_id'.split())
POINT_FIELDS = set('at profile value_f source_sha256 model_sha256 admission_sha256 reason'.split())


def make_parent(cycle, weather, thermal):
    from .cycle_weather import CycleWeather
    from .phased_weather import _slice
    if type(cycle) is not CycleWeather:
        raise ValueError('genuine common weather owner required')
    prefix = cycle.prepare_near_term_inputs(weather)
    session = cycle._phased_inputs
    session._check()
    body = session._stages[0]
    if body['provider_snapshot_sha256'] == session.provider.to_dict()['provider_snapshot_sha256']:
        provider = session.provider.to_dict()
    else:
        keys = list(dict.fromkeys(key for _, _, key in session._near))
        provider = _slice(session.provider, [session._representatives[key] for key in keys], 'near_thermal_brackets').to_dict()
    parent = dict(schema=PARENT_SCHEMA, thermal_inputs_id=thermal.to_dict()['inputs_id'],
        prefix=prefix, provider=provider, production=body, numerical_policy=cycle.owner.policy,
        runtime_manifest=session.value['authority']['runtime_manifest'],
        solar_policy='unchanged_native_ending_hour_horizontal_mean', automatic_actuation=False)
    parent['parent_id'] = identity(parent)
    validate_parent(parent, thermal, weather)
    session._check()
    return loads(canonical(parent))


def validate_parent(parent, thermal, weather):
    """Check original membership and projections without numerical inference."""
    try:
        return _validate_parent(parent, thermal, weather)
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        raise ValueError('malformed common thermal weather parent') from error


def _validate_parent(parent, thermal, weather):
    from .cycle_weather import FrozenWeatherInputs, _frozen_provider
    from .thermal_inputs import FrozenThermalInputs
    from .phased_weather import _profiles, _slice
    from weather_learning.contracts import finite
    if (type(thermal) is not FrozenThermalInputs or type(weather) is not FrozenWeatherInputs or
            not isinstance(parent, dict) or set(parent) != PARENT_FIELDS or parent['schema'] != PARENT_SCHEMA or
            len(canonical(parent)) > 6*1024**2 or parent['automatic_actuation'] is not False or
            parent['parent_id'] != identity({k:v for k,v in parent.items() if k != 'parent_id'}) or
            parent['solar_policy'] != 'unchanged_native_ending_hour_horizontal_mean'):
        raise ValueError('closed bounded derived thermal weather parent required')
    data = thermal.to_dict(); frozen = weather.to_dict(); prefix = parent['prefix']; origin = clock(data['issue'])
    if (parent['thermal_inputs_id'] != data['inputs_id'] or data['inputs']['forecast'] != frozen['native_forecast'] or
            parent['runtime_manifest'] != frozen['authority']['runtime_manifest'] or
            not isinstance(prefix, dict) or set(prefix) != PREFIX_FIELDS or
            prefix['schema'] != 'earthship-common-weather-temperature-prefix/v1' or
            prefix['prefix_id'] != identity({k:v for k,v in prefix.items() if k != 'prefix_id'}) or
            prefix['issued'] is not False or prefix['automatic_actuation'] is not False or
            any(prefix[k] != frozen[k] for k in ('inputs_id', 'input_snapshot_id', 'source_receipt_sha256', 'inputs_available_by')) or
            any(prefix[k] != data[k] for k in ('input_snapshot_id', 'source_receipt_sha256')) or
            clock(prefix['origin']) != origin or
            not origin <= clock(prefix['computed_at']) < origin+timedelta(seconds=85) or
            not clock(prefix['computed_at']) < clock(prefix['valid_until']) <= origin+timedelta(minutes=15)):
        raise ValueError('same common inputs and actual postissue weather clock required')
    context = frozen['origin_contexts'].get('temperature')
    if context is not None and context['sensor_epoch'] != data['model_original']['candidate']['fit']['sensor_epochs']['outdoor']:
        raise ValueError('common outdoor sensor epoch differs')
    full = _frozen_provider(frozen).to_dict()
    if prefix['provider_sha256'] != full['provider_snapshot_sha256']:
        raise ValueError('original full weather provider required')
    profiles = [(p,b) for p,b,status in _profiles(full) if status == 'AVAILABLE']
    if not profiles:
        raise ValueError('selected weather profile unavailable for thermal conditioning')
    preferred = 'nearTerm' if any(p == 'nearTerm' for p,_ in profiles) else 'extended'
    body = next(b for p,b in profiles if p == preferred)
    end = origin+timedelta(hours=24); ceil = end.replace(minute=0, second=0, microsecond=0)
    if ceil < end: ceil += timedelta(hours=1)
    expected = [h['at'] for h in body['hours'] if origin < clock(h['at']) <= ceil]
    points = prefix['points']
    if (not isinstance(points, list) or not 24 <= len(points) <= 25 or
            [p['at'] for p in points] != expected or not origin < clock(points[0]['at']) <= origin+timedelta(hours=1) or clock(points[-1]['at']) < end or
            any(clock(b['at'])-clock(a['at']) != timedelta(hours=1) for a,b in zip(points, points[1:]))):
        raise ValueError('complete common thermal interpolation brackets required')
    product = parent['production']; provider = parent['provider']
    original_provider = _frozen_provider(frozen)
    sliced_provider = _slice(original_provider, [(preferred,h) for h in body['hours'] if h['at'] in expected], 'near_thermal_brackets').to_dict()
    if canonical(provider) not in (canonical(full), canonical(sliced_provider)):
        raise ValueError('exact derived evaluation of the original selected profile required')
    for obj, key in ((product, 'issue_sha256'), (provider, 'provider_snapshot_sha256')):
        if obj[key] != identity({k:v for k,v in obj.items() if k != key}):
            raise ValueError('identified original weather calculation required')
    if (product['provider_snapshot_sha256'] != provider['provider_snapshot_sha256'] or
            clock(product['decision_at']) != origin or clock(provider['decision_at']) != origin or
            any(product[k] is not False for k in ('issued','automatic_actuation','local_coverage_qualified','probability_claim')) or
            {k:v for k,v in product['origin_contexts'].items() if k != 'wind'} != frozen['origin_contexts'] or
            any(frozen['source_originals'].get(pin) != source for pin,source in product['source_originals'].items()) or
            {(pin, admission['admission_sha256']) for pin,admission in product['admissions'].items()} !=
                {(m['bundle_sha256'],m['admission_sha256']) for m in frozen['authority']['models']} or
            set(product['model_originals']) != set(product['admissions'])):
        raise ValueError('original selected weather calculation membership required')
    from weather_learning.probabilistic import _policy
    policy = _policy(parent['numerical_policy'])
    for pin, model in product['model_originals'].items():
        admission = product['admissions'][pin]
        if (model['bundle_sha256'] != pin or identity({k:v for k,v in model.items() if k != 'bundle_sha256'}) != pin or
                admission['admission_sha256'] != identity({k:v for k,v in admission.items() if k != 'admission_sha256'}) or
                admission['training_policy_sha256'] != policy['policy_sha256'] or model['policy_sha256'] != policy['policy_sha256']):
            raise ValueError('original weather model and admission identities required')
    rows = {(r['profile'],r['kind'],clock(r['at'])):r for r in product['rows']}
    if len(rows) != len(product['rows']) or len(rows) > 1344:
        raise ValueError('bounded unique original weather rows required')
    for point in points:
        row = rows[preferred, 'temperature', clock(point['at'])]; prediction = row['prediction']
        value = row['raw_presentation_value'] if prediction is None else prediction['point_estimate']*9/5+32
        if (set(point) != POINT_FIELDS or point['profile'] != preferred or not finite(point['value_f']) or
                not -40 <= point['value_f'] <= 140 or point['value_f'] != value or
                point['source_sha256'] != body['source']['snapshot_sha256'] or point['source_sha256'] != row['source_sha256'] or
                point['reason'] != row['reason'] or
                point['model_sha256'] != (None if prediction is None else prediction['model_sha256']) or
                point['admission_sha256'] != (None if prediction is None else prediction['admission_sha256'])):
            raise ValueError('exact common selected temperature projection required')
        if prediction is not None and clock(prefix['valid_until']) > clock(product['admissions'][prediction['bundle_sha256']]['valid_until']):
            raise ValueError('original weather admission expiry required')
    return parent


def replay_parent(parent, thermal, weather, *, guard):
    """Independent original weather inference, preserving the recorded clocks."""
    validate_parent(parent, thermal, weather)
    from .cycle_weather import cycle_weather_runtime
    from weather_learning.provider import ProviderSnapshot
    from weather_learning.production_training import ProductionBundle
    from weather_learning.probabilistic_issue import OriginContext
    from weather_learning.production_forecast import prepare_production_forecast
    if parent['runtime_manifest'] != cycle_weather_runtime():
        raise ValueError('original common weather execution runtime required')
    def restore(cls, body):
        obj = object.__new__(cls); object.__setattr__(obj, '_raw', canonical(body)); return obj
    body = parent['production']; allowed = {canonical(a) for a in body['admissions'].values()}
    actual = prepare_production_forecast(provider=restore(ProviderSnapshot, parent['provider']),
        read_source=lambda pin: loads(canonical(body['source_originals'][pin])),
        contexts={k:restore(OriginContext,c) for k,c in body['origin_contexts'].items()},
        models=[(restore(ProductionBundle,b),body['admissions'][pin]) for pin,b in body['model_originals'].items()],
        policy=parent['numerical_policy'], authorize=lambda admission:canonical(admission) in allowed, guard=guard)
    if actual.to_dict() != body:
        raise ValueError('original common weather numerical replay differs')
    guard(); return True


def conditioned_forcings(forcings, prefix, *, issue, initial_outdoor_f):
    """Same point interpolation as production v2; solar/action fields untouched."""
    times = [clock(p['at']) for p in prefix['points']]; values = [p['value_f'] for p in prefix['points']]
    result = []
    for row in forcings:
        i = bisect_left(times, row.at)
        if i == 0:
            value = initial_outdoor_f+(row.at-issue)/(times[0]-issue)*(values[0]-initial_outdoor_f)
        elif i < len(times):
            value = values[i-1]+(row.at-times[i-1])/(times[i]-times[i-1])*(values[i]-values[i-1])
        else: raise ValueError('common weather horizon does not cover thermal forcing')
        result.append(replace(row, outdoor_f=value))
    return tuple(result)


def build_capture(model, thermal, weather, parent, *, published, guard):
    """Original serving/source/geometry gates, one unchanged model rollout."""
    import native_thermal_forecast as native
    from .thermal_inputs import _geometry
    from astro_geometry_series import NativeGeometrySeries
    from native_thermal_artifact import fit_profile
    validate_parent(parent, thermal, weather); data = thermal.to_dict()
    issue = clock(data['issue']); available = clock(data['inputs_available_by'])
    guard()
    candidate = native._serving_candidate(model.candidate, model.runtime, model.candidate['artifact_sha256'], issue, guard, model)
    geometry = _geometry(data); inputs = data['inputs']
    if (not available <= issue <= clock(parent['prefix']['computed_at']) <= published < issue+timedelta(seconds=85) or
            type(geometry) is not NativeGeometrySeries or clock(inputs['origin_temperatures']['assessed_at']) > available):
        raise ValueError('causal original common thermal calculation required')
    phases, initial = native._temperatures(inputs['origin_temperatures'], inputs['current'], issued_at=issue, published_at=published, version=2)
    if phases != candidate['fit']['sensor_epochs']:
        raise ValueError('original thermal sensor phases differ')
    profile = fit_profile(candidate['fit'])
    actions = native._origin_actions(inputs['action_snapshot'], issue, allow_removed=profile['joint'], weather_only=profile.get('weather_only',False))
    raw = native._forecast_forcing(inputs['forecast'], issue, available, actions)
    packet = geometry.to_dict(); descriptor = geometry.descriptor()
    if clock(descriptor['available_at']) > available or packet['request']['instants'] != [r.at.isoformat() for r in raw]:
        raise ValueError('original available thermal geometry grid required')
    ref = candidate['originals']['geometry']; original, training = native._read(Path(ref['path']), native.LIMITS['geometry'])
    if (sha256(original).hexdigest() != ref['sha256'] or packet['native_runtime'] != training['native_runtime'] or
            descriptor['site'] != training['caches'][0]['source']['site'] or descriptor['timezone'] != training['request']['timezone']):
        raise ValueError('original fitted thermal geometry differs')
    originals = None
    if data['source_profile'] == 'segmented-v1':
        def observe(paths):
            nonlocal originals
            originals = native._source_fingerprints(paths, check_budget=guard)
        binding = native._segmented_helpers(candidate['runtime'])[0].build_segmented_native_origin_binding(
            inputs['origin_temperatures'], source_paths=inputs['native_source_paths'], issue_at=issue, check_budget=guard, observe_files=observe)
    else:
        binding = native.build_binding(inputs['origin_temperatures'], source_paths=inputs['native_source_paths'], issue_at=issue, check_budget=guard)
    forcing = conditioned_forcings(raw, parent['prefix'], issue=issue, initial_outdoor_f=initial['outdoor'])
    numerical = profile['model'](tuple(candidate['fit']['coefficients']), geometry=geometry, expected_series_sha256=geometry.sha256)
    rolled = numerical.rollout(origin_at=issue, air_f=initial['air'], mass_f=initial['mass'], forcings=forcing, guard=guard)
    trajectory = [dict(at=row.at.isoformat(), air_f=state[0], mass_f=state[1])
        for i,(row,state) in enumerate(zip(forcing, rolled.states),1) if i%12 == 0]
    output = dict(schema=native.NUMERIC_SCHEMA, status='provisional', generated_at=data['issue'],
        artifact_sha256=candidate['artifact_sha256'], runtime_sha256=candidate['runtime_sha256'], model_rule=profile['rule'],
        geometry_series_sha256=geometry.sha256, horizon_hours=inputs['forecast']['horizon_hours'],
        initial=dict(air_f=initial['air'],mass_f=initial['mass'],outdoor_f=initial['outdoor']), origin_actions=actions,
        trajectory=trajectory, confidence='low', prediction_intervals=None, advice=[], graduated=False, automatic_actuation=False)
    native.legacy._validate_report(data['monitoring_report'], candidate['artifact_sha256'], available)
    value = dict(schema=CAPTURE_SCHEMA, issued_at=data['issue'], inputs_available_at=data['inputs_available_by'],
        published_at=published.isoformat(), candidate=candidate, inputs=inputs, native_origin_binding=binding,
        geometry=packet, geometry_series_sha256=geometry.sha256, output=output, monitoring_report=data['monitoring_report'], weather_parent=parent)
    value['capture_sha256'] = identity(value)
    if len(canonical(value)) > native.MAX_CAPTURE_BYTES:
        raise ValueError('bounded common thermal capture required')
    if originals is not None:
        native.verify_origin_source_snapshot(originals, check_budget=guard); native._segmented_helpers(candidate['runtime'])
    guard(); return loads(canonical(value))
