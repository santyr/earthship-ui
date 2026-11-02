"""Bounded numerical DAG; cache keys contain consumed dependencies only.

Adapters are explicitly supplied by the selected cycle, never imported or chosen
from HTTP/UI requests. Pass an independent cache for numerical audit replay.
"""
from .codec import canonical,loads,identity


class ForecastOpportunity:
    """One caller-guarded issue/cache, independent of any specialist model.

    The existing coordinator owns the source/resource guard. This object grants
    no model selection, source acquisition, publication or equipment authority.
    """
    def __init__(self,*,clock,guard):
        if not callable(clock) or not callable(guard):raise ValueError('explicit shared forecast clock and source guard required')
        self.clock=clock;self.guard=guard;self.origin=None;self.numerical_cache={};self._verification_refusal=None
        self.verify()

    def bind(self,origin):
        from .evidence import utc
        origin=utc(origin)
        if self.origin is not None and self.origin!=origin:raise ValueError('one original shared forecast opportunity required')
        self.origin=origin;self.verify()

    def verify(self):
        from datetime import timedelta
        from .evidence import utc
        if self._verification_refusal is not None:raise self._verification_refusal
        try:
            self.guard()
            current=utc(self.clock())
            if self.origin is not None and not self.origin<=current<=self.origin+timedelta(seconds=85):
                raise ValueError('shared forecast opportunity expired or future')
            return True
        except Exception as error:
            self._verification_refusal=error
            raise

def evaluate_forecast_products(*,selected_inputs,initial_state,scenarios,configuration,models,cache,guard):
    if not isinstance(scenarios,list) or not 1<=len(scenarios)<=8 or len(models)>32:raise ValueError('bounded numerical graph required')
    result={}
    for scenario in scenarios:
        sid=scenario['scenario_id']
        if sid in result:raise ValueError('duplicate scenario')
        context={}
        for source in (selected_inputs,initial_state,configuration,scenario['inputs']):
            if set(context)&set(source):raise ValueError('implicit numerical input override refused')
            context.update(source)
        if set(context)&set(models):raise ValueError('model output cannot shadow selected input')
        outputs={};pending=dict(models)
        while pending:
            progressed=False
            for name,m in list(pending.items()):
                if any(dep in pending for dep in m['dependencies']):continue
                guard();progressed=True;del pending[name]
                if any(dep not in context for dep in m['dependencies']):
                    outputs[name]={'status':'unavailable','reason':'required_dependency_unavailable','value':None};continue
                dependencies={key:context[key] for key in m['dependencies']}
                key=identity({'model_id':m['model_id'],'runtime_id':m.get('runtime_id'),'dependencies':dependencies})
                if key not in cache:
                    if len(cache)>=1024:raise ValueError('bounded inference cache exhausted')
                    try:
                        value=m['evaluate'](loads(canonical(dependencies)))
                        # Freeze results so a later adapter cannot edit cached ancestors.
                        encoded=canonical({'value':value})
                    except (ValueError,ArithmeticError):
                        # A model failure only withholds its descendants. Source,
                        # deadline and admission refusals must abort the graph.
                        guard()
                        outputs[name]={'status':'unavailable','reason':'model_evaluation_failed','value':None};continue
                    guard()
                    cache[key]=encoded
                value=loads(cache[key])['value'];context[name]=value
                outputs[name]={'status':'available','reason':None,'value':value,'numerical_key':key}
            if not progressed:raise ValueError('cyclic numerical graph refused')
        result[sid]=outputs
    return result
