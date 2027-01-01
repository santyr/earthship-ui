"""Bounded numerical DAG; cache keys contain consumed dependencies only.

Adapters are explicitly supplied by the selected cycle, never imported or chosen
from HTTP/UI requests. Pass an independent cache for numerical audit replay.
"""
from .codec import canonical,loads,identity


# Allow two full 16 MiB thermal input envelopes per opportunity. Small
# products share the same allowance. Keys and observations have separate caps.
MAX_NUMERICAL_CACHE_BYTES = 32 * 1024**2
MAX_NUMERICAL_CACHE_ENTRIES = 1024

# A withheld node has no 'value' envelope and never enters the dependency
# context. This record is scoped to one opportunity, just like successes.
_FAILED = canonical({'reason': 'model_evaluation_failed'})


class NumericalCacheExhausted(ValueError):
    """Abort this opportunity when its shared result storage is full."""


def _check_cache_capacity(cache, *, added_bytes=0, added_entries=0):
    if isinstance(cache, NumericalCache):
        added_entries += cache.component_entries
        added_bytes += cache.component_bytes
    if len(cache) + added_entries > MAX_NUMERICAL_CACHE_ENTRIES:
        raise NumericalCacheExhausted('bounded inference cache exhausted')
    if added_bytes + sum(map(len, cache.values())) > MAX_NUMERICAL_CACHE_BYTES:
        raise NumericalCacheExhausted('numerical cache byte budget exhausted')


class NumericalCache(dict):
    """Process-local numerical cache with bounded execution observations.

    Counters describe calls through this graph only. They do not establish API
    traffic, source acquisition, scientific skill or operations in other caches.
    Clearing cached values preserves observations; a new opportunity starts a
    new observation scope. Numerical values and keys retain the dict contract.
    """
    _LIMIT = 2**63 - 1
    _COUNTERS = ('graph_calls', 'graph_completed', 'graph_aborted', 'guard_refusals',
                 'node_visits', 'missing_dependencies', 'cache_hits',
                 'inference_attempts', 'inference_completed', 'inference_failed',
                 'inference_aborted', 'elapsed_ns')

    def __init__(self):
        super().__init__()
        self.component_entries = self.component_bytes = 0
        self._counts = dict.fromkeys(self._COUNTERS, 0)
        self._nodes = {}
        self._node_events_without_detail = 0
        self._saturated = False

    def charge_components(self, *, entries, storage_bytes):
        """Charge typed, opportunity-local blocks against the same graph budget.

        This is a cumulative charge until the whole opportunity is discarded.
        Clearing just the byte dictionary cannot free a typed block.
        """
        if type(storage_bytes) is not int or storage_bytes <= 0 or type(entries) is not int or entries not in (0, 1):
            raise ValueError("bounded component charge required")
        _check_cache_capacity(self, added_entries=entries, added_bytes=storage_bytes)
        self.component_entries += entries
        self.component_bytes += storage_bytes

    def _count(self, name, amount=1):
        total = self._counts[name] + amount
        if total > self._LIMIT:
            self._saturated = True
        self._counts[name] = min(self._LIMIT, total)

    def _node(self, key, model, event):
        self._count(event)
        if key not in self._nodes:
            if len(self._nodes) >= 1024:
                if self._node_events_without_detail == self._LIMIT:self._saturated = True
                self._node_events_without_detail = min(self._LIMIT, self._node_events_without_detail + 1)
                return
            # Numerical model identities are normally strings. Keep unsupported
            # identities explicitly unknown rather than expanding arbitrary data.
            def label(value):
                return value if isinstance(value, str) and len(value) <= 256 else None
            self._nodes[key] = dict(numerical_key=key, model_id=label(model['model_id']),
                runtime_id=label(model.get('runtime_id')),
                **dict.fromkeys(('cache_hits', 'inference_attempts', 'inference_completed',
                                 'inference_failed', 'inference_aborted'), 0))
        record = self._nodes[key]
        if record[event] == self._LIMIT:
            self._saturated = True
        else:
            record[event] += 1

    def observations(self, *, maximum_nodes=1024):
        """Detached observation only: no guard, clock, model or source call."""
        if type(maximum_nodes) is not int or not 0 <= maximum_nodes <= 1024:
            raise ValueError('bounded observation detail count required')
        keys = sorted(self._nodes)[:maximum_nodes]
        return dict(schema='earthship-numerical-execution-health/v1',
            scope='this_process_cache_graph_calls', counts=dict(self._counts),
            nodes=[dict(self._nodes[k]) for k in keys],
            node_records_retained=len(self._nodes), node_records_included=len(keys),
            node_details_truncated=len(keys)<len(self._nodes),
            node_events_without_detail=self._node_events_without_detail,
            counters_saturated=self._saturated, cache_entries=len(self),
            elapsed_clock='monotonic_perf_counter_ns',
            elapsed_scope='graph_calls_including_guards_and_cache_reads',
            api_fetch_count=None, source_query_count=None,
            scientific_performance='requires_matched_mature_outcomes',
            automatic_actuation=False)


