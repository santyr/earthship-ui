"""Read the existing selected weather authority for one native household issue.

No telemetry acquisition, fitting, model ranking, OpenHAB transport or independent
short-forecast selection. Publication and immutable custody belong to the common
state writer, not to this preparation object.
"""
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from .codec import canonical,loads,identity
from .state_fields import clock as instant
from .state_sources import snapshot_from_legacy
from .weather_context import PreparedWeatherContext
from .weather_production_view import origin_contexts_from_weather
from .weather_view import build_weather_view
from household_observation import _private_file
from weather_learning.archive import Archive
from weather_learning.config import Site
from weather_learning.production_worker import FIELDS_V2,CONFIG_SCHEMA_V2,RELEASE_FIELDS_V2,RELEASE_SCHEMA_V2,GATES,_json,_path,runtime_manifest
from weather_learning.production_selection import from_profile
from weather_learning.selected_publication import load_selected_publication_forecast


def cycle_weather_runtime():
    root=Path(__file__).resolve().parent.parent
    names=('household/cycle_weather.py','household/weather_originals.py','household/weather_blob_storage.py','household/weather_score_targets.py','household/weather_production_view.py','household/weather_view.py',
        'household/state_cycle.py','household/state_publication.py','household/state_storage.py','household/state_fields.py',
        'household/state_sources.py','household/codec.py','component_household_worker.py')
    return {**runtime_manifest(),**{'openhab/scripts/'+n:sha256((root/n).read_bytes()).hexdigest() for n in names}}


class CycleWeather:
    def __init__(self,config_path,*,guard,clock):
        self.guard=guard;self.clock=clock;self.files={};self.gates={};self.product=None
        def read(path,limit):
            path=_path(str(path));original=_private_file(path,limit);self.files[path]=(original,limit)
            return _json(original[0])
        config=read(config_path,65536);self.config=config
        if (not isinstance(config,dict) or set(config)!=FIELDS_V2 or config['schema']!=CONFIG_SCHEMA_V2 or
                config['runtime_manifest']!=runtime_manifest()):
            raise ValueError('existing selected weather configuration and exact runtime required')
        release=read(config['release_path'],65536)
        if (not isinstance(release,dict) or set(release)!=RELEASE_FIELDS_V2 or release['schema']!=RELEASE_SCHEMA_V2 or
                sha256(self.files[Path(config['release_path'])][0][0]).hexdigest()!=config['release_sha256'] or
                release['selected_profile_sha256']!=config['selected_profile_sha256'] or
                release['code_revision']!=config['code_revision'] or release['runtime_sha256']!=identity(config['runtime_manifest']) or
                release['provider']!='weathernext3' or release['automatic_actuation'] is not False or
                release['decision']!='APPROVED_FOR_CUTOVER' or instant(release['reviewed_at'])>clock() or
                release['deployment_mode']!='direct_production_replacement' or release['forecast_detail_version']!=3 or
                not isinstance(release['gates'],dict) or set(release['gates'])!=GATES):
            raise ValueError('original selected weather release identity required')
        for gate in release['gates'].values():
            if not isinstance(gate,dict) or set(gate)!={'status','evidence_path','sha256'} or gate['status']!='PASS':raise ValueError('original selected weather gate required')
            path=_path(gate['evidence_path']);original=_private_file(path,1048576)
            if sha256(original[0]).hexdigest()!=gate['sha256']:raise ValueError('original selected weather gate changed')
            self.gates[path]=original
        profile=read(config['selected_profile_path'],131072)
        if (not isinstance(profile,dict) or sha256(self.files[Path(config['selected_profile_path'])][0][0]).hexdigest()!=config['selected_profile_sha256'] or
                profile.get('archive')!=config['archive'] or profile.get('site')!=release['site']):
            raise ValueError('one original selected weather profile required')
        # This read-only projection does not inherit the release's Item-writer
        # authority. The common profile still verifies every model/admission.
        self.archive=Archive.open_readonly(_path(config['archive']))
        try:site=Site(**release['site'])
        except (TypeError,ValueError) as error:raise ValueError('original weather site required') from error
        self.owner=from_profile(config['selected_profile_path'],expected_sha256=config['selected_profile_sha256'],
            archive=self.archive,site=site,clock=clock,guard=guard)
        self.verify()

    def verify(self):
        self.guard()
        for path,(original,limit) in self.files.items():
            if _private_file(path,limit)!=original:raise ValueError('selected weather authority changed')
        for path,original in self.gates.items():
            if _private_file(path,1048576)!=original:raise ValueError('selected weather gate changed')
        self.owner.verify(self.product)

    def prepare(self,record,*,producer_revision):
        self.verify();doc=record['inputs']['snapshot']
        context=record['inputs']['source_contexts'][doc['snapshot_id']]['weather_inputs']
        if context['weather_sha256']!=doc['weather_context_sha256']:raise ValueError('original cycle weather differs')
        weather=PreparedWeatherContext(canonical(context));native=weather.original_capture['inputs']['forecast']
        if native['site']!=self.owner.site.__dict__:raise ValueError('selected native weather site differs from the existing authority')
        provider=load_selected_publication_forecast(self.archive,native_forecast=native)
        contexts,available=origin_contexts_from_weather(weather)
        self.product=self.owner.prepare(instant(native['origin']),provider,origin_contexts=contexts)
        snapshot=snapshot_from_legacy(doc,known_at=doc['as_of'],code_revision=producer_revision).to_dict()
        computed=self.clock().isoformat()
        view=build_weather_view(provider=provider,native_forecast=native,production=self.product,
            production_available_by=available,input_snapshot_id=snapshot['snapshot_id'],computed_at=computed,available_at=computed,
            valid_until=(instant(native['origin'])+timedelta(minutes=15)).isoformat(),compact_lineage=True)
        self.verify()
        evidence=dict(schema='earthship-cycle-weather-original/v1',weather_id=view['weather_id'],
            input_snapshot_id=view['input_snapshot_id'],plan_receipt_sha256=record['receipt_sha256'],
            native_forecast=native,provider=provider.to_dict(),production=self.product.to_dict(),
            production_available_by=available,configuration_originals={str(p):original[0].decode() for p,(original,_) in self.files.items()},
            configuration_sha256s={str(p):sha256(original[0]).hexdigest() for p,(original,_) in self.files.items()},
            numerical_policy=self.owner.policy,runtime_manifest=cycle_weather_runtime(),automatic_actuation=False)
        evidence['evidence_id']=identity(evidence)
        return loads(canonical(view)),loads(canonical(evidence))
