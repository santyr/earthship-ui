# Charger-stage inputs in energy modeling

The existing `ChargerStatus` Item, validated against
`MPPT60_Native_ChargerStatusCode`, enters the existing household collector. Its
freshness comes from `Schneider_ChargerStatus_LastUpdate`. No new collector,
timer, device command or OpenHAB producer is added.

## Source contract and clocks

`earthship-household-power-inputs/v2` adds a bounded original `charger_source`.
The original v1 construction and replay stay unchanged. The current collector
reads freshness stamp, label, native code and freshness stamp again through its
existing fixed Item reader and ten-second total budget. Matching label/code and
a stable stamp establish a coherent derived context, not an atomic device
measurement. Known mappings come from the actual installed status mapper;
unknown codes, mismatches, changing/future/stale stamps or unavailable Items
withhold this context while preserving independent power and PV sources.

The initial supported native codes are 768–776, with each mapped stage retained
separately. `Float`, `No Float`, `Absorption`, `Bulk`, disabled and protection/
equalization states are not collapsed into one charging flag. The original
freshness stamp plus 120 seconds sets expiry. Later reads cannot extend it.
Acquisition completion dates the new interpretation. It is explicitly a
`derived_estimate` under
`energy/charge_controller/phase/source_update_context`; that clock is not a
device measurement time or a retrospectively confirmed phase-transition time.
Mapping identity is a source/mapping epoch, and physical hardware epoch remains
unknown. The existing history owner can retain it with its actual ingestion
availability and derived classification.

## Actual computation paths

Native current-power persistence, raw-PV nominal storage, learned-load storage,
original component input preparation and the selected component storage graph
consume the retained phase. The model output contains an identified-source
`charge_context` with its original stage, freshness/availability, acceptance
regime and scope. Phase changes invalidate storage dependencies while independent
PV and load computations are reused. Missing stage remains an explicit local
reason. Source-only APIs and numerical defaults for original v1 inputs remain
unchanged.

This is an initial-condition/applicability input, not a forecast that the same
charger stage persists for the whole horizon. The existing trajectory remains
a conditional nominal-capacity calculation. Finishing acceptance/taper rates,
recoverable capacity and time to completion have not been calibrated by this
change. Float or absorption cannot set BMS SoC, enlarge bank capacity or imply
completed charge; completion stays unknown and ETA stays null. Charge-aware
candidate evaluation and selection remain S14 work, not a passing source flag.

## Source and acquisition verification

The integration source passed 94 acquisition/context/graph checks and a further
92 energy, persistence, original-producer, component-publication and shared-history
checks. The focused native authority passed 93 checks, with only the typed shared
journal test excluded because those publisher modules live in the integration
authority. Its first audit exposed older component projection/owner modules;
these were reconciled to the already tested common graph, and the full focused
check passed without removing the four failed graph assertions.

The existing collector acquired a real Float context in 0.293 seconds at
2026-10-31T23:08:04 UTC under its original ten-second budget. The original source
stamp was 23:08:02.619 UTC, actual context availability 23:08:04.837177 UTC and
expiry 23:10:02.619 UTC. Pure source replay and the typed derived field agreed.
Original raw acquisition and exact source hashes are retained privately in
`artifacts/shared-charge-context-20261031.local/10dc7503991787bc7f22769d67791f414f06f2744b33f803aaf23df3661d1a4a.live-acquisition.json`.

This acquisition check did not publish an operational forecast. Native and
component source activation, natural phase-bearing forecast/state/history
readback, normal scoring and retraining-source continuity must be verified
separately. Original model artifacts, fit clocks and numerical runtime remain
the activation baseline; retain all prior producer and score-dispatch entries.
