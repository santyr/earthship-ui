"""Near-first evaluation through unchanged selected weather kernels.

Evaluation slices are explicitly derived, never represented as original archive
selections or issued forecasts. Completion restores the literal original full
product. Thermal consumption of the early points requires its own versioned
parent contract; this module grants no publication or model authority.
"""
from datetime import timedelta
from .codec import canonical,loads,identity
from .state_fields import clock
from weather_learning.provider import ProviderSnapshot


def _profiles(value):
    result=[('extended',value,value.get('extended_status',value['status']))]
    if 'near_term' in value:result.append(('nearTerm',value['near_term'],value['near_term']['status']))
    return result


def _key(source,hour):
    return identity(dict(source_sha256=source,at=clock(hour['at']).isoformat(),temperature=hour['temp_f'],wind=hour['wind_mph']))


def _slice(provider,representatives,scope):
    value=provider.to_dict();parent=value.pop('provider_snapshot_sha256')
    for profile,body,_ in _profiles(value):
        if profile=='nearTerm':
            original=body.pop('provider_snapshot_sha256')
            body.update(schema='earthship-weather-evaluation-slice/v1',evaluation_parent_sha256=original,evaluation_scope=scope)
        body['hours']=[hour for p,hour in representatives if p==profile]
        status='AVAILABLE' if body['hours'] else 'NOT_EVALUATED'
        if profile=='extended' and 'extended_status' in body:body['extended_status']=status
        else:body['status']=status
        if profile=='nearTerm':body['provider_snapshot_sha256']=identity(body)
    value.update(schema='earthship-weather-evaluation-slice/v1',evaluation_parent_sha256=parent,evaluation_scope=scope)
    value['provider_snapshot_sha256']=identity(value)
    obj=object.__new__(ProviderSnapshot);object.__setattr__(obj,'_raw',canonical(value))
    return obj


