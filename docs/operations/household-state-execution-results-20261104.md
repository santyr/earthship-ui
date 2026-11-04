# Execution observations in existing worker results, 2026-11-04

The common/component worker now returns its measured opportunity counters in
`shared_execution_health`. Its existing `last-result.json` writer persists that
same report. Common source consumers with a preparation session also attach the
actual session's measurements after optional projection delivery. The change
adds no scheduler, writer, archive object or numerical producer.

Each observed report has a canonical `report_id`, the available original
state/bundle/handoff/receipt/emission references from that exact result and the
original opportunity origin. Aggregate graph/cache/inference/guard counts retain
their process-local measurement scope. Recorded guard refusal remains refused;
report generation never refreshes eligibility, acquisition or forecast expiry.
API and source-query counts remain unknown at this boundary. Monitoring grants
no model promotion, source selection or equipment authority.

Persistence includes at most 32 retained numerical-key details within **8 KiB**.
The report states the total retained node records, included records and explicit
truncation, while keeping the aggregate counts. This output truncation is separate
from events exceeding the cache's bounded in-memory detail capacity. Encoded
JSON bytes are checked, including escaped Unicode identity labels. The full
opportunity observation remains available in process without changing its cache.

The complete `last-result.json` checkpoint is bounded to the worker's existing
**16-KiB** metadata reservation. An oversized result refuses the monitor save
through the existing failure path. Source state, numerical originals, actual
publication result and retained forecast clocks remain unchanged. An observation
error returns an unavailable diagnostic with a bounded exception type. A later
checkpoint-save failure retains its actual publication/uncertainty status and
returns failure through the existing CLI behavior.

A newly recovering process reports only its own measured graph calls. Restoring
retained numerical outputs or confirming an already selected bundle cannot
manufacture the earlier process's inference counts. Existing `models_executed`
and publication flags retain their established meanings.

## Source verification

Private logs, test commands, closed source/fixture pins and qualification are in
`artifacts/shared-execution-results-20261104.local/`. The maintained checks cover
actual private component preparation and atomic result-file persistence;
confirmed/uncertain delivery; oversized/save-failed reports; byte/detail bounds;
detached no-clock/no-guard observations; source custody; actual shared PV/load
publication; retained output and new-interpreter recovery without inference.
Final checks pass **111** closed-copy unit cases, **26** closed-copy
restart/custody/monitoring cases and all **nine** independently admitted thermal
cases, for **146** distinct cases. The warm restart batch also passes 26 cases.
The retained disposable CLI proof passes and preserves an actual 1,665-byte
private checkpoint with a 1,315-byte execution report and independently verified
report identity. Its mocked component fixture executes zero graph calls; actual
shared PV/load publication separately checks positive measured inference counts.
A new interpreter restoring retained outputs checks zero new inference.

The first combined integration batch exceeded the existing 90-second scope
limit. Its terminal timeout remains separate from the split final checks. The
initial cold thermal copy refused its missing Java geometry source; the final
1,591-file thermal source/fixture copy includes that original byte pin. The
1,590-file core copy and final thermal copy both match their current originals.
No source guard was bypassed for these setup repairs.

## Production and remaining S20 gates

This source has not been selected in production. Production observation/persisted
counter acceptance needs a coherent signed runtime/profile package and its
normal release qualification. The existing result owner and all original
resource/equipment limits remain authoritative. Worker exceptions before any
result, full API/queue/resource instrumentation, train/serve and support drift,
source epoch/coverage/late-outcome alarms and the full S00 comparison remain
open requirements. Complete S20/S21 and all original plan gates remain open.
