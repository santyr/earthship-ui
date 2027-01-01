"""Both nominal-storage hypotheses consume the same new component PV steps."""
from datetime import timedelta
from copy import deepcopy
import pytest
from test_production_pv_runtime import owner_files
from test_production_pv import forecast,geometry,ORIGIN
from weather_learning.contracts import identity

def state():
 return dict(reason=None,initial_soc_pct=10.,nominal_bank_kwh=100.,current_load_reason=None,current_load_w=0.,
  battery_soc_evidence_sha256='a'*64,household_dc_scope='qualified_original_fixture')

def load():
 from household_ac_load_model import RULE
 value=dict(schema='earthship-ac-load-forecast/v1',horizon_hours=24,model_rule=RULE,status='projected',origin=ORIGIN.isoformat(),model_sha256='b'*64,
  total_ac_kwh=7.2,trajectory=[dict(at=(ORIGIN+timedelta(hours=h)).isoformat(),mean_ac_w=300.,ac_kwh=.3,minimum_support_days=3,training_spread_mean_w=30.) for h in range(1,25)])
 value['forecast_sha256']=identity(value);return value


def test_same_selected_gain_feeds_component_energy_and_original_nominal_capacity(owner_files):
 from household_component_energy import project
 owner,_,_,model=owner_files
 out=project(owner,forecast=forecast(hours=24),positions=geometry(count=324),storage_inputs=state(),load_forecast=load())
 assert out['status']=='projected_provisional_calibrated_potential'
 assert out['calibration_sha256']==model.to_dict()['calibration_sha256']
 assert out['calibrated_potential_kwh']==pytest.approx(out['raw_potential_kwh']*.8)
 assert out['constant_load_storage']['nominal_bank_kwh']==100.
 assert out['profiled_storage']['status']=='conditional_nominal_simulation'
 assert out['uncalibrated_profiled_storage']['modeled_captured_pv_kwh']>out['profiled_storage']['modeled_captured_pv_kwh']
 assert out['physical_calibration_qualified'] is out['automatic_actuation'] is False


def test_missing_instantaneous_load_preserves_pv_and_the_original_learned_load_hypothesis(owner_files):
 from household_component_energy import project
 owner,*_=owner_files;initial=state();initial.update(current_load_reason='source_skew',current_load_w=None);curve=load();before=deepcopy(curve)
 out=project(owner,forecast=forecast(hours=24),positions=geometry(count=324),storage_inputs=initial,load_forecast=curve)
 assert out['calibrated_potential_kwh']>0
 assert out['constant_load_storage']==dict(status='unavailable',reason='source_skew')
 assert out['profiled_storage']['status']=='conditional_nominal_simulation'
 assert curve==before


def test_missing_qualified_initial_battery_state_does_not_withdraw_component_pv(owner_files):
 from household_component_energy import project
 owner,*_=owner_files;initial=state();initial.update(reason='battery_soc_expired',initial_soc_pct=None)
 out=project(owner,forecast=forecast(hours=24),positions=geometry(count=324),storage_inputs=initial,load_forecast=load())
 assert out['calibrated_potential_kwh']>0
 assert out['constant_load_storage']['reason']==out['profiled_storage']['reason']=='battery_soc_expired'
 assert out['uncalibrated_profiled_storage'] is None


def test_native_gain_does_not_adjust_total_only_fallback_before_storage(owner_files):
 from household_component_energy import project
 owner,*_=owner_files
 out=project(owner,forecast=forecast(hours=24,direct=None),positions=geometry(count=324),storage_inputs=state(),load_forecast=load())
 assert out['calibration_scope']=='raw_total_only_fallback'
 assert out['calibration_mode']=='raw_component_fallback'
 assert out['calibrated_potential_kwh']==out['raw_potential_kwh']
 # Only the selected 24-hour forecast carries the between-hour events.
 # This fixture has no extra turns. Every other field must agree exactly.
 assert out['component_window']['projection']['steps']==out['component_window']['raw_projection']['steps']
 raw=out['uncalibrated_profiled_storage']
 assert 'native_turns' not in raw
 assert out['profiled_storage']==dict(raw,native_turns=[])


