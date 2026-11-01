# Multiday readers and matched outcomes, 2026-11-01

This source step prepares consumers and outcome reporting for the existing
conditional 72-hour energy candidate. Numerical selection, model training and
equipment authority are unchanged. The operational producer still supplies its
selected 24-hour storage forecast until the remaining cycle/promotion gates pass.

## Horizon-aware readers

The shared storage reader retains the original 24-hour display shape. A complete
72-hour selected product emits `earthship-shared-storage-display/v2` with explicit
horizon, end, state, bundle and product identities. Wrong scope/units, incomplete
coverage, gaps, future availability and expiry withdraw it. The history renderer
accepts 73 hourly points only under that explicit contract. It retains measured
history separately and preserves the original issue/expiry; shorter original
freshness limits are allowed, but none can exceed fifteen minutes.

The visible Predicted low SoC wording remains; its tooltip uses the actual
horizon. Analytics shows storage and thermal horizons independently. The scoped
72-hour fixture keeps thermal at 24 hours and never claims three days of thermal
or action-effect support. Valid SoC-only axes retain dynamic high/low scaling
inside 0–100%, including flat/narrow ranges; unusual out-of-range history is not
clamped or converted into apparently valid observations.

A discovered aggregation bug is fixed: the `captured24hKwh` field previously
summed the complete selected capture product. When capture extends to 72 hours
that would silently label three days as one. PV and capture now require complete
coverage of exactly the original rolling 24-hour window, preserve native totals
and split a crossing interval proportionally. Missing capture remains unavailable,
while an independently valid PV product stays visible. Eight existing three-hour
periods remain. This is projection arithmetic, not new model inference.

## Qualified multiday outcome arithmetic

`household.multiday_outcomes` replays the original candidate at its recorded
evaluation clock before computing outcome pairs at 1/6/12/24/48/72 hours. The
caller must supply the verified original forecast runtime/inputs and availability
receipt; this module does not acquire data or bypass the existing source loader.
The scoring source/runtime is checked separately before and after work.

SoC uses the existing atomic BMS endpoint contract. AC uses the existing qualified
one-hour source/integrator, including barriers, original stream epochs and its
99% coverage policy. Bank/capacity and inverter-only topology context must match
the comparison population. Changed or unknown context is excluded. An unavailable
SoC source does not erase an independently qualified load pair. Captured PV is
not scored against an unrelated meter boundary.

Prospective availability is explicit: an endpoint prediction must exist before
its target, and a full-hour load forecast before that hour begins. A candidate
computed after the first hour begins cannot score that whole hour as prospective.
Retrospective original-input evaluation is a separate named population/cohort.
Immature supplied evidence is refused; absent evidence remains pending, and
sparse coverage is excluded rather than filled with zeros. Stored predictions,
actual values, signed/absolute errors and a hold-initial-SoC reference are bounded
and replayable. Resealed derived changes are refused. No score grants promotion,
predictive/physical/causal qualification or automatic actuation.

## Source verification and remaining release work

The affected frontend suite passes 105 checks. Four complete browser cases build
both fixture application modes, cover the old 24-hour view and the 72-hour energy /
24-hour thermal view at 1340×800 and 1280×720, verify all 73 chart points, exact
state/bundle identity, rolling accounting, expiry, one state fetch and no retired
forecast reads or mutation attempts. The 1280 energy/modal screenshots were
visually inspected and retained. The source fixture is synthetic and validated
by the backend; its first attempted transport omitted applicability bindings,
which were corrected before the meaningful browser qualification.

Sixty-nine backend checks cover the new scorer, candidate, atomic endpoints and
qualified AC-hour contracts. Early fixture failures retained unsupported transform
and missing source-ID diagnostics; only the fixtures were corrected. No source
guard or resource limit was weakened. Logs/screenshots are retained in
`artifacts/shared-multiday-consumers-20261101.local/`.

The two remaining UTC refresh jobs also ran naturally: sensitivity at 14:18 MST
and energy quality at 14:20 MST both exited 0. Those observations are independent
of this candidate/scorer and do not establish a future DST runtime test.

Remaining: complete source-bound
cycle/receipt/registry integration, actual matured outcome qualification and
chronological comparisons. Preserve separate prospective/retrospective populations
and the existing 24-hour selection until supported multiday promotion/rollback
gates pass. The complete shared-state plan remains active.

## Reader-first operational release

UI source `de742965229b57022afcf29a0f9fa210173bdb4e` was selected at
21:49:58 UTC. The package copies the previous pinned UI source and overlays only
the six committed frontend runtime files. Existing backend helper sources,
private connection/configuration bytes, dependency link and separate native
geometry source are preserved. All packaged source files and built assets have
retained hashes. The first build omitted the shared-state build flag; its cold
check caught legacy reads before selection. That attempt is retained separately.
The corrected build uses `VITE_HOUSEHOLD_SHARED_STATE=true`.

Read-only cold checks passed all six routes at both tablet sizes with same-state
Energy/detail identities, original advice, weather icons, thermal curves, no
overflow, no page errors, no retired forecast reads and no mutating requests.
A first 1280 check timed out clicking the Home advice popover; the unchanged
check passed on retry, and the failed observation remains retained.

After activation, both live tablet views matched the current shared root/bundle
and the published v6 analytics Item. Actual previous-UI rollback and forward
recovery preserved state/bundle identities and restored exact selected drop-in
bytes. Resource settings and the complete environment matched before/after.
Numerical producers, model selection, analytics backend and equipment authority
were unchanged. Actual selected storage and thermal horizons remain 24 hours;
72-hour rendering is source/fixture qualified pending the numerical release gates.

Evidence: `artifacts/shared-multiday-consumers-20261101.local/` under
`rollout-20261101T214722Z/`, including `PACKAGE.json`, `ui-SOURCE_FILES.json`,
`BUILD_FILES.json`, both `cold-preview-*/browser.json` reports/screenshots,
`UI_ACTIVATION.json`, `UI_RECOVERY.json` and live verification reports. This
closes this reader release slice, not S18 or the complete shared-state plan.
