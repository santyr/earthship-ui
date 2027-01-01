"""One registered selection and execution binding for phased and full evaluation."""
from hashlib import sha256
from pathlib import Path
from .codec import canonical, identity
from .state_fields import clock as instant
from weather_learning.production_worker import runtime_manifest
from weather_learning.production_selection import ProductionSelection
from weather_learning.production_forecast import prepare_production_forecast


def cycle_weather_runtime():
    root=Path(__file__).resolve().parent.parent
    names=('household/cycle_weather.py','household/frozen_weather.py','household/weather_selection.py',
        'household/state_pointer.py','household/state_confirmation.py',
        'household/state_confirmation_writer.py','household/state_outcome_checkpoint.py','household/state_outcome_store.py','household/weather_astro.py','household/phased_weather.py','household/common_thermal_weather.py','household/weather_originals.py','household/weather_blob_storage.py','household/weather_score_targets.py','household/weather_production_view.py','household/weather_view.py',
        'household/state_cycle.py','household/state_publication.py','household/state_storage.py','household/state_fields.py',
        'household/state_sources.py','household/codec.py','component_household_worker.py')
    return {**runtime_manifest(),**{'openhab/scripts/'+n:sha256((root/n).read_bytes()).hexdigest() for n in names}}


class CycleProductionSelection(ProductionSelection):
    """Shared-cycle state around the genuine released registered-model owner.

    The released constructor and all of its source/profile/model/admission checks
    remain mandatory. This separately pinned coordinator adds no model authority.
    """
    def __init__(self,path,*,expected_sha256,archive,site,clock,guard):
        self._verification_refusal=None
        super().__init__(path,expected_sha256=expected_sha256,archive=archive,site=site,clock=clock,guard=guard)

    def _checked(self,operation):
        if self._verification_refusal is not None:raise self._verification_refusal
        try:return operation()
        except Exception as error:
            self._verification_refusal=error
            raise

    def _guard(self):return self._checked(self.guard)

    def _selection(self):return self._checked(super()._selection)

    def verify(self,product=None):
        original=super().verify
        return self._checked(lambda:original(product))

    def prepare(self,decision,provider,*,origin_contexts=None,source_reader=None):
        from weather_learning.probabilistic_issue import OriginContext,wind_context
        if origin_contexts is not None and (not isinstance(origin_contexts,dict) or not set(origin_contexts)<={'temperature'} or
                any(not isinstance(c,OriginContext) or c.to_dict()['kind']!=kind for kind,c in origin_contexts.items())):
            raise ValueError('explicit original cycle temperature contexts required')
        if source_reader is not None and not callable(source_reader):raise ValueError('explicit frozen source reader required')
        self.verify();contexts=dict(self.contexts if origin_contexts is None else origin_contexts,wind=wind_context(decision=decision))
        product=prepare_production_forecast(provider=provider,read_source=self.archive.read if source_reader is None else source_reader,contexts=contexts,models=self._models,
            policy=self.policy,authorize=self.authorize,guard=self._guard)
        self._remember_preparation(product);self.verify(product);return product

    def _remember_preparation(self,product):
        body=product.to_dict();used={r['prediction']['admission_sha256'] for r in body['rows'] if r['prediction'] is not None}
        if not used<={a['admission_sha256'] for _,a in self._models}:raise ValueError('original selected prediction admission required')
        self._prepared=body['issue_sha256']
        self._used_expiries={a['admission_sha256']:instant(a['valid_until']) for _,a in self._models if a['admission_sha256'] in used}

    def restore_preparation(self,body):
        """Bind a custody-validated original product without inference or issue."""
        from weather_learning.production_forecast import ProductionForecast,SCHEMA
        self.verify()
        if (not isinstance(body,dict) or body.get('schema')!=SCHEMA or body.get('issued') is not False or
                body.get('automatic_actuation') is not False or body.get('issue_sha256')!=identity({k:v for k,v in body.items() if k!='issue_sha256'}) or
                body.get('model_originals')!={b.to_dict()['bundle_sha256']:b.to_dict() for b,_ in self._models} or
                body.get('admissions')!={b.to_dict()['bundle_sha256']:a for b,a in self._models}):
            raise ValueError('original selected weather preparation required')
        product=object.__new__(ProductionForecast);object.__setattr__(product,'_raw',canonical(body))
        self._remember_preparation(product);self.verify(product);return product

    def retain(self,product,provider,attempt,result):
        raise ValueError('common weather publication belongs to the shared state owner')
