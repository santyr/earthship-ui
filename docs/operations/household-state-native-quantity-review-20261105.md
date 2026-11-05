# Native MPPT quantity source review

This source-specific review supports the open consumer inventory and migration
work. It does not replace the generic binding analyzer or qualify live execution.

The retained `hex_mppt60_native_quantity_scaler` action `script` has SHA-256
`f355f3e04d4d7fc777a5244469a65e12d4828eb61d672690a939f841c651a3bd`. Its complete source was reviewed: a literal mapping table,
finite-number helper, bounded index loop, changed-value writes and a final status
update. There are seven top-level statements. The initial audit incorrectly
expected eight and refused before writing a report; that diagnostic and its
script are retained. The corrected audit completes without executing target code.

All 30 raw Items exist as `Number`; all 30 scaled Items have the declared physical
dimension for V, A, W, Wh or seconds. The status Item is `String`. These are 60
metadata/type checks, not physical calibration or state-value checks. Raw and
scaled identities are unique within their respective lists. The audit pins the
original source hash and confirms that rule/Item capture bytes equal the fresh
capture completed at `2026-11-05T00:55:29.887053+00:00`. This does not establish a
continuing runtime lease or the native namespace loaded by an interpreter.

| Raw Item | Scaled Item | Divisor | Unit |
| --- | --- | --- | --- |
| MPPT60_Native_DC_OutputVoltage_mV | MPPT60_DC_OutputVoltage | 1000 | V |
| MPPT60_Native_DC_OutputCurrent_mA | MPPT60_DC_OutputCurrent | 1000 | A |
| MPPT60_Native_DC_OutputPower_W | MPPT60_DC_OutputPower | 1 | W |
| MPPT60_Native_EnergyFromPV_ThisHour_Wh | MPPT60_EnergyFromPV_ThisHour | 1 | Wh |
| MPPT60_Native_PV_InputActiveThisHour_sec | MPPT60_PV_InputActiveThisHour | 1 | s |
| MPPT60_Native_EnergyFromPV_Today_Wh | MPPT60_EnergyFromPV_Today | 1 | Wh |
| MPPT60_Native_PV_InputActiveToday_sec | MPPT60_PV_InputActiveToday | 1 | s |
| MPPT60_Native_EnergyFromPV_ThisWeek_Wh | MPPT60_EnergyFromPV_ThisWeek | 1 | Wh |
| MPPT60_Native_PV_InputActiveThisWeek_sec | MPPT60_PV_InputActiveThisWeek | 1 | s |
| MPPT60_Native_EnergyFromPV_ThisMonth_Wh | MPPT60_EnergyFromPV_ThisMonth | 1 | Wh |
| MPPT60_Native_PV_InputActiveThisMonth_sec | MPPT60_PV_InputActiveThisMonth | 1 | s |
| MPPT60_Native_EnergyFromPV_ThisYear_Wh | MPPT60_EnergyFromPV_ThisYear | 1 | Wh |
| MPPT60_Native_PV_InputActiveThisYear_sec | MPPT60_PV_InputActiveThisYear | 1 | s |
| MPPT60_Native_EnergyFromPV_Lifetime_Wh | MPPT60_EnergyFromPV_Lifetime | 1 | Wh |
| MPPT60_Native_PV_InputActiveLifetime_sec | MPPT60_PV_InputActiveLifetime | 1 | s |
| MPPT60_Native_EnergyToBatteryThisHour_Wh | MPPT60_EnergyToBatteryThisHour | 1 | Wh |
| MPPT60_Native_BatteryChargeActiveThisHour_sec | MPPT60_BatteryChargeActiveThisHour | 1 | s |
| MPPT60_Native_EnergyToBatteryToday_Wh | MPPT60_EnergyToBatteryToday | 1 | Wh |
| MPPT60_Native_EnergyChargeActiveToday_sec | MPPT60_EnergyChargeActiveToday | 1 | s |
| MPPT60_Native_EnergyToBatteryThisWeek_Wh | MPPT60_EnergyToBatteryThisWeek | 1 | Wh |
| MPPT60_Native_EnergyChargeActiveThisWeek_sec | MPPT60_EnergyChargeActiveThisWeek | 1 | s |
| MPPT60_Native_EnergyToBatteryThisMonth_Wh | MPPT60_EnergyToBatteryThisMonth | 1 | Wh |
| MPPT60_Native_EnergyChargeActiveThisMonth_sec | MPPT60_EnergyChargeActiveThisMonth | 1 | s |
| MPPT60_Native_EnergyToBatteryThisYear_Wh | MPPT60_EnergyToBatteryThisYear | 1 | Wh |
| MPPT60_Native_EnergyChargeActiveThisYear_sec | MPPT60_EnergyChargeActiveThisYear | 1 | s |
| MPPT60_Native_EnergyToBatteryLifetime_Wh | MPPT60_EnergyToBatteryLifetime | 1 | Wh |
| MPPT60_Native_EnergyChargeActiveLifetime_sec | MPPT60_EnergyChargeActiveLifetime | 1 | s |
| MPPT60_Native_PV_Voltage_mV | MPPT60_PV_Voltage | 1000 | V |
| MPPT60_Native_PV_Current_mA | MPPT60_PV_Current | 1000 | A |
| MPPT60_Native_PV_Power_W | MPPT60_PV_Power | 1 | W |

For every row the loop reads the raw state, applies `parseFloat(String(state))`,
skips nonfinite parsed results, divides by the stated scale and conditionally
updates the scaled Item after reading its existing state. W, Wh and seconds are
rounded to integers; V/A retain up to three decimals. `parseFloat` accepts numeric
prefixes, and this scaler does not itself verify source freshness. Existing
freshness/evidence owners remain separate. The final status Item,
`MPPT60_Native_Expansion_Status`, receives an updated-count or idle description
only when its text changes. The script sends no equipment commands and runs no
forecast. It must remain a measured native acquisition/scaling dependency through
forecast-consumer migration; forecast values must not replace these Items.

`EnergyToBattery` naming does not isolate battery charge. Its existing DC-bus
output semantics remain distinct from net battery charging. This review neither
changes that accounting nor qualifies capacity or charge acceptance.

Private evidence is retained at
`artifacts/shared-native-quantity-review-20261105.local/`: `REVIEW.json`, source
review scripts, the initial refusal, successful audit log and a checksum manifest.
The audit uses unchanged measured 512–1024 MiB admission, 24 tasks, 90 seconds,
3-GiB reserve and 6-GiB pool, without production writes or service operations.

The generic analyzer still reports 113/164 original operation groups resolved and
51 unresolved; its inability to follow this mutable indexed table is preserved.
This separate full-source review records all 30 concrete paths, including the
scaled-state reads omitted from that analyzer's typed-receiver results. It does
not silently change the analyzer denominator or convert its unknowns into proof.
All-source helper/import completeness, namespace qualification, consumer migration
and producer retirement remain open in S00/S19/S21.