class ForecastOpportunity:
    """One caller-guarded issue/cache, independent of any specialist model.

    The existing coordinator owns the source/resource guard. This object grants
    no model selection, source acquisition, publication or equipment authority.
    """
    def __init__(self,*,clock,guard):
        if not callable(clock) or not callable(guard):raise ValueError('explicit shared forecast clock and source guard required')
        self.clock=clock;self.guard=guard;self.origin=None;self.numerical_cache=NumericalCache();self._verification_refusal=None
        self.verify()

    def bind(self,origin):
        from .evidence import utc
        origin=utc(origin)
        if self.origin is not None and self.origin!=origin:raise ValueError('one original shared forecast opportunity required')
        self.origin=origin;self.verify()

    def observations(self, *, maximum_nodes=1024):
        """Current process observations, without refreshing eligibility or clocks."""
        return dict(schema='earthship-forecast-opportunity-health/v1',
            origin=None if self.origin is None else self.origin.isoformat(),
            verification_status='refused' if self._verification_refusal is not None else 'not_currently_rechecked',
            verification_failure_type=None if self._verification_refusal is None else type(self._verification_refusal).__name__,
            numerical=self.numerical_cache.observations(maximum_nodes=maximum_nodes),
            persistence='process_local_resets_on_new_opportunity', automatic_actuation=False)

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
    metrics = cache if isinstance(cache, NumericalCache) else None
    if metrics is None:
        return _evaluate_forecast_products(selected_inputs=selected_inputs, initial_state=initial_state,
            scenarios=scenarios, configuration=configuration, models=models, cache=cache, guard=guard, metrics=None)
    from time import perf_counter_ns
    started = perf_counter_ns()
    metrics._count('graph_calls')
    def measured_guard():
        try:
            return guard()
        except BaseException:
            metrics._count('guard_refusals')
            raise
    try:
        result = _evaluate_forecast_products(selected_inputs=selected_inputs, initial_state=initial_state,
            scenarios=scenarios, configuration=configuration, models=models, cache=cache,
            guard=measured_guard, metrics=metrics)
    except BaseException:
        metrics._count('graph_aborted')
        raise
    else:
        metrics._count('graph_completed')
        return result
    finally:
        metrics._count('elapsed_ns', max(0, perf_counter_ns() - started))


def _evaluate_forecast_products(*,selected_inputs,initial_state,scenarios,configuration,models,cache,guard,metrics):
    if not isinstance(scenarios,list) or not 1<=len(scenarios)<=8 or len(models)>32:raise ValueError('bounded numerical graph required')
    _check_cache_capacity(cache)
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
                if metrics is not None:metrics._count('node_visits')
                if any(dep not in context for dep in m['dependencies']):
                    if metrics is not None:metrics._count('missing_dependencies')
                    outputs[name]={'status':'unavailable','reason':'required_dependency_unavailable','value':None};continue
                dependencies={key:context[key] for key in m['dependencies']}
                key=identity({'model_id':m['model_id'],'runtime_id':m.get('runtime_id'),'dependencies':dependencies})
                if key not in cache:
                    _check_cache_capacity(cache, added_entries=1)
                    if metrics is not None:metrics._node(key,m,'inference_attempts')
                    try:
                        value=m['evaluate'](loads(canonical(dependencies)))
                        # Freeze results so a later adapter cannot edit cached ancestors.
                        encoded=canonical({'value':value})
                    except NumericalCacheExhausted:
                        if metrics is not None:metrics._node(key,m,'inference_aborted')
                        raise
                    except (ValueError,ArithmeticError):
                        if metrics is not None:metrics._node(key,m,'inference_failed')
                        # A model failure only withholds its descendants. Source,
                        # deadline and admission refusals must abort the graph.
                        encoded = _FAILED
                    except BaseException:
                        if metrics is not None:metrics._node(key,m,'inference_aborted')
                        raise
                    else:
                        if metrics is not None:metrics._node(key,m,'inference_completed')
                    guard()
                    # A model may evaluate another graph against this same cache.
                    # Recount after it returns, before publishing the new entry.
                    previous = cache.get(key, b'')
                    _check_cache_capacity(cache, added_bytes=len(encoded)-len(previous),
                                          added_entries=int(key not in cache))
                    cache[key]=encoded
                elif metrics is not None:metrics._node(key,m,'cache_hits')
                if cache[key] == _FAILED:
                    outputs[name] = dict(status='unavailable', reason='model_evaluation_failed', value=None)
                    continue
                value=loads(cache[key])['value'];context[name]=value
                outputs[name]={'status':'available','reason':None,'value':value,'numerical_key':key}
            if not progressed:raise ValueError('cyclic numerical graph refused')
        result[sid]=outputs
    return result
