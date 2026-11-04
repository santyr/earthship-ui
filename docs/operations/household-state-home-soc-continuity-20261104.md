# Home SoC continuity

Source commit `1226a35` retains the most recent valid atomic SoC receipt in the
mounted Home component. Missing, invalid, expired or unhealthy acquisition updates
do not remove its percentage or gauge arc. A newer valid update resumes the live
value. There is no added visible status label, as requested by the owner.
The accessible chart description distinguishes a held value; the hover title
retains its original receipt time. Before any valid sample, the gauge remains
unavailable. Memory is local to the mounted component, not persisted across
reloads. No synthetic observation or renewed expiry is created.

The existing freshness function remains strict for alerts and other callers.
Home's sparkline receives only the fresh value, so a held percentage does not
create a new chart sample. Neither energy modeling nor acquisition changes.

Nine focused tests passed, including rendered missing-update/recovery behavior
and no visible status label. The initial test processes aborted before testing:
thread-only tracing identified Rolldown's native worker pools hitting the
24-task cap. Explicit `ROLLDOWN_WORKER_THREADS=1` and
`ROLLDOWN_MAX_BLOCKING_THREADS=1`, plus the existing bounded runtime pools,
allowed the same checks to pass with zero PID or memory limit events.
No system or runtime limit was increased. The successful test peak was
294,404,096 bytes. Failed harness evidence remains retained.

An immutable package differs from the prior UI only in
`src/lib/battery/currentSoc.js` and `src/screens/Home.svelte`. Its private
relative OpenHAB configuration is byte-identical. The build passed in 6.17
seconds under the existing 256–1024 MiB build allocation, with a 24-task cap,
zero resource limit events and 898,580,480-byte peak usage.

At 2026-11-04 01:01:23 UTC, `earthship-ui.service` selected
`artifacts/home-soc-hold-20261104.local/ui-1226a3505f1e`. The activation verifier
checked all package source hashes, effective selection, unchanged service
resource limits, Home and four other HTTP routes, both served changed modules,
and the live energy performance API. The previous selector is retained for
rollback. No model, backend worker or device authority changed. Rendered
behavior is proven by the component regression; HTTP/source readback is the
separate deployment evidence, not a claim of a live browser fault injection.

Evidence: `artifacts/home-soc-hold-20261104.local/`, especially
`UI_READER_TEST_RESULT_BOUNDED.json`, `UI_BUILD_RESULT_V2.json`,
`UI_PACKAGE.json` and `UI_ACTIVATION.json`. Full shared-state plan completion
remains open.