class PhasedWeather:
    """One frozen owner/opportunity, sticky failures and one evaluation per key."""
    def __init__(self,cycle,frozen):
        from .weather_selection import CycleProductionSelection
        from .frozen_weather import FrozenWeatherInputs, frozen_provider, restore_origin_contexts
        if type(cycle.owner) is not CycleProductionSelection or type(frozen) is not FrozenWeatherInputs:
            raise ValueError('original selected weather owner and frozen inputs required')
        self.cycle=cycle;self.frozen=frozen;self.value=frozen.to_dict()
        self.origin=clock(self.value['native_forecast']['origin'])
        self.provider=frozen_provider(self.value);self.contexts=restore_origin_contexts(self.value['origin_contexts'])
        self._failure=None;self._current=None;self._stages=[];self._evaluated={};self._prefix=None;self._final=None
        self._logical=[]
        for profile,body,status in _profiles(self.provider.to_dict()):
            if status=='AVAILABLE':
                for hour in body['hours']:self._logical.append((profile,hour,_key(body['source']['snapshot_sha256'],hour)))
        if len(self._logical)>672:raise ValueError('bounded original weather evaluation required')
        # Public weather prefers the near profile. Preserve all interpolation
        # brackets, including the first hourly point after origin + 24 hours.
        available={p for p,_,_ in self._logical};preferred='nearTerm' if 'nearTerm' in available else 'extended'
        end=self.origin+timedelta(hours=24);ceil=end.replace(minute=0,second=0,microsecond=0)
        if ceil<end:ceil+=timedelta(hours=1)
        self._near=[row for row in self._logical if row[0]==preferred and self.origin<clock(row[1]['at'])<=ceil]
        self._representatives={}
        for profile,hour,key in [*self._near,*self._logical]:self._representatives.setdefault(key,(profile,hour))
        self._check()

    def adopt_completed(self,product):
        """Project an already owned full result, without evaluating it again."""
        self._check();body=product.to_dict();prepared=getattr(self.cycle,'_prepared_inputs',None)
        if (prepared is None or prepared['inputs_id']!=self.value['inputs_id'] or prepared['production']!=body or
                body['provider_snapshot_sha256']!=self.provider.to_dict()['provider_snapshot_sha256']):
            raise ValueError('this owner completed original weather preparation required')
        self.cycle.owner.verify(product)
        rows={(r['profile'],r['kind'],r['at']):r for r in body['rows']}
        expected={(p,kind,hour['at']) for p,hour,_ in self._logical for kind in ('temperature','wind')}
        if set(rows)!=expected or len(rows)!=len(body['rows']):raise ValueError('complete original weather row coverage required')
        for profile,hour,key in self._logical:
            for kind in ('temperature','wind'):
                row=rows[profile,kind,hour['at']];old=self._evaluated.get((key,kind))
                if old is not None and {k:v for k,v in old.items() if k not in ('at','profile')}!={k:v for k,v in row.items() if k not in ('at','profile')}:
                    raise ValueError('same original point has conflicting numerical results')
                self._evaluated[key,kind]=row
        self._current=self._final=product;self._stages=[body];self._check()

    def _check(self):
        if self._failure is not None:raise self._failure
        self.cycle.verify()
        if self._current is not None:self.cycle.owner.verify(self._current)
        if self.value['authority']!=self.cycle._input_authority():raise ValueError('original staged weather authority changed')
        if not self.origin<=self.cycle.clock()<self.origin+timedelta(seconds=85):
            raise ValueError('original staged weather opportunity elapsed or future')

    def _evaluate(self,keys,scope):
        self._check();keys=list(dict.fromkeys(keys))
        if any((key,'temperature') in self._evaluated for key in keys):raise ValueError('weather point reevaluation refused')
        chosen=[self._representatives[key] for key in keys]
        slots={(p,h['at']):key for key,(p,h) in zip(keys,chosen)}
        selection=_slice(self.provider,chosen,scope)
        def source(pin):
            self.cycle._guard()
            if pin not in self.value['source_originals']:raise ValueError('uncaptured weather source refused')
            return loads(canonical(self.value['source_originals'][pin]))
        product=self.cycle.owner.prepare(self.origin,selection,origin_contexts=self.contexts,source_reader=source)
        self._current=product;body=product.to_dict()
        actual={}
        for row in body['rows']:
            key=slots[row['profile'],row['at']]
            original_profile,original_hour=self._representatives[key]
            if _key(row['source_sha256'],original_hour)!=key:raise ValueError('same original evaluation source required')
            slot=(key,row['kind'])
            if slot in actual:raise ValueError('duplicate original evaluation result refused')
            actual[slot]=row
        if set(actual)!={(key,kind) for key in keys for kind in ('temperature','wind')}:
            raise ValueError('complete original weather evaluation slice required')
        self._evaluated.update(actual);self._stages.append(body);self._check()

    def near(self):
        try:
            self._check()
            if self._prefix is not None:return loads(self._prefix)
            keys=[key for _,_,key in self._near]
            missing=[key for key in keys if (key,'temperature') not in self._evaluated]
            if missing or not self._stages:self._evaluate(missing,'near_thermal_brackets')
            points=[];expiries=[]
            for profile,hour,key in self._near:
                row=self._evaluated[key,'temperature'];prediction=row['prediction']
                points.append(dict(at=hour['at'],profile=profile,value_f=row['raw_presentation_value'] if prediction is None else prediction['point_estimate']*9/5+32,
                    source_sha256=row['source_sha256'],model_sha256=None if prediction is None else prediction['model_sha256'],
                    admission_sha256=None if prediction is None else prediction['admission_sha256'],reason=row['reason']))
                if prediction is not None:
                    admission=self._stages[0]['admissions'][prediction['bundle_sha256']];expiries.append(clock(admission['valid_until']))
            at=self.cycle.clock().isoformat()
            result=dict(schema='earthship-common-weather-temperature-prefix/v1',inputs_id=self.value['inputs_id'],
                input_snapshot_id=self.value['input_snapshot_id'],source_receipt_sha256=self.value['source_receipt_sha256'],
                provider_sha256=self.provider.to_dict()['provider_snapshot_sha256'],origin=self.origin.isoformat(),computed_at=at,
                inputs_available_by=self.value['inputs_available_by'],valid_until=min([self.origin+timedelta(minutes=15),*expiries]).isoformat(),
                points=points,issued=False,automatic_actuation=False)
            result['prefix_id']=identity(result);self._check();self._prefix=canonical(result)
            return loads(self._prefix)
        except BaseException as error:self._failure=error;raise

    def complete(self):
        try:
            self._check()
            if self._final is not None:return self._final
            missing=[key for key in self._representatives if (key,'temperature') not in self._evaluated]
            if missing or not self._stages:self._evaluate(missing,'remaining_unique_points')
            result=loads(canonical(self._stages[0]));result.pop('issue_sha256')
            for stage in self._stages[1:]:
                for name in ('model_originals','admissions','origin_contexts','withheld'):
                    if stage[name]!=result[name]:raise ValueError('same original staged weather owners and contexts required')
                for pin,source in stage['source_originals'].items():
                    if pin in result['source_originals'] and result['source_originals'][pin]!=source:raise ValueError('original staged weather source differs')
                    result['source_originals'][pin]=source
            result['provider_snapshot_sha256']=self.provider.to_dict()['provider_snapshot_sha256']
            result['rows']=[dict(self._evaluated[key,kind],profile=profile,at=hour['at'])
                for profile,hour,key in self._logical for kind in ('temperature','wind')]
            result['issue_sha256']=identity(result)
            self._final=self.cycle.owner.restore_preparation(result);self._current=self._final
            self._check();return self._final
        except BaseException as error:self._failure=error;raise
