"""Conditional scenarios through the original common weather/thermal owners.

Inline, bounded original inputs allow cold replay without a current observation,
weather calculation, model selection or fit. This context grants no serving,
retention, publication, physical-effect or equipment authority.
"""
import base64
from copy import deepcopy
from math import isfinite
from .contracts import canonical, identity, instant
from .native_scenarios import (
    _runtime, _fitted_dependencies, _forcings, _temperature, _forcing_rule,
    geometry_positions,
)

SCHEMA = 'earthship-original-common-thermal-scenario-context/v1'
MAX_BYTES = 64 * 1024**2
FIELDS = {'schema', 'preparation', 'thermal_inputs', 'source_buffers',
          'weather_inputs', 'context_sha256'}
_SEAL = object()


class CommonNativeContext:
    __slots__ = ('_content', '_seal')

    def __init__(self, *args, **kwargs):
        raise TypeError('prepare a verified original common thermal context')

    def __setattr__(self, name, value):
        raise AttributeError('original common thermal context is immutable')

    def to_dict(self):
        if getattr(self, '_seal', None) is not _SEAL:
            raise ValueError('verified original common thermal context required')
        from household.codec import loads
        return loads(self._content)

    # Reuse the existing geometry and fitted-dependency owners verbatim.
    def _native_view(self):
        from types import SimpleNamespace
        capture = self.to_dict()['preparation']['capture']
        return SimpleNamespace(to_dict=lambda:dict(capture=capture,
            runtime=capture['candidate']['runtime']))


def prepare_common_context(*, preparation, thermal_inputs, weather_inputs,
                           guard=lambda: None):
    from household.thermal_inputs import FrozenThermalInputs, validate_thermal_preparation
    from household.cycle_weather import FrozenWeatherInputs
    from household.common_thermal_weather import CAPTURE_SCHEMA
    if type(thermal_inputs) is not FrozenThermalInputs or type(weather_inputs) is not FrozenWeatherInputs:
        raise ValueError('same original frozen thermal and weather inputs required')
    preparation = deepcopy(preparation)
    guard()
    validate_thermal_preparation(preparation, thermal_inputs, weather=weather_inputs)
    capture = preparation['capture']
    if capture['schema'] != CAPTURE_SCHEMA:
        raise ValueError('original common thermal capture required')
    _runtime(capture['candidate']['runtime'], guard)
    value = dict(schema=SCHEMA, preparation=deepcopy(preparation),
        thermal_inputs=thermal_inputs.to_dict(), weather_inputs=weather_inputs.to_dict(),
        source_buffers=[[path,base64.b64encode(raw).decode('ascii')]
                        for path,raw in thermal_inputs.source_buffers])
    value['context_sha256'] = identity(value)
    encoded = canonical(value)
    if len(encoded) > MAX_BYTES:
        raise ValueError('bounded original common thermal context required')
    context = object.__new__(CommonNativeContext)
    object.__setattr__(context, '_content', encoded)
    object.__setattr__(context, '_seal', _SEAL)
    guard()
    return context


