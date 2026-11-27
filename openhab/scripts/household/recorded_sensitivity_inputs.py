"""Retained report inputs, explicitly without live acquisition/retention authority.

Validate copied original identities, source interpretation and public projection.
This never confirms a current pointer or registers an operational consumer.
Numerical replay and original model/runtime dependency checks remain separate.
"""
from hashlib import sha256
from pathlib import Path
from .codec import canonical,loads,identity
from .state_fields import clock
from .shared_sensitivity_inputs import MAX_BYTES,SCHEMA,REFERENCE_SCHEMA

FIELDS=set('schema reference state confirmation preparation intake registration_qualification collection_authorized automatic_actuation inputs_id'.split())
REF_FIELDS=set('schema store state_id snapshot_id input_snapshot_id bundle_id preparation_blob preparation_id inputs_id confirmation_id origin valid_until acquired_at automatic_actuation reference_id'.split())
_SEAL=object()


class RecordedSensitivityInputs:
    __slots__=('_content','_seal')
    def __init__(self,*args,**kwargs):raise TypeError('restore original recorded report inputs')
    def __setattr__(self,name,value):raise AttributeError('recorded report inputs are immutable')
    def to_dict(self):
        if getattr(self,'_seal',None) is not _SEAL:raise ValueError('validated recorded report inputs required')
        return loads(self._content)
    @property
    def reference(self):return self.to_dict()['reference']


