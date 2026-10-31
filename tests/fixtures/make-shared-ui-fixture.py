"""Synthetic UI-only fixture: PYTHONPATH=openhab/scripts python3 this_file.py."""
from pathlib import Path
from copy import deepcopy
from household.codec import loads,canonical,identity
from household.forecast_contracts import seal_product,seal_bundle
from household.state_contracts import seal,validate_household_state

root=Path(__file__).parent
state=loads((root/'shared-state-forecast.json').read_bytes())
bundle=state['forecast']
for target,initial,step in [('air_temperature',80.,-.5),('mass_temperature',72.,.1)]:
    p=deepcopy(bundle['products'][0]);p.pop('product_id');p.pop('schema')
    p.update(target=target,entity_id='home',physical_scope='thermal_model',unit='degF',temporal_kind='point',initial_value=initial,model_id='synthetic-thermal/v1')
    p['intervals']=[{**row,'value':initial+i*step} for i,row in enumerate(p['intervals'])]
    bundle['products'].append(seal_product(p))
bundle.pop('bundle_id');bundle.pop('schema');bundle['selection_id']=identity({'synthetic_ui_fixture':'energy-and-thermal/v1'})
state['forecast']=seal_bundle(bundle)
state['advisories']['bundle_id']=state['forecast']['bundle_id'];state['advisories'].pop('advisory_id')
state['advisories']=seal(state['advisories'],'advisory_id')
state.pop('state_id');state=seal(state,'state_id');validate_household_state(state,now=state['published_at'])
(root/'shared-state-full-forecast.json').write_bytes(canonical(state))