def restore_common_context(value, *, guard=lambda: None):
    from household.thermal_inputs import FrozenThermalInputs, MAX_BYTES as THERMAL_MAX
    from household.cycle_weather import FrozenWeatherInputs
    if (not isinstance(value, dict) or set(value) != FIELDS or value['schema'] != SCHEMA
            or len(canonical(value)) > MAX_BYTES
            or value['context_sha256'] != identity({k:v for k,v in value.items() if k != 'context_sha256'})):
        raise ValueError('closed bounded original common thermal context required')
    rows = value['source_buffers']
    sources = value['thermal_inputs'].get('native_sources')
    if (not isinstance(rows, list) or not isinstance(sources, dict)
            or len(rows) != len(sources) or len(rows) > 4096):
        raise ValueError('complete original thermal source inventory required')
    buffers = []; total = 0; paths = set()
    for row in rows:
        guard()
        if (not isinstance(row,list) or len(row) != 2 or not isinstance(row[0],str)
                or row[0] not in sources or row[0] in paths or not isinstance(row[1],str)
                or len(row[1]) > (THERMAL_MAX+2)//3*4):
            raise ValueError('bounded unique original thermal source required')
        try: raw = base64.b64decode(row[1], validate=True)
        except (ValueError, UnicodeError) as error:
            raise ValueError('literal original thermal source encoding required') from error
        total += len(raw)
        if len(raw) > THERMAL_MAX or total > 24000000:
            raise ValueError('original thermal source byte budget exceeded')
        paths.add(row[0]); buffers.append((row[0],raw))
    thermal = FrozenThermalInputs(canonical(value['thermal_inputs']),tuple(buffers))
    weather = FrozenWeatherInputs(canonical(value['weather_inputs']))
    context = prepare_common_context(preparation=value['preparation'],
        thermal_inputs=thermal, weather_inputs=weather, guard=guard)
    if canonical(context.to_dict()) != canonical(value):
        raise ValueError('original common thermal context differs')
    return context


def project_common_scenario(scenario, context, *, positions, independent_replay=False,
                            guard=lambda: None):
    from .scenarios import validate_scenario
    from household.common_thermal_weather import conditioned_forcings
    from native_thermal_artifact import fit_profile
    if type(context) is not CommonNativeContext:
        raise ValueError('verified original common thermal context required')
    if type(independent_replay) is not bool:
        raise ValueError('explicit independent replay mode required')
    value = context.to_dict(); capture = value['preparation']['capture']
    v = validate_scenario(scenario); original = capture['inputs']['forecast']; base = v['original_forecast']
    keys = ('at','tempF','radiationWm2','windMph','weatherCode')
    if (v['origin'] != capture['issued_at'] or not 1 <= v['horizon_hours'] <= original['horizon_hours']
            or base['snapshot_sha256'] != original['snapshot_sha256'] or base['site'] != original['site']
            or len(base['rows']) > len(original['rows'])
            or canonical([{k:r[k] for k in keys} for r in base['rows']]) != canonical(original['rows'][:len(base['rows'])])):
        raise ValueError('same original common thermal weather and origin required')
    native = context._native_view(); _fitted_dependencies(native, guard)
    geometry, expected = geometry_positions(native)
    if canonical(positions) != canonical(expected[:v['horizon_hours']*12]):
        raise ValueError('scenario must retain exact original common thermal geometry')
    output = capture['output']; initial = output['initial']; actions = output['origin_actions']
    central = v['recipe']['name'] == 'central'
    if independent_replay and not central:
        raise ValueError('independent baseline replay requires the central scenario')
    issue = instant(v['origin'])
    profile = fit_profile(capture['candidate']['fit'])
    baseline_reused = central and not independent_replay
    if baseline_reused:
        # Normal consumers read the common owner's identified result. Explicit
        # audit replay below is separate from operational forecast acquisition.
        trajectory = deepcopy(output['trajectory'][:v['horizon_hours']])
    else:
        raw = _forcings(v['rows'],issue,v['horizon_hours'],actions)
        # The original parent remains literal. A hypothetical prefix is an input
        # to the same interpolation kernel, never a relabeled production receipt.
        prefix = deepcopy(capture['weather_parent']['prefix'])
        times = [instant(r['at']) for r in v['rows']]
        for point in prefix['points']:
            at = instant(point['at'])
            if at > raw[-1].at and at > times[-1]:
                continue
            delta = _temperature(v['rows'],times,at)-_temperature(base['rows'],times,at)
            point['value_f'] += delta
        forcing = conditioned_forcings(raw,prefix,issue=issue,initial_outdoor_f=initial['outdoor_f'])
        if any(not isfinite(r.outdoor_f) or not -40 <= r.outdoor_f <= 140 for r in forcing):
            raise ValueError('constructed common temperature outside physical domain')
        model = profile['model'](tuple(capture['candidate']['fit']['coefficients']),
            geometry=geometry,expected_series_sha256=geometry.sha256)
        rolled = model.rollout(origin_at=issue,air_f=initial['air_f'],mass_f=initial['mass_f'],
            forcings=forcing,guard=guard)
        trajectory = [dict(at=r.at.isoformat(),air_f=s[0],mass_f=s[1])
            for i,(r,s) in enumerate(zip(forcing,rolled.states),1) if i%12 == 0]
    parity = None
    if independent_replay:
        parity = max(abs(row[key]-saved[key]) for row,saved in zip(trajectory,output['trajectory'])
                     for key in ('air_f','mass_f'))
        if parity > 1e-9:
            raise ValueError('central common scenario differs from original thermal trajectory')
    _fitted_dependencies(native,guard)
    return dict(status='unqualified_native_model_sensitivity',reason=None,
        indoor_air_f=trajectory[-1]['air_f'],north_wall_f=trajectory[-1]['mass_f'],
        trajectory=trajectory,initial=initial,origin_actions=actions,
        model_sha256=capture['candidate']['artifact_sha256'],model_rule=profile['rule'],
        model_runtime_sha256=capture['candidate']['runtime_sha256'],forcing_rule=_forcing_rule(),
        conditioning_rule='common_selected_temperature_points_with_constructed_deltas/v1',
        original_capture_sha256=capture['capture_sha256'],native_geometry_sha256=geometry.sha256,
        common_weather_parent_id=capture['weather_parent']['parent_id'],central_parity_max_abs_f=parity,
        baseline_reused=baseline_reused,independent_replay_performed=independent_replay,
        radiation_input_scope='unchanged original scalar ending-hour horizontal means',
        weather_conditioning='original common selected points with declared hypothetical deltas',
        physical_calibration_qualified=False,probability_claim=False,automatic_actuation=False)
