"""Common thermal/energy reads of original Astro capsules across reader packages.

All sources, models, filesystem clocks and publications here are synthetic.
Real filesystem-clock refusal and actual publication are separate acceptance.
"""
from datetime import datetime,timedelta
from hashlib import sha256
from pathlib import Path
import json,subprocess,sys

from test_household_common_weather_thermal import originals,retained_weather,serving,selected,prepare
from astro_serving_fixtures import astro_source
from household.codec import canonical
from household.cycle_weather import CycleWeather
from household.shared_energy_origin import read_shared_energy_origin


def test_original_astro_common_thermal_and_energy_reads_across_compatible_packages(
        originals,tmp_path,monkeypatch,request):
    original_capture=CycleWeather.capture_inputs
    def with_original_astro(self,*args,**kwargs):
        if kwargs.get('astro_source') is None:
            kwargs['astro_source']=astro_source(datetime.fromisoformat(kwargs['native_forecast']['origin']))
        return original_capture(self,*args,**kwargs)
    monkeypatch.setattr(CycleWeather,'capture_inputs',with_original_astro)
    model,thermal,c,frozen,weather,owner,session,qualified,physical,value=prepare(
        originals,tmp_path,monkeypatch,request,extended_capture=True)
    assert weather.to_dict()['schema']=='earthship-frozen-cycle-weather-inputs/v2'
    assert value['thermal_status']['available'],c.thermal_failures
    assert value['weather_status']['available']
    assert value['weather']['detail']['solarSource']['status']=='AVAILABLE'
    assert c.rollout_calls==[1]
    state=session.publish(physical_state=physical,store=c.store,maximum_store_bytes=16*1024**2)
    expected=read_shared_energy_origin(c.store,state['state_id'],guard=lambda:None)
    expected_pin=sha256(canonical(expected)).hexdigest()
    # Qualification supplies exact packaged readers. Ordinary repository runs
    # remain portable and cold-read through the current source namespace.
    names=getattr(request.config,'_astro_reader_namespaces',
        {'currentSourceReader':str(Path(__file__).resolve().parent)})
    origin=datetime.fromisoformat(weather.to_dict()['native_forecast']['origin'])
    modeled_stamp=int((origin-timedelta(seconds=1)).timestamp()*1_000_000_000)
    script=r'''
import json,sys
from pathlib import Path
from hashlib import sha256
sys.path[:0]=[sys.argv[1],sys.argv[5]]
import household.weather_originals as originals
import household.thermal_inputs as thermal
import household.frozen_thermal as capsule
from household.codec import canonical
from household.shared_energy_origin import read_shared_energy_origin
# Reproduce the existing fixture's explicitly historical filesystem clock;
# content hashes, inode/size and all original capsule/parent checks remain.
signature=originals._input_blob_signature
def modeled_signature(path):
    row=signature(path);row[-2:]=[int(sys.argv[4])]*2;return row
originals._input_blob_signature=modeled_signature
thermal_signature=capsule.source_signature
capsule.source_signature=lambda path:thermal_signature(path)[:3]+[0,0]
def forbidden(*args,**kwargs):raise AssertionError('reader acquisition or inference forbidden')
import urllib.request
import weather_learning.production_forecast as production
urllib.request.OpenerDirector.open=forbidden
production.prepare_production_forecast=forbidden
thermal.ThermalForecastOwner.prepare=forbidden
assert Path(originals.__file__).is_relative_to(Path(sys.argv[1]))
value=read_shared_energy_origin(Path(sys.argv[2]),sys.argv[3],guard=lambda:None)
print(json.dumps(dict(canonicalSha256=sha256(canonical(value)).hexdigest(),
    originId=value['origin_id'],sourceQueries=0,forecastInferenceCalls=0)))
'''
    import earthship_energy
    companion=Path(earthship_energy.__file__).resolve().parents[1]
    for label,namespace in names.items():
        result=subprocess.run([sys.executable,'-B','-I','-c',script,str(namespace),str(c.store),state['state_id'],str(modeled_stamp),str(companion)],
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25,check=True)
        actual=json.loads(result.stdout)
        assert actual['canonicalSha256']==expected_pin,(label,actual)
        assert actual['originId']==expected['origin_id']
    assert c.rollout_calls==[1]
    assert session.prepare(qualified)==value
