"""Validated WeatherNext originals. No live selection, publication or fitting."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from hashlib import sha256
from .codec import canonical, loads, identity
from .state_fields import clock as instant
from weather_learning.production_worker import GATES
from weather_learning.selected_publication import load_selected_publication_forecast

FROZEN_SCHEMA='earthship-frozen-cycle-weather-inputs/v1'
FROZEN_SCHEMA_V2='earthship-frozen-cycle-weather-inputs/v2'
FROZEN_FIELDS=set('schema inputs_id native_forecast provider source_originals origin_contexts inputs_available_by input_snapshot_id source_receipt_sha256 captured_at authority automatic_actuation'.split())
FROZEN_FIELDS_V2=FROZEN_FIELDS|{'astro_source'}
FROZEN_MAX_BYTES=16*1024**2  # Existing private weather-original bound.
_ORIGINAL_PROJECTIONS=ContextVar('household_literal_weather_projections',default=None)


@contextmanager
def retained_weather_projections():
    """Scope pure projections of literal originals, never live file admission.

    Every caller still owns its original reads, clocks, runtime and source
    checks. Up to three projection kinds for each of the current, prior and
    reused backbone origins share the existing 16-MiB bound. Only
    fully validated results enter; callers receive separate decoded objects.
    """
    if _ORIGINAL_PROJECTIONS.get() is not None:
        yield
        return
    token=_ORIGINAL_PROJECTIONS.set({})
    try:yield
    finally:_ORIGINAL_PROJECTIONS.reset(token)


def _projection_key(kind,raw):
    if kind not in ('provider','extended_context','thermal_forcing'):raise ValueError('original projection kind required')
    return kind,sha256(raw).digest()


def _read_projection(kind,raw):
    cache=_ORIGINAL_PROJECTIONS.get()
    return None if cache is None else cache.get(_projection_key(kind,raw))


def _remember_projection(kind,key_raw,encoded):
    cache=_ORIGINAL_PROJECTIONS.get()
    if cache is not None and len(cache)<9 and sum(map(len,cache.values()))+len(encoded)<=FROZEN_MAX_BYTES:
        cache[_projection_key(kind,key_raw)]=encoded


def restore_origin_contexts(bodies):
    from weather_learning.probabilistic_issue import temperature_context
    if not isinstance(bodies,dict) or not set(bodies)<={'temperature'}:raise ValueError('explicit optional frozen temperature context required')
    result={}
    for kind,body in bodies.items():
        if not isinstance(body,dict) or set(body)!=set('kind sampled_at acquired_at sensor_epoch original context_sha256'.split()) or body['kind']!=kind:
            raise ValueError('closed original temperature context required')
        restored=temperature_context(body['original'],sampled_at=instant(body['sampled_at']),
            acquired_at=instant(body['acquired_at']),sensor_epoch=body['sensor_epoch'])
        if restored.to_dict()!=body:raise ValueError('frozen temperature context differs')
        result[kind]=restored
    return result


def frozen_provider(value):
    try:
        key=canonical(value);encoded=_read_projection('provider',key)
        if encoded is not None:
            from weather_learning.provider import ProviderSnapshot
            provider=object.__new__(ProviderSnapshot);object.__setattr__(provider,'_raw',encoded)
            return provider
        provider=_rederive_frozen_provider(value)
        _remember_projection('provider',key,provider._raw)
        return provider
    except (KeyError,TypeError,AttributeError) as error:
        raise ValueError('malformed frozen weather source contract') from error


def _rederive_frozen_provider(value):
    """Rederive only the captured originals, with no archive or latest pointer."""
    from weather_learning.provider import publication_sources
    # load_selected_publication_forecast validates the complete numerical
    # source before opening either profile. Do not reconstruct that same
    # native snapshot again here or in FrozenWeatherInputs.__post_init__.
    native=value['native_forecast']
    body=value['provider'];sources=value['source_originals']
    if not isinstance(body,dict) or identity({k:v for k,v in body.items() if k!='provider_snapshot_sha256'})!=body.get('provider_snapshot_sha256'):
        raise ValueError('identified frozen weather provider required')
    from weather_learning.provider import ProviderSnapshot
    provider=object.__new__(ProviderSnapshot);object.__setattr__(provider,'_raw',canonical(body))
    if not isinstance(sources,dict) or len(sources)>2 or set(sources)!={s['snapshot_sha256'] for s in publication_sources(provider)}:
        raise ValueError('complete frozen publication originals required')
    for pin,source in sources.items():
        if (not isinstance(source,dict) or source.get('snapshot_sha256')!=pin or
                identity({k:v for k,v in source.items() if k!='snapshot_sha256'})!=pin):
            raise ValueError('original frozen source identity differs')
    class FrozenArchive:
        def eligible_snapshot(self,known,target_end,*,required_variables):
            if known!=instant(native['available_by']):raise ValueError('original weather selection cutoff required')
            selected=body['source']
            if selected is not None:return loads(canonical(sources[selected['snapshot_sha256']]))
            reason=body['extended_reason']
            if reason=='ARCHIVE_UNAVAILABLE':raise OSError('captured archive unavailability')
            if reason=='INVALID_SOURCE':raise ValueError('captured source invalidity')
            if reason!='NO_ELIGIBLE_SOURCE':raise ValueError('unknown original weather unavailability')
            return None
    from .weather_astro import restore_astro_source
    astro=None if value['schema']==FROZEN_SCHEMA else restore_astro_source(value['astro_source'],native_forecast=native)
    rebuilt=load_selected_publication_forecast(FrozenArchive(),native_forecast=native,astro_source=astro)
    if rebuilt.to_dict()!=body:raise ValueError('frozen provider differs from original sources')
    return rebuilt


@dataclass(frozen=True)
class FrozenWeatherInputs:
    content:bytes

    def __post_init__(self):
        if not isinstance(self.content,bytes) or not 1<=len(self.content)<=FROZEN_MAX_BYTES:raise ValueError('bounded frozen weather inputs required')
        value=loads(self.content)
        shapes={FROZEN_SCHEMA:FROZEN_FIELDS,FROZEN_SCHEMA_V2:FROZEN_FIELDS_V2}
        if (not isinstance(value,dict) or not isinstance(value.get('schema'),str) or set(value)!=shapes.get(value['schema']) or
                value['automatic_actuation'] is not False or canonical(value)!=self.content or
                identity({k:v for k,v in value.items() if k!='inputs_id'})!=value['inputs_id']):
            raise ValueError('closed original frozen weather inputs required')
        from .state_fields import DIGEST
        if any(not isinstance(value[k],str) or not DIGEST.fullmatch(value[k]) for k in ('input_snapshot_id','source_receipt_sha256','inputs_id')):
            raise ValueError('original frozen input dependencies required')
        # One full source validation per distinct canonical input. Only the
        # same already validated provider can be reused within this attempt.
        frozen_provider(value)
        native=value['native_forecast']
        known=instant(native['available_by']);origin=instant(native['origin'])
        captured=instant(value['captured_at']);available=instant(value['inputs_available_by'])
        if not known<=available<=captured<=origin:raise ValueError('weather inputs must be frozen before issue')
        for context in restore_origin_contexts(value['origin_contexts']).values():
            if instant(context.to_dict()['acquired_at'])>available:raise ValueError('context unavailable at frozen cutoff')
            context.quality_at(origin)
        authority=value['authority']
        if (not isinstance(authority,dict) or set(authority)!=set('configuration_sha256s gate_sha256s selected_profile_sha256 models runtime_manifest'.split()) or
                not isinstance(authority['models'],list) or not 1<=len(authority['models'])<=12):
            raise ValueError('captured selected weather authority required')
        if not isinstance(authority['selected_profile_sha256'],str) or not DIGEST.fullmatch(authority['selected_profile_sha256']):
            raise ValueError('original selected weather profile identity required')
        for model in authority['models']:
            if (not isinstance(model,dict) or set(model)!={'bundle_sha256','admission_sha256'} or
                    any(not isinstance(pin,str) or not DIGEST.fullmatch(pin) for pin in model.values())):
                raise ValueError('original frozen model/admission references required')
        for name,limit in (('configuration_sha256s',3),('gate_sha256s',len(GATES)),('runtime_manifest',4096)):
            refs=authority[name]
            if (not isinstance(refs,dict) or len(refs)>limit or any(not isinstance(k,str) or not 1<=len(k)<=1024 or
                    not isinstance(pin,str) or not DIGEST.fullmatch(pin) for k,pin in refs.items())):
                raise ValueError('bounded original frozen authority references required')

    def to_dict(self):return loads(self.content)
