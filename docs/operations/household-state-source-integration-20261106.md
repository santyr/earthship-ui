# S02 source-path integration evidence

The normative v4 plan names six source-binding tests and
`test_household_state_sources.py`. That file now exercises existing acquisition,
normalization, typed projection, history and feature paths together. The tests
are substantive checks of existing behavior, rather than aliases for acceptance
names. No acquisition implementation or hardware configuration is changed.

## Source checks

- A restored shade value remains unavailable with `not_physical_observation`;
  its original clock and expiry are retained.
- Autoupdate, command and prediction values cannot become confirmed motor
  feedback.
- A fresh native poll with the same value and old last-change time remains
  available and creates a distinct source event. Rereading that same poll is
  idempotent. Its validity is not extended by the history consumer.
- The existing charger collector reads exactly its four declared MPPT-context
  Items, including its repeated source-update marker. An unrelated synthetic
  inverter idle status cannot replace the MPPT bulk context. A conflicting
  `Idle` merged label is unavailable rather than an invented charging stage.
  The accepted stage remains derived context, not a physical observation.
- Adding an unknown uncommissioned vent preserves the full existing PV field,
  its source identity/clocks, and the original snapshot reference.
- Changing only a mapping epoch creates a distinct history epoch. The old
  snapshot and historical facts remain intact. A feature spanning the change
  refuses to average the epochs; a window wholly in the new epoch uses the new
  sample.
- Repeated typed projection and history consumption reuse the original power
  snapshot without calling the existing acquisition entry points. Facts remain
  idempotent across the two consumers.

All data are synthetic. In particular, the inverter idle value and shade/vent
positions establish no live device status or commissioning. These tests do not
claim a device event was collected, a motor moved, a hardware mapping was
approved, or a production source was changed.

## Verification and retained evidence

The initial run passes 81 cases. After adding the explicit no-reacquisition
check, the final run passes **82 cases** across source integration, charger
context, history, point-in-time features and observation updates. The initial
81 are included in the final 82, not additional credit. Runs use the supported
Python interpreter, existing frozen analytics companion, unchanged admission
guards and 1,536 MiB additional production headroom. The source file is frozen
during each test run. No scope admission refusal or test failure occurred.

Evidence is under `artifacts/shared-state-source-integration-20261106.local/` in
the repository root. The acceptance-name index is only a syntax/discovery
inventory: after the S01 historical test and these S02 tests it finds 69 of 107
normative names absent, with zero Python parse issues. Name presence alone is
not acceptance, semantic equivalence, runtime or scientific evidence.

## Remaining S02 and release scope

The S02 box remains open. Full actual binding/commissioning and owner-override
inventory, real preview-slot mapping where bindings exist, NULL/UNDEF and
conflict/disconnection coverage across all actual source families, reordered
delivery qualification, and live single-acquisition evidence require their own
complete acceptance review. The tests characterize already implemented behavior;
they do not retroactively claim a failing-first implementation sequence.

No service, model, publication, resource limit or equipment authority changed.
The independent full preparation-custody audit continues against its previously
frozen worker source; this source test file is outside that namespace.
