"""Registered weather recovery; native/release admission remains synthetic."""
from pathlib import Path
from datetime import datetime,timedelta
from hashlib import sha256
import pytest
from test_independent_weather_custody import retained_weather,serving,selected
from test_production_selection import load_shared as load
from test_household_forecast_intake import intake
from test_household_forecast_restart import Interrupted
from household.codec import canonical,loads
from household.forecast_graph import ForecastOpportunity
from household.source_handoff_worker import ForecastIntakePreparation,consume
from household.forecast_opportunity import read_head
from household.state_publication import read_current
from household_observation import _private_file


def test_selected_weather_restores_original_verification_context_without_inference(retained_weather,serving,selected,tmp_path,monkeypatch):
    import household.cycle_weather as weather
    import household.source_handoff_worker as worker
    import household.state_publication as publication
    import weather_learning.native_forecast as forecasts
    retained=retained_weather;base=retained['owner'];native=retained['frozen'].to_dict()['native_forecast']
    stage=tmp_path/'stage';stage.mkdir(mode=0o700)
    token=tmp_path/'token';token.write_bytes(b'synthetic-weather-restart');token.chmod(0o600)
    settings=tmp_path/'native-config.json';raw=canonical(dict(token_file=str(token),openhab_base='http://127.0.0.1:8080/rest',
        weather_source=dict(schema='earthship-weathernext-native-source/v1',archive_directory=str(base.archive.root),site=native['site'])))
    settings.write_bytes(raw);settings.chmod(0o600)
    cycle=canonical(dict(forecast_config=str(settings)));(stage/'cycle.json').write_bytes(cycle);(stage/'cycle.json').chmod(0o600)
    deployment=canonical(dict(cycle_sha256=sha256(cycle).hexdigest(),original_bindings={str(settings):sha256(raw).hexdigest()}))
    (stage/'deployment.json').write_bytes(deployment);(stage/'deployment.json').chmod(0o600)
    producer=dict(stage=str(stage),deployment_sha256=sha256(deployment).hexdigest())
    # This fixture stubs decoder selection, but retain a literal supported
    # source namespace so the consumer's real file/byte custody guard still runs.
    source_name='openhab/scripts/synthetic_weather_restart.py'
    source_file=stage/'sources'/source_name;source_file.parent.mkdir(parents=True)
    source_file.write_bytes(b'# synthetic decoder source fixture\n');source_file.chmod(0o644)
    from household.power_snapshot import compile_power_inputs
    original=retained['receipt']['inputs']
    receipt=compile_power_inputs(original['bundle'],managed=original['managed'],ownership=original['ownership'],
        code_revision=original['code_revision'],runtime_manifest={source_name:sha256(source_file.read_bytes()).hexdigest()})
    c=intake(tmp_path,monkeypatch,native=native,producer=producer,source_overrides=dict(power_receipt=receipt))
    import household.weather_astro as astro
    astro_captures=[]
    def unavailable_astro(**kwargs):
        kwargs['guard']()
        assert kwargs['token_reader']()=='synthetic-weather-restart'
        astro_captures.append(kwargs['clock']())
        return None
    monkeypatch.setattr(astro,'capture_astro_source',unavailable_astro)
    config_path=next(p for p in base.files if loads(p.read_bytes()).get('schema')=='earthship-weather-production-config/v2')
    config=loads(config_path.read_bytes())|dict(archive=str(base.archive.root));config_path.write_bytes(canonical(config))
    # As in the retained-weather fixture, release installation/gate admission is
    # stubbed. Each recovery still constructs the actual registered model owner,
    # checks literal profile/model/admission files and uses the real kernels.
    def initialize(self,path,*,clock,guard):
        self.clock=clock;self.guard=guard;self.config=loads(Path(path).read_bytes());self.archive=base.archive
        self.product=None;self.gates={};self._verification_refusal=None
        self.files={p:(_private_file(p,limit),limit) for p,(_,limit) in base.files.items()}
        self.owner=load(serving,selected);self.owner.clock=clock;self.owner.guard=guard
    monkeypatch.setattr(weather.CycleWeather,'__init__',initialize)
    monkeypatch.setattr(worker,'verified_runtime',lambda *a,**kw:c.document['sources']['power_receipt']['runtime_manifest'])
    monkeypatch.setattr(worker,'verify_runtime_files',lambda *a,**kw:None)
    publish=publication.publish_household_state;replace=publication.os.replace
    def commit(state,**kw):
        result=publish(state,**kw)
        if state['forecast'] is None and c.now[0]<c.origin:c.now[0]=c.origin+timedelta(seconds=1)
        return result
    monkeypatch.setattr(publication,'publish_household_state',commit)
    def stop(src,dst):
        if dst.name=='current.json' and loads(src.read_bytes())['forecast'] is not None:raise Interrupted('retained weather before pointer')
        return replace(src,dst)
    monkeypatch.setattr(publication.os,'replace',stop)
    args=dict(selected=producer,profile_path=tmp_path/'missing-profile',profile_sha256='f'*64,weather_config=config_path,
        producer_revision=retained['snapshot']['code_revision'],store=c.store,maximum_store_bytes=16*1024**2,
        clock_now=c.args['clock_now'],guard=lambda:None)
    def session():return ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None),clock_now=c.args['clock_now'])
    def run(s):
        return consume(store=c.source,selected=producer,shared_state_store=c.store,producer_revision=args['producer_revision'],
            maximum_store_bytes=16*1024**2,history_store=None,project_openhab=False,clock_now=c.args['clock_now'],guard=s.publication_owner.verify,
            capture_inputs=lambda item:s.capture(item,**args),preparation=s,publish_forecast=True)
    first=session()
    with pytest.raises(Interrupted):run(first)
    assert len(astro_captures)==1
    assert read_head(c.store)[1]['phase']=='prepared'
    expected=first.weather_evidence['production'];expiries=dict(first._selections['weather_owner'].owner._used_expiries);assert expiries
    monkeypatch.setattr(publication.os,'replace',replace);c.now[0]+=timedelta(seconds=2)
    def forbidden(*a,**kw):pytest.fail('weather inference/archive selection during recovery')
    monkeypatch.setattr(astro,'capture_astro_source',forbidden)
    monkeypatch.setattr(forecasts,'load_native_forecast',forbidden)
    monkeypatch.setattr(base.archive,'read',forbidden);monkeypatch.setattr(base.archive,'eligible_snapshot',forbidden)
    monkeypatch.setattr('weather_learning.production_selection.prepare_production_forecast',forbidden)
    monkeypatch.setattr('household.weather_selection.prepare_production_forecast',forbidden)
    fresh=session();result=run(fresh)
    assert result['independent_forecast_preparation']['status']=='published' and result['models_executed'] is False
    restored=fresh._selections['weather_owner']
    assert restored.product.to_dict()==expected and restored.owner._used_expiries==expiries
    assert read_current(c.store)['forecast']['weather']['weather_id']==first.prepared['weather']['weather_id']
