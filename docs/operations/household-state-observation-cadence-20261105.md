# Committed observation cadence diagnosis

At `2026-11-05T01:17:12.535467+00:00`, a bounded GET-only capture compared three
native evidence Items with the stable selected committed state
`eb9ea40c46d53df100d613ef0b232db195189a41bb8e659a279a4d91df82521b`.
The snapshot as-of time was `2026-11-05T01:15:21.263401+00:00`.
The captured state copy equals its retained immutable object bytes. The state
pointer and selected native family stayed unchanged across the evidence reads.

Existing pinned power, inverter-AC and BMS parsers accepted the three raw records.
For five fields, each new native observation had the same stream epoch as the
committed field, a later physical observation time and unexpired native validity
at the capture clock. The corresponding committed validity had already expired.
No value was substituted into a state or forecast, and physical values are not
needed in this report.

| Field | Newer native observation by seconds | Native age at capture, seconds |
| --- | --- | --- |
| energy/battery_bank/dc_power/terminal | 129.739 | 3.277 |
| energy/charge_controller/dc_input_power/input_terminal | 129.740 | 3.278 |
| energy/charge_controller/dc_output_power/output_terminal | 129.265 | 2.341 |
| energy/inverter/ac_power/output_terminal | 129.724 | 4.509 |
| energy/battery_bank/reported_soc/bms_aggregate | 124.623 | 54.988 |

The audit acquisition clocks are GET availability times, not database persistence
or historical serving times. Matching stream epochs does not independently prove
hardware/mapping-contract equivalence. The comparison explicitly leaves full
source-contract qualification and snapshot publication authorization false.
Thermal/weather unknown observation clocks were not repaired by this inspection.

## Effective owner wiring

Actual `systemctl --user show` observations report the active
`household-calibrated-energy.path` with only:

```
Paths=/home/sat/.local/state/household-intel/shared-state/forecast-capture-ready.json (PathExists)
```

The active forecast timer reports `*-*-* *:04/5:18 UTC`. The installed common-capture
path drop-in explicitly clears the older PathChanged/PathExists settings. The
older `observation.json` was last modified on November 3 and does not provide a
qualified current native receipt feed. Reenabling its old trigger would not
establish current source custody.

The captured source-only consumer supports advancing a physical snapshot while
retaining an earlier forecast. Its current intake, however, is a selected
forecast source handoff with an 85-second opportunity bound and original power
receipt. Reusing an old handoff at a later assessment would violate its custody
and opportunity checks. The observation-only behavior in source tests does not
establish an independently arriving fast source feed in this installed wiring.
A separate AST source-span comparison confirms that `_consume_locked` is identical
in the implementation tree and the captured selected immutable family, including
its original opportunity gate. Whole module hashes differ; only this function
comparison is asserted.

This evidence attributes the observed delay to publication/intake cadence rather
than absent energy telemetry; it does not prove that every possible wakeup or
runtime failure is explained by that one cause.

## Required implementation work remains

S02/S05 still require a qualified fresh observation route through the existing
sole publication owner. It must bind original native receipt bytes and actual
acquisition availability, current source/hardware/mapping selection, unchanged
source decoding and complete archive/history custody. It must preserve atomic
predecessor/selection/resource guards and crash recovery. Partial observation
availability must remain partial, and new facts must not invoke numerical
kernels, recenter a forecast, renew old expiry or invent a physical temperature
clock. Any readiness signal must be claimed before admission and survive refusal
without creating an extra writer or polling each model independently.

That route requires its own source tests, bounded private replay, immutable
packaging, paired release/rollback and natural observation-to-state verification.
The existing controller-rehearsal approval boundary is unchanged. No timer/path,
source selection, provider cadence, production file, Item or equipment changed
in this diagnosis. All broad current-state and full-plan gates remain open.

Evidence is retained privately in
`artifacts/shared-observation-cadence-20261105.local/`: raw native records, exact
committed state, effective unit properties, bounded capture/comparison scripts,
logs, identified comparison and checksum manifest. Both jobs used existing
512–1024 MiB/24-task/90-second admission, 3-GiB host reserve and 6-GiB pool.
