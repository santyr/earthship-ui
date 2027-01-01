from copy import deepcopy
from inspect import signature

import pytest

from household.codec import identity
from household.glazing import specification
from household import glazing_inputs as inputs
from component_household_worker import run


def test_optional_selection_requires_one_exact_common_binding_before_opening_any_store(monkeypatch):
    assert signature(run).parameters['shared_glazing_sha256'].default is None
    def no_file():
        pytest.fail('disabled or unselected paths must not touch the staged specification')
    monkeypatch.setattr(inputs,'read_assumptions',no_file)
    assert inputs.selected(None) == (None, None)
    with pytest.raises(ValueError, match='identity'):
        inputs.selected('latest')
    with pytest.raises(ValueError, match='common forecast'):
        run(state=None, view=None, profile_path=None, profile_sha256=None,
            observation_path=None, shared_glazing_sha256='a'*64)


def test_one_issued_specification_is_independent_of_a_later_owner_change(monkeypatch):
    v = inputs.read_assumptions()
    expected = identity(v)
    selected, binding = inputs.selected(expected)
    assert binding == dict(status='bound',configuration_id=specification(**selected).configuration_id)
    assert expected == binding['configuration_id']
    changed = deepcopy(v)
    changed['glazing'] = 'unsupported'
    monkeypatch.setattr(inputs,'read_assumptions',lambda:changed)
    assert inputs.selected(expected)[0] is None
    assert identity(selected)==expected


@pytest.mark.parametrize('problem',['missing','changed','commissioned','stale_digest'])
def test_unverified_optics_withdraw_the_supplement_only(monkeypatch,problem):
    d = inputs.read_assumptions()
    actual = identity(d)
    def read():
        if problem=='missing':
            raise FileNotFoundError('private filename')
        if problem=='commissioned':
            d['inventory']['slots'][0]['commissioned']=True
        if problem=='changed':
            d['config']['glazing']['beam_shgc'][0]=.71
        return d
    monkeypatch.setattr(inputs,'read_assumptions',read)
    value, binding = inputs.selected('0'*64 if problem=='stale_digest' else actual)
    assert value is None
    assert binding == {'status':'unavailable','reason':'glazing_selection_unverified'}
