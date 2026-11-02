# Normative acceptance discovery index

`scripts/audit-shared-state-acceptance.py` checks the supplied v4 plan against its
original manifest and indexes every S00–S22 section, Q01–Q34 row and G0–G7 gate.
It extracts literal Python test/file names and locates syntactic candidate
definitions in the integration worktree's `openhab/scripts`, `scripts` and `tests`
trees without importing or running target code. Each candidate has a file byte
pin and line number. Bounds are 1,000 files, 1 MiB per file and 16 MiB aggregate
source/output; changed sources invalidate capture.

The observed corpus contains 782 Python test files / 5,922,109 bytes with zero
syntax parse issues. The plan names 107 Python checks across its task sections;
85 lack a direct name match and need semantic review against existing tests.
Different names, helpers, class structure and semantic equivalents require
explicit mapping. Names found in source also need collection, assertion-scope,
current-source test-run and live/scientific evidence review. JS/UI and external
runtime tests are outside this Python syntax discovery scope. Every acceptance
status remains unproven; no test or goal is marked passed by the index.

The final source-pinned capture is
`artifacts/shared-multiday-consumers-20261101.local/ACCEPTANCE_NAME_INDEX_20261102T0107Z.json`.
Earlier discovery captures remain distinct. Replay with a new private output:

```sh
python3 scripts/audit-shared-state-acceptance.py --output /tmp/shared-state-acceptance-index.json
```

The output is created exclusively rather than overwriting previous evidence.
Review proceeds against the original whole-plan checklist and concrete source,
assertion and runtime evidence. The index is an aid for that completion audit;
it confers no implementation, deployment, physical, scientific, lifecycle or
collection qualification.

## Semantic review of S14, S18 and S19 contract assertions

The next review inspected assertion bodies and their production paths rather
than equating names. Eighteen normative test contracts now have explicit source
locations, byte pins, assertion scopes and limits in
`artifacts/shared-multiday-consumers-20261101.local/acceptance-semantics-20261102T0118Z/REVIEW_FINAL.json`.
All 70 collected checks in the six reviewed charge/horizon/projection files
passed in 1.66 seconds under the existing backend resource profile. These are
fixtures; source/runtime/scientific acceptance remains separate.

| Normative scope | Actual evidence and limit |
| --- | --- |
| S14 six accounting/phase contracts | Existing charge-model tests exercise nominal capacity bounds, no capacity inferred from saturation, captured versus potential PV, losses, original phase expiry and conditional unsupported acceptance. They do not qualify physical capacity or causal charging effects. |
| S18 bright recovery | The longer existing `test_bright_interval_recovers_storage_without_erasing_prior_cutoff` is a semantic match: it preserves earlier cutoff/unserved demand, bounds energy and reconciles captured/unaccepted PV. |
| S18 taper propagation | Partial supported-baseline case. Existing and added tests preserve a known initial derived Float context with provenance and keep future stage/completion unknown. No qualified taper kernel exists; that propagation case remains unsupported. |
| S19 fresh projection without evaluation | Added direct checks exercise fresh v1/v2 projections while forecast-graph and advice evaluation entrypoints raise on use. Original state remains unchanged. |
| S19 parent identities | Added checks match state, snapshot, bundle, scenario, product and original issue/expiry across one retained state. |
| S19 measured/control protection | Tightened the existing transport test: refused `BMS_SOC`, control and legacy forecast Item writes plus oversized writes send no request. The only accepted path remains the preflighted observational String state endpoint. |
| S19 scalar/expiry/permission guards | Existing reader/delivery/transport cases reject scalar or mixed/renewed/authority payloads, expire unchanged originals and require a file-owned unlinked observational Item. Complete live owner/consumer audit remains separate. |

The initial added Float fixture was refused because a derived estimate lacked
required dependencies. Its provenance was corrected; production validation was
preserved. Both the refused run and passing recheck logs remain distinct. Only
three test files changed; no projection, storage, horizon or transport production
code was altered by this semantic review.

