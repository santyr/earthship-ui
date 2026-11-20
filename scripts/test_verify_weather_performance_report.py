from pathlib import Path
from runpy import run_path

import pytest

module = run_path(str(Path(__file__).with_name('verify-weather-performance-report.py')))
verify, identity = module['verify'], module['identity']


def seal(body):
    return {**body, 'report_sha256': identity(body)}


def reports():
    common = dict(schema='earthship-production-weather-performance/v1', status='applied',
                  generated_at='2026-11-20T12:52:00Z', valid_until='2026-11-20T14:52:00Z',
                  scope_sha256='b'*64, completed_scores=15, pending=4, expired=2,
                  prepared_not_confirmed=0, withheld={})
    production = {**common, 'observations_attempted': 40, 'comparisons': []}
    extras = dict(shared_weather=dict(observations_attempted=8, completed_scores=3, recovery={}),
                  observations_attempted=48, completed_at='2026-11-20T12:53:00Z')
    compact = seal({**common, **extras, 'source_report_sha256': identity({**production, **extras})})
    outer = dict(schema='earthship-weathernext-weather-performance/v2', code_revision='revision',
                 generated_at='2026-11-20T12:51:00Z', production_models=compact)
    return seal(outer), seal(production)


def test_verifies_source_with_nonzero_shared_observation_allocation():
    outer, production = reports()
    assert verify(outer, production)['shared_scores'] == 3


def test_refuses_different_valid_full_report_with_same_compact_fields():
    outer, production = reports()
    altered = {k: v for k, v in production.items() if k != 'report_sha256'}
    altered['comparisons'] = ['different analysis']
    with pytest.raises(ValueError, match='original combined report'):
        verify(outer, seal(altered))


def test_refuses_unsealed_outer_or_nested_report():
    outer, production = reports()
    outer['production_models']['completed_at'] = production['generated_at']
    with pytest.raises(ValueError, match='checksum differs'):
        verify(outer, production)
    outer = seal({k:v for k,v in outer.items() if k != 'report_sha256'})
    with pytest.raises(ValueError, match='checksum differs'):
        verify(outer, production)
