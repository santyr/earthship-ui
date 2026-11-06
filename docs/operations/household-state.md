# Shared household state

Revision-4 implementation work lives in OpenSpec change `shared-household-state`.
The supplied planning package is retained byte-for-byte in
`docs/earthship-shared-state-plan-2026-10-26-v4`. Its historical Superpowers
workflow instruction is superseded by AGENTS.md; its technical requirements remain
in force.

The implementation extends the existing immutable `HouseholdSnapshot` with v7
typed fields. It retains versions 1 and 3–6, their validators and original
runtimes. `HouseholdState` is a bounded read model, not a second collector. Source
facts, forecasts and advice have separate identities and clocks.

## Publication and selection

The selected component household worker can publish shared state with explicit
`--shared-state-store` and `--shared-state-revision` arguments. Neither option is
installed by this source change. The revision must identify the immutable source
package. Its source-verified partial issue preserves weather/thermal products if
the PV correction cannot be loaded; its complete issue uses the very same selected
component receipt, original plan and load forecast. Each immutable commit checks
its predecessor, generation, source guards and clocks under one publication lock.
Old jobs cannot replace newer input snapshots or forecast issues. A failed write
keeps the previous complete root and its original expiry. The native cycle hook is
shadow-only and refuses the operational household-intel namespace.

The generic graph caches explicit numerical dependencies and keeps independent
replay separate. The existing raw PV/current-load storage kernels have exact
synthetic and actual-retained parity tests. Selected component products are
projected from their original receipt; they do not mix raw PV with calibrated
storage. Remaining-day energy is derived from those selected native intervals,
with an explicit constant-power step boundary rule and DST coverage checks.

`GET /api/household-state` serves only the committed fixed private artifact. It
accepts GET without query parameters, checks the 512 KiB uncompressed bound and
wire identities, and runs no model, provider acquisition or equipment transport.
A single subscriber-owned frontend store validates it. One App subscription keeps
that authority alive during navigation. Clock-driven selectors expire domains
independently without recentering old forecasts.

## Display and rollback

`VITE_HOUSEHOLD_SHARED_STATE=true` selects the shared display at build time. The
flag is off by default. In shared mode Home/Energy use the same selected PV,
capture and SoC products; Weather/Earthship/Shades use shared products/advice.
Unqualified extended coverage is withheld. Existing live telemetry, actual BMS
warnings, manual controls and owner rules remain independent.

Rollback is a verified previous immutable UI package built without the flag.
Stop/unselect the new state writer before assigning its pointer to another owner.
Do not restart OpenHAB for a UI change. Do not write snapshot values to measured
Items. The committed source alone changes no installed service, timer, model,
projection Item, motor permission or electrical setting.

## Advisory policy

A private `shared-state-policy.json` beside the shared-state store can provide
reviewed reserve/plan-ahead preferences, comfort bounds and scenario ordering.
The closed policy includes original approval/expiry clocks and a retained review
reference. Absence, invalidity or expiry withholds policy-dependent advice; it
does not invent a green reserve threshold. It grants no equipment authority.
The state writer guards the policy bytes through publication. Actions still need
qualified scenario outputs, real capability evidence and all hard constraints.
Generic forecast-led discretionary-use advice never identifies an invented load
or claims a quantified action benefit.

## Evidence and qualification

Private reports are under `reports/shared-household-state/` and
`reports/shared-state-learning/`, excluded from Git. They distinguish source work,
fixture verification, actual retained replay, deployment, hardware commissioning,
predictive qualification and action effects. The requirements ledger records
remaining implementation work rather than calling every gate complete.

The shared feature builder checks event and availability clocks. The evaluator
splits whole days/episodes, purges target overlap and late labels, fits transforms
on training data only, compares matched coverage and records unfavorable slices.
An actual H06 source-age experiment uses existing qualified outcome originals;
it does not replace the selected model. Unknown shade states, commands, operator
reports and physical feedback retain different meanings. Existing ShadeHistory
and AdviceHistory remain canonical owners; new index/import helpers reference
their evidence and do not collect devices again.