The refreshed source-name index at `ACCEPTANCE_NAME_INDEX_20261102T0130Z.json`
records 83 unmatched names after the two direct S19 tests. The stronger bright
recovery assertion is mapped explicitly, without renaming it merely to change
that count. Full S14/S18/S19 task acceptance, other contracts and JS/UI/runtime/
scientific/retirement requirements remain open.


## Input and completion provenance review

The next S01/S04 assertion review found two source defects in
`household_charge_context.derive_charge_context`: a fresh completion receipt
could belong to a different or unknown bank, and receipt availability could
precede observation. Completion now requires a usable current SoC observation
and the same explicit bank hardware epoch; all usable charge receipts require
`observed_at <= available_at <= now < valid_until`. Valid matching verified
completion still passes; stale, invalid or unknown-bank SoC cannot bind it.
Phase and power remain independent, and no new completion ETA is inferred.

The retained previous module fails the new regressions (seven failed pytest
results including subtests). The changed source passes 76 tests plus 17 subtests
in 6.13 seconds across typed snapshots, charge context, native charger mapping,
charger model inputs, historical snapshot/evidence and receipt accounting.
Both runs used the existing 256–768 MiB/24-task/90-second runner. Original module,
reproducer, logs and source hashes are retained under
`artifacts/shared-multiday-consumers-20261101.local/charge-contract-review-20261102T0145Z/REVIEW.json`.

S01 assertions now check the actual hallway/bedroom values, identity and units;
unknown physical shade position round-trips as null/percent with its reason;
and changing hardware epoch produces a different snapshot without changing the
restored previous snapshot bytes or epoch. No raw receipt epoch schema was
invented: the existing legacy adapter binds epoch identity from retained evidence
into the field specification.

This is source and fixture evidence. The scoped caller search found only tests
for this standalone completion helper; no production deployment, physical charge
completion, capacity inference or full S01/S04 acceptance is claimed. Actual
runtime-estimator and zero-sentinel consumer qualification remains required.


## S03 native gaps and action-window evidence

The next review reproduced two gaps through the actual ingestion/episode paths:
`record_snapshot_facts` omitted native unavailable receipts, and action outcomes
used only the start/end observations. A null native observation at 00:30 could
therefore disappear from history and leave an apparently complete demand-day
label. A missing/estimated/replacement-sensor observation between valid action
endpoints could likewise leave a numeric action-outcome label.

Ingestion now retains source-referenced unavailable facts with their native
observation clock, original reason, epoch and actual interpretation availability.
Repeated delivery reuses the original fact and first availability. Missing native
clocks/references are still omitted; snapshot-derived expiry/future filtering
cannot manufacture a native gap event from a reread. Existing immutable facts
and already-published history are not rewritten.

New action outcomes use `action_endpoint_difference/v2`: coverage across the
whole interval must be supported by original validity and a single measurement
epoch. Native unknowns, estimates, ambiguous clocks, epoch changes and uncovered
spans censor the label. All examined facts, including barriers, remain explicit
source references. A later endpoint does not fill an earlier gap. The result is
still only an observed association, never a causal action benefit.

Explicit `transform_id='action_endpoint_difference/v1'` retains endpoint-only
replay. Four synthetic cases frozen from exact parent source `b85d4c8` in
`openhab/scripts/fixtures/household-action-outcomes-v1.json` verify full-document
v1 equality and distinct v2 identity. The original source bytes, fixture
creation script, pre-fix failure reproduction and test logs are retained under
`artifacts/shared-multiday-consumers-20261101.local/history-gap-review-20261102T0200Z`.
Late native gaps remain excluded at earlier knowledge cutoffs and produce a
separate censored revision only once available.

These are source/fixture results. Production writer installation, natural
missing-receipt ingestion, real action episodes, physical feedback commissioning
and complete S03/whole-plan acceptance remain separate and unproven.
