"""Closed shapes shared by original replay, recorded sensitivity and archive inventory."""

PREFIX = 'earthship-independent-forecast-preparation/'
LEGACY, THERMAL, EXTENDED, FORCING, SUNLIGHT = VERSIONS = tuple(
    f'{PREFIX}v{i}' for i in range(1, 6))
FIELDS = frozenset('schema inputs_id input_retention source_qualification runtime_manifest prepared_at '
                   'energy_snapshot energy weather weather_evidence_id weather_status automatic_actuation '
                   'preparation_id'.split())
ADDITIONS = ((), ('thermal', 'thermal_status'), ('extended_pv', 'extended_pv_status'),
             ('projection_contract',), ('sunlight',))
SHAPES = {schema: FIELDS.union(*ADDITIONS[:i+1]) for i, schema in enumerate(VERSIONS)}


def fields_for(value):
    if not isinstance(value, dict) or value.get('schema') not in VERSIONS:
        raise ValueError('supported independent forecast original required')
    return SHAPES[value['schema']]


def identifies_preparation(value):
    # This bucket also holds ordinary weather data. Only fail on an unknown
    # shape inside our own preparation namespace.
    schema = value.get('schema') if isinstance(value, dict) else None
    if not isinstance(schema, str) or not schema.startswith(PREFIX):
        return False
    if set(value) != fields_for(value):
        raise ValueError('original forecast preparation fields differ')
    return True