Native observation clocks and hardware epochs are never invented from a reread.
Fields with absent physical clocks remain explicitly unavailable; the original
received/available clocks and source reference survive. ChargerStatus is mapped
from the MPPT native code, but a REST Item read alone does not qualify native
freshness. Charge completion, reported 100%, signed terminal energy and nominal
capacity remain separate.

## Outstanding release work

The user authorized continued rollout on 2026-10-31. Installation still follows
the plan's staged evidence, display, policy and model gates. Complete the
consumer/owner inventory, approved retention and phase evidence binding, full
coupled scenario/advice qualification, longer-horizon support, rule projection
migration and retirement/rollback rehearsal before claiming closure. In particular,
the 72-hour storage extension and H01–H05 comparative experiments are not delivered
by the initial shared-state slice. Their absence is recorded as remaining work,
not as a passing test or a hardware prerequisite for all development.

The worker's default byte budget remains 16 MiB, with no automatic pruning.
The selected component worker configuration verified on 2026-11-06 uses
`--shared-state-max-bytes 4294967296` (4 GiB), the supported ceiling. The serving
archive has a 32,768-object aggregate bound; per-directory and local graph/planner
bounds remain 16,384. Larger inventories require explicit bounded partitions.
Both partial and complete issues use the same byte budget. Publication preserves
32 MiB of free disk plus space for the immutable object and current pointer.
It refuses optional writes rather than deleting originals or disturbing legacy
publication. The original estimate of about 28 days counted only two state
objects per five-minute issue; it does not size the complete archive. Weather,
advice, confirmation and forecast-opportunity originals also consume capacity.
A metadata-only live snapshot at 2026-11-03 20:39:42 UTC measured 7,010 files and
1,000,295,277 bytes across the shared store, including 1,644 state objects. The
then-selected capture/publication configuration allowed 2 GiB. This snapshot was not
atomic and establishes neither complete custody nor a collection decision;
its evidence is `artifacts/shared-capture-reuse-rollout-20261103.local/ARCHIVE_CAPACITY_SNAPSHOT.json`.

The current limit readback is retained in
`artifacts/shared-derived-lifecycle-20261106.local/LIVE_RUNTIME_LIMIT_FLAGS.private.json`
and `LIVE_RUNTIME_LIMIT_SOURCES.private.json`. The latter compares the selected
stage's storage/worker bytes with preserved source `c03a180`. This documentation
correction changes no quota, service or configuration. Parent service limits do
not establish a child job's admitted cap; existing shared resource admission
continues to apply.

This is a finite evidence budget, not indefinite retention. The current catalog
retains unknown lifecycles and follows predecessor links; a successful catalog
or zero collection candidates does not establish sustainable cleanup. Complete
consumer roots, reader coordination, explicit lifecycle policy and recovery must
be qualified before collection. Original model, forecast, scoring and rollback
artifacts remain in their existing owner stores.
Capacity and missing fresh shared publication require operator attention; the
display expires the previous issue and never refreshes its clocks on refusal.

The selected UI's current-state and shared daily-PV GET readers have a qualified
copy-only filesystem boundary: they need the protected current envelope, not
historical archive reads. Eighteen focused checks and 128 exact source-file
comparisons bind this result to the deployed reader. This does not remove
historical explanation/feedback dependencies or grant collection authority.
See [reader retention qualification](household-state-ui-reader-retention-20261104.md).

## Runtime-profile preflight

The component production profile pins `runtime_manifest()`, including the worker
entry point. Reusing the previous profile after changing that worker fails closed
before the component emission, even when the numerical model is unchanged. Before
selecting a release, compare complete old/new manifests, retain the exact changed
file list, bind a separate reviewed profile to the new manifest, and instantiate
`ComponentOwner` against it under the existing resource launcher. Preserve the
original profile and model. Never edit their pins in place or bypass validation.
A source-only profile rebind is not a fitted-model promotion.
