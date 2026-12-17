# Staged common acquisition and retained-temperature custody

The complete revision-4 plan remains normative. Source `5717a8e` adds staged
acquisition; `7e167a4` adds explicit expired/nonfinite budget refusals. Neither
source was operationally selected by this qualification.

## Acquisition and replay contracts

The existing v1 native point packet already records its original target,
assessment, query window, raw rows and receipt clocks. The original v1 physical
decoder already accepts an earlier point packet and reassesses its age/expiry
against a later snapshot. The new acquisition option supplies that explicit
earlier cutoff, requires it not to be future, and bounds its separation by the
existing skew policy and sixty seconds. The packet/schema/decoder are unchanged;
no query is represented as observing a later window. Default acquisition still
uses its original single cutoff.

`collect_common_thermal` completes one original segmented native collection
within the existing ten-second phase lease. `SharedThermalCollection.detach`
creates an immutable retained-data reader with complete original file handles,
configuration hashes and measured point packets. That reader cannot be directly
caller-constructed. Late reads recheck all original query/configuration bytes or
fingerprints, policy/epochs and the original segmented helpers; no callback
follows terminal custody checks. They neither call the old backend nor renew its
expired acquisition/SQL budget.

`collect_common_sources` can then acquire later power/current evidence, under its
own original physical collection lease and the caller's unchanged overall
opportunity, while consuming the earlier temperature packets. Receipt expiry,
max age and skew remain original rules. Expired indoor evidence is withheld and
does not replace a fresh energy reading with a fabricated value. Model-derived
mass initialization remains separate from measured mass-proxy observations.

Common forecast intake now supplies its numeric fixed-issue/outer budget to the
original segmented factory cadence. Direct None-returning factory guards remain
unbatched. Numeric expiry/nonfinite values refuse. Original selection, source,
model, conditioning and final custody checks remain separate obligations.

## Automated evidence

Root: `artifacts/shared-staged-capture-20261102T2255.local/`.

- `collector-replay-tests.log`: 86 source/power/replay/common-intake cases.
- `thermal-intake-guard-tests.log`: 44 thermal input/intake cases.
- `staged-custody-final-tests.log`: 45 staged/custody/collector/alarm cases.
- `thermal-budget-tests.log`: 14 intake/budget cases, including zero, negative
  and nonfinite remaining budgets.

Groups overlap. All use original 90-second/768-MiB/24-task job limits. The initial
mismatched test epochs and overly broad configuration-parent directory check
failures remain retained. Corrected verification preserves query-directory
custody while checking configuration file fingerprints without imposing new
directory-mode requirements on existing configuration locations. Tests use
explicitly synthetic observations/admission timing and do not establish live
source admission or model performance.

## Actual original model and physical decoder source boundary

`SELECTED_MODEL_CONSTRUCTOR.json` records genuine constructor acceptance against
the existing external serving selection. The artifact remains
`fd31c55620427315286ce1fcf4fad7b6f286efe77d9c9e54477dd1e92edc2c7f`
and scientific runtime remains
`88cb3fb10ea74643ae9f00248ba58b830bd3e9eb9008683c45a4232551f1388b`.
No fit, model admission or inference was run by that probe.

The current physical decoder manifest has 71 sources and nine differences from
the retained selected native stage. The comparison is explicit in that JSON.
An unchanged scientific model does not admit these changed physical decoder
sources: cold packaging and genuine original decoder admission are still
required before consumer qualification or selection. The private source
handoff is not evidence that the existing selected stage produced these new
collector bytes, and the original consumer gate has not been bypassed.

## Genuine 23:05:15 UTC private capture

`genuine-2305/GENUINE_STAGED_CAPTURE.json` records successful complete preissue
input capture/readback from actual sources:

- Earlier native cutoff: 23:04:16.673411 UTC.
- Early history phase: 9.828494 seconds within its ten-second lease.
- Later power snapshot: 23:05:03.493880 UTC; late phase 0.842694 seconds.
- Inverter receipt valid until 23:05:29.937000 UTC, after the 23:05:15 issue.
- Thermal/common capsule captured at 23:05:08.930531 and retained at
  23:05:09.993418; final checks completed about 23:05:11, before issue.
- Fresh private conditioning used 25 confirmed production temperature points.
- Local code-object monitoring counted exactly one shared history query, zero
  legacy point queries, zero native forecast kernel calls and one positive
  control. The original query budget was already expired at late-phase start.
- Total elapsed was 55.017650 seconds, including the actual wait between the
  two cutoffs, under the original caller opportunity and ninety-second job cap.

The early phase held the actual shared source lock, releasing it before the
normal native publisher window. Later work only read retained static sources,
model/geometry/conditioning originals and current power, with a fresh native
selection property read at guard checkpoints. It did not fit or run any forecast,
change installed selection/configuration, publish operational state or actuate
equipment. The candidate conditioning descriptor was separate and used actual
availability clocks; the original descriptor remained byte-identical.

This is one genuine input-capture success. Early acquisition used almost all of
its ten-second allowance, so it is not sustained headroom/capacity acceptance.
Weather/PV/energy/thermal numerical graph publication, original decoder source
admission, cold replay, process interruption/recovery and operational ownership
migration remain unqualified here. Complete those and every remaining original
S00–S22 / Q01–Q34 / G0–G7 / H01–H06 gate before claiming the full plan complete.
