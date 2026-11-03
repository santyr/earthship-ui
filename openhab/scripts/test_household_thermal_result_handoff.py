"""Actual native kernels over synthetic fixtures; no hardware qualification."""
from datetime import datetime,timedelta
import pytest
from test_household_thermal_preparation import case,source_context,originals,prepared,numeric_calls
from household.thermal_inputs import thermal_before_handoff,validate_thermal_preparation
from household.weather_originals import retain_thermal_result,read_thermal_result_handoff


def test_earliest_domain_is_retained_before_sibling_work(case,monkeypatch):
    import household_component_energy as energy
    from household.codec import loads
    original=energy.project_independent_inputs;seen=[]
    def observed(*args,**kwargs):
        # Original thermal result must already exist before the energy branch.
        from household.weather_blob_storage import _unpack
        import json
        rows=[]
        for path in (case[1].store/'weather-blobs').glob('*.json'):
            blob=json.loads(path.read_bytes())
            try:value=loads(_unpack(blob['gzip_base64']))
            except (ValueError,UnicodeDecodeError):continue  # Original raw query chunks can be binary.
            if isinstance(value,dict) and value.get('schema')=='earthship-thermal-result-original/v1':rows.append(value)
        assert len(rows)==1;seen.append(rows[0])
        return original(*args,**kwargs)
    monkeypatch.setattr(energy,'project_independent_inputs',observed)
    with numeric_calls() as calls:
        session,q,frozen,value,physical=prepared(case)
        thermal=value['thermal'];assert len(seen)==1 and calls['numeric']==1
        assert read_thermal_result_handoff(case[1].store,thermal)==thermal_before_handoff(thermal)
        assert validate_thermal_preparation(thermal,case[4])==thermal
        products=[p for p in session.bundle['products'] if p['target'] in ('air_temperature','mass_temperature')]
        assert len(products)==2 and all(p['available_at']==thermal['handoff']['retained_at'] for p in products)
        assert all(p['valid_until']==session.bundle['valid_until'] for p in products)


def test_later_reads_preserve_handoff_and_cannot_redeliver_expired_inputs(case):
    with numeric_calls() as calls:
        session,q,frozen,value,physical=prepared(case)
        thermal=value['thermal'];bare=thermal_before_handoff(thermal)
        until=min(datetime.fromisoformat(r['validUntil']) for r in bare['capture']['inputs']['current'].values())
        case[1].now[0]=until+timedelta(seconds=1)
        before={p:p.read_bytes() for p in (case[1].store/'weather-blobs').iterdir()}
        assert read_thermal_result_handoff(case[1].store,thermal)==bare
        with pytest.raises(ValueError,match='expired before publication'):
            retain_thermal_result(bare,case[4],store=case[1].store,clock_now=case[1].args['clock_now'],guard=lambda:None,
                maximum_store_bytes=16*1024**2)
        assert all(p.read_bytes()==raw for p,raw in before.items()) and calls['numeric']==1


def test_changed_handoff_cannot_become_an_original_forecast(case):
    from household.forecast_originals import validate_original
    session,q,frozen,value,physical=prepared(case)
    path=case[1].store/'weather-blobs'/(value['thermal']['handoff']['blob_sha256']+'.json')
    path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='retained weather input file changed'):
        validate_original(value,frozen,store=case[1].store)
