"""Offline sensitivity of hourly radiation distribution, with no publication path."""
from math import fsum, isclose, radians, sin

from weather_learning.contracts import finite, instant
from weather_learning.solar_components import BIN, MAX_DNI_W_M2, MAX_GHI_W_M2


def elevation_profile(segments):
    """Transform one fully verified reconstruct_hour native result's segments.

    Keep its terrain mask and diffuse light. Normalize direct normal irradiance
    proportional to positive solar elevation sine before removing blocked beam.
    Return diagnostic segments only, without reusing any forecast identity.
    """
    if len(segments) != 12:
        raise ValueError('complete native solar hour required')
    cursor = instant(segments[0]['start'])
    if cursor.minute or cursor.second or cursor.microsecond:
        raise ValueError('aligned hour required')
    projection = []
    for row in segments:
        elevation = row['elevation_degrees']
        if (instant(row['start']) != cursor or instant(row['end']) != cursor + BIN
                or type(row['direct_beam_visible']) is not bool
                or not finite(elevation) or not -90 <= elevation <= 90):
            raise ValueError('invalid original solar grid')
        for key in ('raw_ghi_w_m2', 'raw_bhi_w_m2', 'raw_dhi_w_m2'):
            if not finite(row[key]) or not 0 <= row[key] <= MAX_GHI_W_M2:
                raise ValueError('invalid original radiation')
        projection.append(max(0., sin(radians(elevation))))
        cursor += BIN

    direct = fsum(r['raw_bhi_w_m2'] for r in segments)
    denominator = fsum(p*p for p in projection)
    if direct and not denominator:
        raise ValueError('no daylight support')
    result = []
    for row, p in zip(segments, projection, strict=True):
        dni = direct*p/denominator if direct else 0.
        diffuse = row['raw_dhi_w_m2']
        raw_ghi = dni*p + diffuse
        if not 0 <= dni <= MAX_DNI_W_M2 or not 0 <= raw_ghi <= MAX_GHI_W_M2:
            raise ValueError('outside original irradiance bound')
        beam = dni if row['direct_beam_visible'] else 0.
        result.append(dict(row, raw_bhi_w_m2=dni*p, raw_dni_w_m2=dni,
                           raw_ghi_w_m2=raw_ghi, dni_w_m2=beam, bhi_w_m2=beam*p,
                           ghi_w_m2=beam*p + diffuse))
    # Each segment spans exactly BIN, so the sums share a constant time factor.
    for key in ('raw_ghi_w_m2', 'raw_bhi_w_m2', 'raw_dhi_w_m2'):
        if not isclose(fsum(r[key] for r in result), fsum(r[key] for r in segments),
                       rel_tol=0, abs_tol=1e-8):
            raise ValueError('changed original hourly energy')
    return result