def test_selected_graph_reuses_pv_when_only_load_changes(owner_files,monkeypatch):
 from household_component_energy import project
 import household_pv_model,household_profiled_storage
 owner,*_=owner_files
 calls={'pv':0,'constant':0,'profiled':0}
 pv=owner.project;constant=household_pv_model.simulate_storage;profiled=household_profiled_storage.simulate_profiled_storage
 def count_pv(**kwargs):calls['pv']+=1;return pv(**kwargs)
 def count_constant(**kwargs):calls['constant']+=1;return constant(**kwargs)
 def count_profiled(**kwargs):calls['profiled']+=1;return profiled(**kwargs)
 monkeypatch.setattr(owner,'project',count_pv)
 monkeypatch.setattr(household_pv_model,'simulate_storage',count_constant)
 monkeypatch.setattr(household_profiled_storage,'simulate_profiled_storage',count_profiled)
 args=dict(forecast=forecast(hours=24),positions=geometry(count=324),storage_inputs=state(),load_forecast=load())
 first=project(owner,**args);again=project(owner,**deepcopy(args))
 assert first==again and calls=={'pv':1,'constant':1,'profiled':2}
 changed=deepcopy(args);changed['storage_inputs']['current_load_w']=100.
 out=project(owner,**changed)
 assert out['profiled_storage']==first['profiled_storage']
 assert calls=={'pv':1,'constant':2,'profiled':2}
 # Metadata retained in the receipt is not a consumed storage dependency.
 changed['storage_inputs']['battery_soc_evidence_sha256']='c'*64
 project(owner,**changed)
 assert calls=={'pv':1,'constant':2,'profiled':2}
 owner.numerical_cache.clear()
 assert project(owner,**args)==first
 assert calls=={'pv':2,'constant':3,'profiled':4}


def test_owner_checks_remain_active_on_cache_hits(owner_files):
 from household_component_energy import project
 owner,profile,*_=owner_files
 args=dict(forecast=forecast(hours=24),positions=geometry(count=324),storage_inputs=state(),load_forecast=load())
 project(owner,**args)
 owner.clock=lambda:ORIGIN+timedelta(seconds=86)
 with pytest.raises(ValueError):project(owner,**args)


def test_graph_sources_are_inside_exact_owner_runtime(owner_files):
 from weather_learning.production_pv_runtime import runtime_manifest
 manifest=runtime_manifest()
 assert 'openhab/scripts/household/forecast_compute.py' in manifest
 assert 'openhab/scripts/household/forecast_graph.py' in manifest



def test_bank_and_behavior_updates_invalidate_only_storage_nodes(owner_files,monkeypatch):
 from household_component_energy import project
 owner,*_=owner_files;calls=[];original=owner.project
 def count(**kwargs):calls.append('pv');return original(**kwargs)
 monkeypatch.setattr(owner,'project',count)
 args=dict(forecast=forecast(hours=24),positions=geometry(count=324),storage_inputs=state(),load_forecast=load())
 base=project(owner,**args)
 changed=deepcopy(args);changed['storage_inputs']['nominal_bank_kwh']=120.
 bank=project(owner,**changed)
 assert len(calls)==1 and bank['calibrated_potential_kwh']==base['calibrated_potential_kwh']
 assert bank['profiled_storage']['nominal_bank_kwh']==120.
 changed=deepcopy(args)
 for row in changed['load_forecast']['trajectory']:
  row['mean_ac_w']=600.;row['ac_kwh']=.6
 changed['load_forecast']['total_ac_kwh']=14.4
 changed['load_forecast']['forecast_sha256']=identity({k:v for k,v in changed['load_forecast'].items() if k!='forecast_sha256'})
 behavior=project(owner,**changed)
 assert len(calls)==1 and behavior['constant_load_storage']==base['constant_load_storage']
 assert behavior['profiled_storage']!=base['profiled_storage']


def test_selected_component_carries_original_charge_regime_through_all_storage_hypotheses(owner_files,monkeypatch):
 from household_component_energy import project
 owner,*_=owner_files;calls=[];real=owner.project
 def counted(**kw):calls.append('pv');return real(**kw)
 monkeypatch.setattr(owner,'project',counted)
 initial=state();initial['charge_context']=dict(phase='float',acceptance_regime='regulated_acceptance_unqualified',
  completion='unknown',completion_eta_minutes=None,acceptance_model_qualified=False)
 args=dict(forecast=forecast(hours=24),positions=geometry(count=324),storage_inputs=initial,load_forecast=load())
 first=project(owner,**args)
 for name in ('constant_load_storage','profiled_storage','uncalibrated_profiled_storage'):
  assert first[name]['charge_context']==initial['charge_context']
 changed=deepcopy(args);changed['storage_inputs']['charge_context']['phase']='bulk'
 changed['storage_inputs']['charge_context']['acceptance_regime']='bulk_acceptance_unqualified'
 second=project(owner,**changed)
 assert calls==['pv'] and second['profiled_storage']['charge_context']['phase']=='bulk'
 assert second['profiled_storage']['nominal_bank_kwh']==first['profiled_storage']['nominal_bank_kwh']
 assert second['profiled_storage']['trajectory']==first['profiled_storage']['trajectory']
