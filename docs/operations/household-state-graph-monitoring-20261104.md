# Shared numerical execution observations, 2026-11-04

S20 requires measured recomputation, lineage, quality and resource reporting.
The existing state/archive health reports do not observe actual numerical graph
execution. `ForecastOpportunity` now owns a `NumericalCache`, preserving the
dictionary value/key contract and adding bounded process-local observations at
`evaluate_forecast_products`. Other supplied plain dictionaries retain their
existing behavior and do not acquire fabricated execution history.

The report counts graph calls/completions/aborts, visited nodes, unavailable
dependencies, actual cache hits, inference attempts, completed result encoding,
model failures, propagated failures and guard refusals. Per-key details retain
the actual numerical key and bounded model/runtime identities. A completed
inference can still fail its subsequent guard and never enter the cache; this
is distinct from a model failure. Both the original exception object and guard
sequence survive instrumentation. Source/deadline guards still run on hits.

Elapsed time is the sum of monotonic `perf_counter_ns` durations of observed
graph calls, including guards and cache reads. Nested calls, if any, contribute
to each enclosing duration; this is not unique worker latency, CPU time, queue
wait or an admission/resource measurement. API fetches and source query counts
remain null because this boundary does not observe them. Scientific performance
still requires matched mature outcomes. No control or promotion follows.

Detailed records are capped at 1,024 keys and identity labels at 256 characters;
unsupported labels remain unknown. Once detail capacity is reached, aggregate
counts continue and omitted **events** are counted explicitly. Counters saturate
at a signed 64-bit ceiling with an explicit saturation flag. Clearing cached
values preserves the measurement scope; creating a new opportunity or process
starts new counters. `observations()` returns detached metadata without calling
models, source guards or operational clocks. Opportunity observations retain
the original origin and recorded refusal type without claiming current health.

The maintained cases compare exact result bytes, numerical keys/cache contents
and guard ordering against plain-cache execution. They exercise independent
replay, scenario reuse, changed consumed inputs, missing dependencies, model
and process exceptions, post-model refusal, detached reads, process restart,
metadata capacity and saturation. Actual common specialist fixtures also verify
that repeated PV/load work produces cache hits and no additional model calls.

## Verification and remaining integration

Final test and source pins are retained in
`artifacts/shared-graph-monitoring-20261104.local/`. Setup failures and a combined
batch stopped by the existing 90-second systemd ceiling remain separate from
final passing runs. The 97-check core batch and two subtests pass in both
the working tree (53.24 seconds) and closed copy (53.50 seconds).
Closed-copy setup includes the original tracked JSON
fixtures and protocol/policy documents needed by transitive test imports.

The weather-restart fixture's invented `synthetic.py` runtime fails the current
namespace guard under both the parent graph and instrumented graph. The fixture
now recompiles its synthetic receipt against a literal staged source in the
supported `openhab/` namespace. Its earlier `verify_runtime_files` stub is
removed, so restart runs the real original byte/deployment guard. Synthetic
model/release selection remains explicit; this is not production decoder
qualification. The repaired fixture and nine dedicated custody cases pass in the working
tree. The final closed-copy restart/custody/monitoring batch passes all **26**
cases in 32.49 seconds. The original missing-fixture and baseline failures
remain retained as separate evidence.

This instrumentation is source work. It has not been selected in production,
added to production result persistence or used as a model-skill measurement.
Operational report persistence/alarms, API and queue counts, support and
train/serve drift policies, mature-outcome/coverage reporting, source epoch
alarms and measured rollout/restart/load comparison to S00 remain mandatory.
Full S20, S21 retirement and all remaining original plan gates remain open.

A separate read-only HTTP observation at 23:09:21 UTC confirms the existing
production state and daily-PV endpoints return 200 with identical selected
state/bundle identities. The state published at 23:01:13 UTC contains nine
current non-unavailable products. That dated observation proves neither
continuous availability nor deployment/acceptance of these new counters.
