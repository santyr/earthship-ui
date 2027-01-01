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
from weather_learning.selected_publication import load_selected_publication_forecast

from .frozen_weather import (
    FROZEN_SCHEMA, FROZEN_SCHEMA_V2, FrozenWeatherInputs,
    frozen_provider as _frozen_provider, restore_origin_contexts as _restore_origin_contexts,
)
from .weather_selection import CycleProductionSelection, cycle_weather_runtime


def from_profile(path,*,expected_sha256,archive,site,clock,guard):
    return CycleProductionSelection(path,expected_sha256=expected_sha256,archive=archive,site=site,clock=clock,guard=guard)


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
        return self._checked(self._verify)

    def _checked(self,operation):
        refusal=getattr(self,'_verification_refusal',None)
        if refusal is not None:raise refusal
        try:return operation()
        except Exception as error:
            self._verification_refusal=error
            raise

    def _verify(self):
        self._guard()
        for path,(original,limit) in self.files.items():
            if _private_file(path,limit)!=original:raise ValueError('selected weather authority changed')
        for path,original in self.gates.items():
            if _private_file(path,1048576)!=original:raise ValueError('selected weather gate changed')
        self.owner.verify(self.product)

    def _guard(self):
        return self._checked(self.guard)

    def _input_authority(self):
        return self._checked(self._verify_input_authority)

    def _verify_input_authority(self):
        runtime=cycle_weather_runtime()
        if any(runtime.get(k)!=pin for k,pin in self.config['runtime_manifest'].items()):
            raise ValueError('selected weather runtime changed before freeze or preparation')
        return dict(configuration_sha256s={str(p):sha256(original[0]).hexdigest() for p,(original,_) in self.files.items()},
            gate_sha256s={str(p):sha256(original[0]).hexdigest() for p,original in self.gates.items()},
            selected_profile_sha256=self.owner.profile_sha256,
            models=[dict(bundle_sha256=b.to_dict()['bundle_sha256'],admission_sha256=a['admission_sha256']) for b,a in self.owner.models],
            runtime_manifest=runtime)

    def capture_inputs(self,*,native_forecast,origin_contexts,inputs_available_by,input_snapshot_id,source_receipt_sha256,astro_source=None):
        """Freeze already-selected inputs before issue, without model execution.

        The caller supplies the same native weather and receipt context used by
        the numerical cycle. This method never collects a sensor or substitutes
        an independent short forecast. Persist the returned private capsule
        through the existing owner before attempting later preparation.
        """
        from weather_learning.native_forecast import validate_native_forecast,_snapshot,_decode
        from weather_learning.provider import publication_sources
        from weather_learning.probabilistic_issue import OriginContext
        self.verify();validate_native_forecast(native_forecast)
        if native_forecast['site']!=self.owner.site.__dict__:raise ValueError('selected native weather site differs from the existing authority')
        if (not isinstance(origin_contexts,dict) or not set(origin_contexts)<={'temperature'} or
                any(not isinstance(c,OriginContext) or c.to_dict()['kind']!=kind for kind,c in origin_contexts.items())):
            raise ValueError('explicit existing origin contexts required')
        request=dict(native_forecast=native_forecast,origin_contexts={k:c.to_dict() for k,c in origin_contexts.items()},
            inputs_available_by=inputs_available_by,input_snapshot_id=input_snapshot_id,source_receipt_sha256=source_receipt_sha256)
        if astro_source is not None:
            from .weather_astro import serialize_astro_source
            try:request['astro_source']=serialize_astro_source(astro_source,native_forecast=native_forecast)
            except (ValueError,TypeError,KeyError,AttributeError):astro_source=None
        if getattr(self,'_captured_inputs',None) is not None:
            prior=self._captured_inputs.to_dict()
            if (('astro_source' in prior)!=('astro_source' in request) or
                    any(prior[k]!=v for k,v in request.items())):raise ValueError('one original weather capture per owner required')
            return self._captured_inputs
        if self.clock()>instant(native_forecast['origin']):raise ValueError('weather selection after issue refused')
        provider=load_selected_publication_forecast(self.archive,native_forecast=native_forecast,astro_source=astro_source)
        native_source=_snapshot(_decode(native_forecast['source_original']))
        sources={}
        for source in publication_sources(provider):
            self._guard();pin=source['snapshot_sha256']
            sources[pin]=(native_source|{'snapshot_sha256':pin}) if pin==native_forecast['snapshot_sha256'] else self.archive.read(pin)
        self.verify()
        value=dict(schema=FROZEN_SCHEMA_V2 if astro_source is not None else FROZEN_SCHEMA,**request,provider=provider.to_dict(),source_originals=sources,
            captured_at=self.clock().isoformat(),authority=self._input_authority(),automatic_actuation=False)
        value['inputs_id']=identity(value)
        frozen=FrozenWeatherInputs(canonical(value))
        self.verify()
        if self.clock()>instant(native_forecast['origin']):raise ValueError('weather freeze completed after issue')
        self._captured_inputs=frozen
        return frozen

    def prepare_near_term_inputs(self,frozen):
        """Unissued early temperature points from this same captured selection.

        This is numerical preparation after issue, not another source capture.
        A thermal consumer still needs an explicit derived-product contract.
        """
        from .phased_weather import PhasedWeather
        if not isinstance(frozen,FrozenWeatherInputs):raise ValueError('original frozen weather inputs required')
        session=getattr(self,'_phased_inputs',None)
        if session is None:
            session=PhasedWeather(self,frozen)
            if getattr(self,'_prepared_inputs',None) is not None:session.adopt_completed(self.product)
            self._phased_inputs=session
        elif session.frozen.content!=frozen.content:raise ValueError('one original staged weather input required')
        return session.near()

    def prepare_inputs(self,frozen):
        """Prepare capable weather from frozen inputs without a thermal plan.

        This returns private preparation, not a publication receipt. Serving and
        retention still belong to the existing common writer. A changed selected
        authority is a refusal, never permission to substitute newer models.
        """
        if not isinstance(frozen,FrozenWeatherInputs):raise ValueError('original frozen weather inputs required')
        self.verify();value=frozen.to_dict();origin=instant(value['native_forecast']['origin'])
        if not origin<=self.clock()<origin+timedelta(seconds=85):raise ValueError('original weather publication opportunity elapsed or future')
        if value['authority']!=self._input_authority():raise ValueError('frozen selected weather authority changed')
        prior=getattr(self,'_prepared_inputs',None)
        if prior is not None:
            if prior['inputs_id']!=value['inputs_id']:raise ValueError('one frozen weather preparation per owner required')
            return loads(canonical(prior))
        provider=_frozen_provider(value);contexts=_restore_origin_contexts(value['origin_contexts'])
        def source_reader(pin):
            self._guard()
            if pin not in value['source_originals']:raise ValueError('uncaptured weather source refused')
            return loads(canonical(value['source_originals'][pin]))
        phased=getattr(self,'_phased_inputs',None)
        if phased is None:self.product=self.owner.prepare(origin,provider,origin_contexts=contexts,source_reader=source_reader)
        else:
            if phased.frozen.content!=frozen.content:raise ValueError('one original staged weather input required')
            self.product=phased.complete()
        self.verify();computed=self.clock().isoformat()
        view=build_weather_view(provider=provider,native_forecast=value['native_forecast'],production=self.product,
            production_available_by=value['inputs_available_by'],input_snapshot_id=value['input_snapshot_id'],
            computed_at=computed,available_at=computed,valid_until=(origin+timedelta(minutes=15)).isoformat(),compact_lineage=True)
        prepared=dict(schema='earthship-independent-weather-preparation/v1',inputs_id=value['inputs_id'],
            input_snapshot_id=value['input_snapshot_id'],source_receipt_sha256=value['source_receipt_sha256'],
            weather=view,production=self.product.to_dict(),automatic_actuation=False)
        prepared['preparation_id']=identity(prepared)
        self.verify()
        if not origin<=self.clock()<origin+timedelta(seconds=85):raise ValueError('original weather preparation completed outside opportunity')
        self._prepared_inputs=loads(canonical(prepared))
        return loads(canonical(prepared))

    def original_inputs(self,frozen,prepared,*,input_snapshot,source_receipt,input_retention):
        """Build original custody for this owner's independent preparation.

        This neither writes storage nor confirms a publication. The common
        writer retains and publishes it only after its source replay/lease gate.
        """
        from .weather_originals import validate_weather_original
        if not isinstance(frozen,FrozenWeatherInputs):raise ValueError('original frozen weather inputs required')
        self.verify();value=frozen.to_dict()
        if not isinstance(prepared,dict) or prepared!=getattr(self,'_prepared_inputs',None) or prepared['inputs_id']!=value['inputs_id']:
            raise ValueError('this owner original weather preparation required')
        view=prepared['weather']
        evidence=dict(schema='earthship-cycle-weather-original/v2',weather_id=view['weather_id'],
            input_snapshot_id=value['input_snapshot_id'],source_receipt_sha256=value['source_receipt_sha256'],
            source_receipt=source_receipt,input_snapshot=input_snapshot,frozen_inputs=value,input_retention=input_retention,
            native_forecast=value['native_forecast'],provider=value['provider'],production=prepared['production'],
            production_available_by=value['inputs_available_by'],
            configuration_originals={str(p):original[0].decode() for p,(original,_) in self.files.items()},
            configuration_sha256s={str(p):sha256(original[0]).hexdigest() for p,(original,_) in self.files.items()},
            numerical_policy=self.owner.policy,runtime_manifest=cycle_weather_runtime(),automatic_actuation=False)
        evidence['evidence_id']=identity(evidence)
        validate_weather_original(evidence,view);self.verify()
        return loads(canonical(evidence))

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


def make_parent(cycle, weather, thermal):
    from .common_thermal_weather import PARENT_SCHEMA, validate_parent
    from .phased_weather import _slice
    if type(cycle) is not CycleWeather:
        raise ValueError('genuine common weather owner required')
    prefix = cycle.prepare_near_term_inputs(weather)
    session = cycle._phased_inputs
    session._check()
    body = session._stages[0]
    if body['provider_snapshot_sha256'] == session.provider.to_dict()['provider_snapshot_sha256']:
        provider = session.provider.to_dict()
    else:
        keys = list(dict.fromkeys(key for _, _, key in session._near))
        provider = _slice(session.provider, [session._representatives[key] for key in keys], 'near_thermal_brackets').to_dict()
    parent = dict(schema=PARENT_SCHEMA, thermal_inputs_id=thermal.to_dict()['inputs_id'],
        prefix=prefix, provider=provider, production=body, numerical_policy=cycle.owner.policy,
        runtime_manifest=session.value['authority']['runtime_manifest'],
        solar_policy='unchanged_native_ending_hour_horizontal_mean', automatic_actuation=False)
    parent['parent_id'] = identity(parent)
    validate_parent(parent, thermal, weather)
    session._check()
    return loads(canonical(parent))
