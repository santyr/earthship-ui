"""Check complete execution observations for one original publication at a time."""

from household.codec import canonical, identity
from household.state_fields import DIGEST, clock
from household.state_monitoring import EXECUTION_REPORT_MAX_BYTES, EXECUTION_REPORT_MAX_NODES


def _require(condition):
    if not condition:
        raise ValueError('complete consistent forecast execution observation required')


def _number(n):
    _require(type(n) is int and 0 <= n < 2**63)
    return n


def review_issue(row):
    """Caller binds state_id, forecast_bundle_id and origin to the original state.

    Counts apply only inside one worker's numerical graph. A new opportunity
    can legitimately evaluate the same dependencies again.
    """
    h = row['shared_execution_health']
    _require(len(canonical(h)) <= EXECUTION_REPORT_MAX_BYTES)
    _require(h['schema'] == 'earthship-worker-execution-observation/v1'
             and h['status'] == 'observed' and h['automatic_actuation'] is False)
    _require(h['report_id'] == identity({k: v for k, v in h.items() if k != 'report_id'}))
    for name in ('state_id', 'forecast_bundle_id'):
        _require(isinstance(row[name], str) and DIGEST.fullmatch(row[name])
                 and h['references'][name] == row[name])
    op = h['opportunity']
    _require(op['schema'] == 'earthship-forecast-opportunity-health/v1'
             and op['automatic_actuation'] is False and clock(op['origin']) == clock(row['origin']))
    num = op['numerical']
    _require(num['schema'] == 'earthship-numerical-execution-health/v1'
             and num['scope'] == 'this_process_cache_graph_calls'
             and num['node_details_truncated'] is False and num['counters_saturated'] is False
             and _number(num['node_events_without_detail']) == 0)
    nodes, c = num['nodes'], num['counts']
    _require(0 < len(nodes) <= EXECUTION_REPORT_MAX_NODES)
    _require(_number(num['node_records_retained']) == _number(num['node_records_included']) == len(nodes))
    for value in c.values():
        _number(value)
    _require(c['graph_calls'] == c['graph_completed'] > 0
             and c['graph_aborted'] == c['guard_refusals'] == c['inference_aborted'] == 0)
    keys = set()
    for node in nodes:
        key = node['numerical_key']
        _require(isinstance(key, str) and DIGEST.fullmatch(key) and key not in keys)
        keys.add(key)
        _require(node['inference_attempts'] == node['inference_completed'] + node['inference_failed'])
        _require(node['inference_attempts'] > 0)
    for field in ('inference_attempts', 'inference_completed', 'inference_failed',
                  'inference_aborted', 'cache_hits'):
        _require(sum(_number(node[field]) for node in nodes) == c[field])
    _require(c['node_visits'] == c['inference_attempts'] + c['cache_hits'] + c['missing_dependencies'])
    return dict(keys=len(keys), attempts=c['inference_attempts'], hits=c['cache_hits'],
                repeat_attempts=c['inference_attempts'] - len(keys), completed=c['inference_completed'],
                failed=c['inference_failed'], missing=c['missing_dependencies'],
                calls=c['graph_calls'], elapsed_ns=c['elapsed_ns'])