def restore_recorded_inputs(value,*,expected_inputs_id):
    """Restore the report's original context; this is not proof of live custody."""
    from .state_contracts import validate_household_state
    from .state_confirmation import _matches
    from .source_handoff import FrozenForecastIntake
    from .forecast_originals import FIELDS as PREP_FIELDS,QUALIFICATION_FIELDS
    from .energy_configuration import PreparedEnergyConfiguration
    from .energy_source_snapshot import bind_independent_energy_snapshot
    from .weather_originals import _validate_input_retention
    from .state_cycle import bundle_from_independent_energy
    from .forecast_contracts import seal_bundle
    from household_calibrated_energy import storage_inputs
    raw=canonical(value)
    if (len(raw)>MAX_BYTES or not isinstance(value,dict) or set(value)!=FIELDS or value['schema']!=SCHEMA
            or value['inputs_id']!=expected_inputs_id or expected_inputs_id!=identity({k:v for k,v in value.items() if k!='inputs_id'})
            or value['registration_qualification']!='caller_owned_separate_verification_required'
            or value['collection_authorized'] is not False or value['automatic_actuation'] is not False):
        raise ValueError('closed original recorded sensitivity inputs required')
    value=loads(raw);ref=value['reference'];state=value['state'];p=value['preparation'];data=value['intake']
    if (not isinstance(ref,dict) or set(ref)!=REF_FIELDS or ref['schema']!=REFERENCE_SCHEMA
            or ref['reference_id']!=identity({k:v for k,v in ref.items() if k!='reference_id'})
            or ref['automatic_actuation'] is not False or not isinstance(ref['store'],str)
            or len(ref['store'])>4096 or not Path(ref['store']).is_absolute() or '..' in Path(ref['store']).parts):
        raise ValueError('same original report reference required')
    at=clock(ref['acquired_at']);validate_household_state(state,now=at.isoformat());_matches(value['confirmation'],state)
    bundle=state['forecast']
    if (bundle is None or not clock(bundle['available_at'])<=clock(state['published_at'])<=clock(value['confirmation']['confirmed_at'])<=at<clock(bundle['valid_until'])
            or any(ref[k]!=bundle[k] for k in ('bundle_id','input_snapshot_id','origin','valid_until'))
            or ref['state_id']!=state['state_id'] or ref['snapshot_id']!=state['snapshot']['snapshot_id']
            or ref['confirmation_id']!=value['confirmation']['confirmation_id']
            or ref['preparation_blob']!=bundle['selection_id'] or ref['preparation_blob']!=sha256(canonical(p)).hexdigest()):
        raise ValueError('original recorded confirmation, clocks or preparation differ')
    fields=set(PREP_FIELDS)
    if p.get('schema') in ('earthship-independent-forecast-preparation/v2','earthship-independent-forecast-preparation/v3','earthship-independent-forecast-preparation/v4'):fields|={'thermal','thermal_status'}
    if p.get('schema') in ('earthship-independent-forecast-preparation/v3','earthship-independent-forecast-preparation/v4'):fields|={'extended_pv','extended_pv_status'}
    if p.get('schema')=='earthship-independent-forecast-preparation/v4':fields|={'projection_contract'}
    if (p.get('schema') not in tuple('earthship-independent-forecast-preparation/v'+str(i) for i in range(1,5))
            or set(p)!=fields or p['preparation_id']!=identity({k:v for k,v in p.items() if k!='preparation_id'})
            or ref['preparation_id']!=p['preparation_id'] or ref['inputs_id']!=p['inputs_id']
            or p['inputs_id']!=data['inputs_id'] or p['automatic_actuation'] is not False):
        raise ValueError('original recorded numerical preparation differs')
    frozen=FrozenForecastIntake(canonical(data));source=data['handoff']['sources'];q=p['source_qualification']
    _validate_input_retention(p['input_retention'],frozen,schema='earthship-retained-forecast-inputs/v1')
    if (not isinstance(q,dict) or set(q)!=QUALIFICATION_FIELDS or q['schema']!='earthship-qualified-forecast-intake/v1'
            or q['qualification_id']!=identity({k:v for k,v in q.items() if k!='qualification_id'})
            or q['automatic_actuation'] is not False or q['inputs_id']!=data['inputs_id']
            or q['input_retention']!=p['input_retention'] or q['handoff_id']!=data['handoff']['handoff_id']
            or q['source_receipt_sha256']!=source['power_receipt']['receipt_sha256']
            or q['runtime_manifest']!=source['power_receipt']['runtime_manifest']
            or not clock(data['captured_at'])<=clock(q['qualified_at'])<=clock(p['prepared_at'])<=at):
        raise ValueError('original recorded intake qualification differs')
    private=p['energy_snapshot'];energy=p['energy'];origin=clock(source['issue'])
    snapshot=bind_independent_energy_snapshot(source_receipt=source['power_receipt'],
        energy_configuration=PreparedEnergyConfiguration(canonical(source['energy_configuration'])),
        issue=source['issue'],created_at=private['created_at'],code_revision=data['input_snapshot']['code_revision'])
    initial=storage_inputs(snapshot,topology_source=source['load_topology_source'],origin=origin)
    if (snapshot.to_dict()!=private or initial!=energy['storage_initial_conditions']
            or energy['receipt_sha256']!=identity({k:v for k,v in energy.items() if k!='receipt_sha256'})
            or energy['original_native_forecast_id']!=data['native_forecast']['forecast_sha256']
            or not clock(q['qualified_at'])<=clock(private['created_at'])<=clock(energy['assembled_at'])<=clock(p['prepared_at'])):
        raise ValueError('original recorded energy interpretation or initial state differs')
    projected=bundle_from_independent_energy(snapshot=data['input_snapshot'],energy_snapshot=snapshot,energy=energy,
        available_at=p['prepared_at'],weather_view=p['weather'],thermal=p.get('thermal'),thermal_status=p.get('thermal_status'),
        extended_pv=p.get('extended_pv'),extended_pv_status=p.get('extended_pv_status'),projection_contract=p.get('projection_contract'))
    projected.pop('bundle_id');projected['selection_id']=ref['preparation_blob']
    projected['component_status']['forecast_original']=dict(available=True,reason=None)
    if seal_bundle(projected)!=bundle:
        raise ValueError('recorded shared publication differs from its original numerical products')
    result=object.__new__(RecordedSensitivityInputs)
    object.__setattr__(result,'_content',raw);object.__setattr__(result,'_seal',_SEAL)
    return result
