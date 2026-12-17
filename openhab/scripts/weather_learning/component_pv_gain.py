"""Shared exact native-component gain arithmetic; no admission or selection.

Both native production and explicitly constructed sensitivity call this kernel.
Callers retain original model/source/forecast validation and policy ownership.
"""
from datetime import datetime,timedelta,timezone
from math import fsum
from zoneinfo import ZoneInfo
import json
from .contracts import canonical,identity,instant
from .evidence import utc


def apply_component_gain(raw, body, *, start):
    if raw.get('schema') != 'earthship-household-component-pv/v1' or 'raw_projection_sha256' in raw:
        raise ValueError('uncalibrated original component projection required')
    adjusted = json.loads(canonical(raw))
    if adjusted.pop('projection_sha256', None) != identity(adjusted):
        raise ValueError('original component projection identity differs')
    context=body['context'];gain=body['model']['gain']
    adjusted.update(schema='earthship-calibrated-native-component-pv/v1',calibration_sha256=body['calibration_sha256'],calibration_model_sha256=body['model']['model_sha256'],
        raw_projection_sha256=raw['projection_sha256'],raw_potential_pv_kwh=raw['potential_pv_kwh'])
    # A coefficient fitted to native decomposition must not calibrate a
    # different total-only fallback baseline under the same model identity.
    midnight=datetime.combine(utc(start).astimezone(ZoneInfo(context['timezone'])).date()+timedelta(days=1),datetime.min.time(),ZoneInfo(context['timezone'])).astimezone(timezone.utc)
    today=[];applied=0
    if len(adjusted['steps'])!=len(adjusted['segments']):raise ValueError('complete original component step grid required')
    for step,segment in zip(adjusted['steps'],adjusted['segments']):
        if (step['start'],step['end'])!=(segment['start'],segment['end']):raise ValueError('same original PV integration segments required')
        use=segment['method']=='native_components';factor=gain if use else 1.;applied+=use
        step['potential_pv_kwh']*=factor;segment['potential_dc_w']*=factor
        a,b=instant(step['start']),instant(step['end'])
        today.append(segment['potential_dc_w']*max(0.,(min(b,midnight)-a).total_seconds())/3600000)
    adjusted.update(potential_pv_kwh=fsum(r['potential_pv_kwh'] for r in adjusted['steps']),remaining_today_potential_kwh=fsum(today),
        calibration_scope='raw_total_only_fallback' if not applied else 'native_components_only' if applied==len(adjusted['steps']) else 'mixed_native_and_raw_fallback',
        calibrated_segments=applied,raw_fallback_segments=len(adjusted['steps'])-applied)
    adjusted['projection_sha256']=identity(adjusted)
    return adjusted
