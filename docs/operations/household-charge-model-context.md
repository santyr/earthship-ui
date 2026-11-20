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

## Source rollout, 2026-10-31

The native family selected source `97aac95b1ba103eca6ecc5c5240360db576cc6c9`
through the existing reservation, qualification and handoff transaction. The
deployment pin is
`cece31a79f4a332378087c93565be690c54f89f43cd4262fcb297706fa4a5f90`.
The package has 480 sources under its existing 480-source bound. It retains
the exact fitted model, numerical runtime, original verification receipt and
forecast configuration bytes, and preserves all 31 previous score stages.

The component/shared-state owner selected source
`bc6a09a64de4c19d83d624f048601cd36329bbf0`. Its component profile changes only
the executing runtime identity; the selected PV model and all existing
resource arguments remain unchanged. All 24 previous calibrated replay
authorities remain registered, alongside this new authority. The existing
Home UI release `d89a60c` remains selected.

Normal daily retraining now imports the focused charger source authority. Its
configuration, cadence, command arguments and resource properties are unchanged;
this rollout did not invoke training or activate a new numerical fit. All three
original native forecast/geometry/scoring timers remain active. The natural
23:22:56 UTC native score and 23:23:05 geometry run succeeded after activation.

The first shared-worker publication was verified at 23:21:01 UTC against its
original selected receipt: nine forecast products, exact SoC trajectory, matching
history references, registered replay source and HTTP 200 from the served state
API. This origin predates native source activation and does not by itself prove
phase-bearing publication. The subsequent natural forecast check is recorded
separately below when available. Private immutable deployment and readback
artifacts are under `artifacts/shared-charge-context-20261031.local/`.

The first natural phase-bearing origin was **23:25:15 UTC**, checked at
23:25:43 UTC. Its Float source update was 23:25:01.853 UTC, actual interpretation
availability 23:25:08.376260 UTC and original expiry 23:27:01.853 UTC. Raw nominal
storage, native learned-load storage and all three selected component storage
hypotheses contained the identical source-bound context. The shared typed
derived field, immutable history fact and served HTTP 200 API agreed. Native
forecast and component publication both completed successfully. The proof is
`PHASE_LIVE_VERIFICATION.json` in the private rollout directory. Completion
remains unknown, ETA null, and acceptance-model qualification false.

Following that publication, normal calibrated scoring ran at 23:25:58–23:26:14
UTC and native scoring at 23:26:00–23:26:08 UTC; both exited zero with service
result success. `NATURAL_SERVICES_READBACK.txt` retains these observations.
No equipment action or new training invocation was performed. This completes
the phase-source rollout, not the S14 acceptance/taper experiment or the full
shared-state plan.


## Charge-history semantic repair (source only)

The separate episode-context helper previously discarded six native stages
(not charging, overcharge, equalize, no float, constant VI and disabled), even
though the operational acquisition/model-context path already retained them.
It now preserves all nine native stages plus its original idle/fault generic
contexts. Terminal power still determines direction independently; no stage
establishes completion, capacity or ETA.

The helper also skipped unqualified, invalid or changed-epoch intermediate
history rows while keeping a previous valid state. That could incorrectly infer
a first-100% transition across an evidence discontinuity. Such rows now break
the corresponding transition chain. The new regression cases failed before the
fix. The supported bounded run passed 30 checks plus nine subtests in 4.47
seconds, covering existing acquisition and actual model inputs as well as the
history repair. Initial direct test commands used the unsupported system Python
and omitted Solar_PV imports; the complete supported run passed without changing
limits or removing cases. This does not qualify unseen history gaps or charge
completion, and it does not change installed native/model sources.

Home/Energy's current runtime formatter already renders nonpositive values as
an unavailable dash. The installed runtime producer's full zero-sentinel and
finishing-stage policy still requires source review before changing those Items.


## Terminal-power shared history binding (source only)

The existing expanded collector already retains `battery_power_w` from qualified
terminal DC evidence, but the typed legacy adapter omitted it. The adapter now
maps this original to `energy/battery_bank/dc_power/terminal` in watts as a
measurement. It preserves signed value, original source digest, event clock,
availability and expiry. Unknown physical hardware epoch stays unknown; the
power stream epoch cannot become evidence of bank capacity or configuration.
The existing snapshot-fact ingestion path retains this field without another
collector or scheduling owner.

The complete affected adapter/charge/contract/history run passed 58 checks plus
nine subtests in 0.74 seconds. Its first new history fixture omitted the API's
required ingestion-availability argument; this was corrected without changing
production behavior. A read-only adapter check on an actual completed native
cycle returned the original -236 W measurement and matching provenance. It did
not acquire sensors, publish state, ingest retrospective facts or renew expiry.
Evidence: `artifacts/shared-terminal-power-20261101.local/CURRENT_ADAPTER.json`.
Immutable source selection and natural history readback remain pending; charge
episode reconstruction still needs a qualified gap/interval/epoch policy.


## Combined terminal-power/result-owner source selection

Immutable 2f0aed9b463f9f2ce8ac9c84eb674173a2f0a950 passed the combined 84-check
plus nine-subtest run in 1.30 seconds under the original resource wrapper.
Its runtime-only component profile preserves the fitted model and physical
configuration. A private shadow publication from the natural 01:20:15 issue
matched all nine numerical products against the same-origin operational state;
terminal-power history and original weather custody passed, and the existing
result file included measured archive headroom. An initial expired-opportunity
command correctly returned awaiting_fresh_origin; it is not counted as a passing
publication. The subsequent single admitted shadow run completed normally.

At 01:21:43 UTC the idle existing worker selected this source. All 27 previous
replay roots remain registered, and the path watcher is active. The original
resource limits, models, UI and weather selection are preserved. Evidence is
in `artifacts/shared-power-health-20261101.local/`: PROFILE_VERIFICATION.json,
SHADOW_RUN.json, SHADOW_VERIFICATION.json and WORKER_ACTIVATION.json. Natural
operational terminal-power/history/result readback remains pending; source
selection is not proof of the next scheduled publication or mature outcomes.


## Explicit charge-window accounting (source only)

`reconcile_charge_window` adds a separate versioned accounting path while
preserving the original interval-accounting API. It requires a mature requested
window, known-at cutoff, terminal stream epoch, bounded interval length and
original source identities. Only explicitly qualified terminal interval means
contribute. Point samples, unknown/changed epochs, late availability and
out-of-window intervals are excluded with reasons; leading/trailing gaps are
retained. Empty supported evidence produces null energy, not a zero-use claim.
Partial sums are explicitly scoped to supported intervals, not the full censored
window. Overlapping or invalid finite intervals are refused.

Milestones remain original references, not proof of charge completion or
recoverable capacity. Ten focused window/context checks pass, including signed
energy conservation, missing data, qualification/epoch/cutoff exclusions,
leading/trailing gaps and overlap refusal. This function has no collector or
operational caller yet. An interval-mean evidence adapter and actual diagnostic
report remain required; the newly retained terminal point samples alone do not
establish measured interval means or capacity qualification.


## Existing held-power authority adapter (source only)

`reconcile_charge_receipts` reuses Solar_PV's actual `parse_power_evidence`,
`build_power_intervals` and `account_power_intervals`. These intervals are
qualified evidence-bounded held readings, explicitly not measured interval means.
Original expiry, sequence/invalid-row barriers and activation cutoff stay with
the existing authority. The adapter applies a known-at cutoff, refuses pooling
relevant terminal epochs, retains original receipt hashes and identifies its
three source runtime files. Missing support returns null energy; partial totals
are scoped to supported intervals and cannot qualify recoverable capacity.

The final stable-source run passed 32 checks plus nine subtests in 0.39 seconds
under the original resource wrapper. Initial fixture cutover was later than its
own original publication; the existing authority correctly withheld that source.
The fixture was corrected to place its synthetic activation before publication,
without changing the authority or weakening cutoff behavior. This adapter is
source-only and performs no database/sensor reads, publication or numerical model
activation. Actual retained receipt-window acquisition with proven activation
and epoch remains required for a physical diagnostic.


The selected 2f0aed9 worker completed its natural 01:25:15 issue at 01:26:10 UTC
with service Result=success. Actual shared state, immutable history and the
existing last-result report agreed: terminal power -171 W remained a measurement
with unknown hardware epoch, its matching original history fact was retained,
archive health reported within quota, and weather retention was CONFIRMED.
`artifacts/shared-power-health-20261101.local/LIVE_VERIFICATION.json` binds the
state/source/emission IDs and original field clocks. This closes the pending
natural adapter/result-owner readback, not scientific charge qualification,
source reversal or the full shared-state plan.


## Actual retained terminal-window diagnostic

Using the configured read-only power account and one REPEATABLE READ snapshot,
the completed 2026-11-01 01:00–01:15 UTC window retained 557 original receipts
(including bounded boundary context). The actual configured activation cutoff
is 2026-09-20T15:18:58.261099Z, also recorded in the existing EFC operations
record. The single relevant source epoch came from parsed original receipts,
not an assumed bank identity. Acquisition used the unchanged bounded wrapper,
read-only transaction, five-second statement timeout and closed connection.

The existing interval authority supported 899.949 of 900 seconds. Terminal
charge was 0 kWh and discharge 0.0664646567 kWh over supported intervals. The
remaining 0.051-second gap is retained as censorship; it was not rounded into
complete coverage or filled with zero power. This is retrospective acquisition
with actual known-at, not proof the new shared fields existed at the old issue.
A second no-database calculation reproduced exact report bytes and identity
f7a0952f4b9b8fd884f455ebe543e845a3899d4b085e985120dafb7f5aa58a52.
Private ORIGINALS.json, DIAGNOSTIC.json and REPLAY.json are under
`artifacts/shared-charge-window-20261101.local/`. This single discharging window
is not a full charge cycle, saturation/absorption/completion diagnostic,
recoverable-capacity measurement or S04/S14 acceptance.

## Observed bulk-to-absorption transition on November 19

On November 19, 2026, the BMS first reported 100% within the retained window
at 10:11:56 MST. OpenHAB persisted the charger transition from bulk to
absorption at 10:19:26 MST. During the next 15 minutes, the bank received
0.384 kWh of terminal charge while the BMS reported 100%. The verified
overlap of those two measurements covered 899.820 of 900 seconds.

| Retrospective charger phase | Interval (MST) | Reported SoC range | Seconds with both 100% SoC and terminal evidence | Terminal charge during that overlap |
| --- | --- | --- | ---: | ---: |
| Bulk | 10:04:26–10:19:26 | 98–100% | 450.186 | 0.3124 kWh |
| Absorption | 10:19:26–10:34:26 | 100% | 899.820 | 0.3840 kWh |

The acquisition retained the original OpenHAB persistence response with 19
charger events. A single read-only repeatable-read transaction captured 34
atomic BMS receipts and 1,127 terminal-power receipts, including boundary
context. The replay used the physical bank epoch, the original power cutover
and the existing Solar_PV interval functions. The totals cover the intersection
of independently supported intervals. Charger phases come from retrospective
event brackets. Historical availability at the forecast origin, physical charge
completion and recoverable capacity remain unknown.

Two offline runs over the same original bytes produced the same diagnostic ID
`aebb5093ffd0ea978c4d0040d9f6720a203fd46fc1e609a44732940ece8ac467`.
The private originals, acquisition and replay are under
`artifacts/shared-state-handoff-20261120.local/r72/phase-window/`.

The same day's first persisted float event occurred at 10:44:46.753 MST.
The preceding absorption bracket supplied 0.1832 kWh of terminal charge over
894.8 covered seconds. An unmapped native status (786) then persisted for
5.130 seconds. The diagnostic accounts for that interval separately. During
the first 15 minutes of float, the terminal delivered 0.1093 kWh over 899.9
covered seconds and the BMS reported 99–100%. This sample demonstrates that a
float indication and terminal discharge can coincide. It does not establish
recoverable capacity or the instant at which the battery finished charging.

Two replays of the retained 37 BMS and 1,127 power observations produced
diagnostic ID `18306752b43085a219a9accac9ca2ac2550b42dbd0de3e9773cf917b5f2f329f`.
The source bytes and replay are in the sibling `r72/float-window/` directory.

### Overnight discharge and return to reported 100%

A 25-hour read-only snapshot covers the preceding afternoon through the
November 19 float observation. Both streams stayed within one source epoch.
The analysis locates the last highest reported SoC before the first observed
minimum and the first subsequent return to that initial SoC.

| Observed segment (MST) | Reported SoC | Terminal discharge | Terminal charge | Missing terminal coverage |
| --- | --- | ---: | ---: | ---: |
| Nov 18 15:49:22 to Nov 19 06:41:18 | 100% to 84% | 2.95725 kWh | 0.0000043 kWh | 4.836 s |
| Nov 19 06:41:18 to 10:11:56 | 84% to 100% | 0.15759 kWh | 2.69747 kWh | 1.033 s |

Reported SoC returned to 100% before the bulk-to-absorption transition above.
The terminal sums cover qualified intervals only. BMS gaps totaled 6.574 and
1.690 seconds respectively. The physical energy stored at either 100% endpoint
is unknown, which leaves round-trip efficiency and recoverable capacity unqualified.

The snapshot is retained in 50 bounded half-hour files. Two offline replays
of the continuous original stream reproduced diagnostic ID
`408bed74bce82c4e4ddfe6a4345fb5bb47f977604f645849f2f04d0c42c34d7f`.
See `artifacts/shared-state-handoff-20261120.local/r72/prior-discharge-recovery/`.

On November 20, a live API read of rule `hex_bms_ttd_smooth` matched
`openhab/rules/bms-runtime-estimator-evidence.js` byte for byte (SHA-256
`8b0e6533517c1ded06b1dd1e7c64b5cf9eb7a3ff3792d05a44ce3e4e5fc6e168`).
The rule can emit zero with positive current and reported SoC at 99% or 100%
when the native time-to-full register supplies no positive estimate. Low
current and unavailable inputs can also yield zero. The installed Solar page
and battery widget both returned the fallback label `Completion unknown`.
An offline run of the matched rule at 99% and 100% produced zero in both
cases and the Earthship server prepared an unavailable runtime label.
See `r72/ttf-current-source.json` for the source and live label fingerprints.

### Overnight discharge still open at the November 20 cutoff

A new read-only repeatable-read acquisition covered November 19 at 10:00 MST
through November 20 at 04:30 MST. The 37 half-hour chunks retained 1,367 BMS
and 41,690 terminal-power rows including overlapping boundary context. The
replay used the original bank and measurement stream epochs and cutover.
Boundary observations were deduplicated when joining chunks.

The last supported 100% reading before the largest observed drop was at
15:49:52 MST. The BMS reached the window minimum of 85% at 03:55:10 MST.
Through that drop, the terminal supplied 2.70338 kWh of discharge over
supported intervals. Terminal coverage was missing for 2.848 seconds. From
the first minimum to cutoff, another 0.12289 kWh of discharge was observed
with 0.163 seconds missing. The final BMS interval covered the cutoff boundary
at 85%. No return to 100% was observed in this window.

The offline command `scripts/report-household-charge-recovery.py` takes the
capture directory and fixed index SHA-256. It identifies the largest observed
peak-to-trough decline and the first observed return to that peak, if present.
If coverage ends early it reports unknown endpoint SoC. Missing power support
leaves energy unknown. The command reproduced all prior supported interval
durations, terminal energies, endpoint clocks and SoC values for the November
18–19 return. The reported SoC and held terminal-power intervals do not
establish physical charge completion, capacity, or a measured interval mean.

The November 20 replay ID is
`6a8dec141644a53a219044d74f3eaf909f2e9738b753af5ba54d2253ba5d06ab`.
The private originals and both replays are retained under
`artifacts/shared-state-handoff-20261120.local/r76/incomplete-charge/`.

### Meter boundary check against installed OpenHAB channels

The November 20 read-only inventory covered 482 Items and 280 links, and
examined the configured Modbus data Things on the Discover BMS and Schneider
battery SunSpec bridges, including unlinked channels. Those bridges expose
point measurements of power, voltage, current and SoC, plus remaining Ah,
cycle/discharge counts and time estimates. Neither configured bridge exposes
a register for integrated bank-terminal Wh or measured interval-mean power.
This inventory addresses the installed configuration. Hardware capabilities
outside the configured channels remain unknown.

The MPPT60 separately exposes native lifetime and daily Wh counters for
energy delivered to the DC battery bus. The November 19 bulk-to-absorption
window yielded 59 persisted readings from each counter. The registers agreed
on a 1,336 Wh increase. At intermediate samples their accumulated increases
differed by up to 1 Wh. The PV-input counter increased by 1,379 Wh across
its own corresponding 59 readings.

| Charger phase across controller sampling interval | Controller output | Terminal charge over supported time |
| --- | ---: | ---: |
| Bulk | 765 Wh | 635.26 Wh |
| Interval spanning phase transition | 25 Wh | 19.77 Wh |
| Absorption | 546 Wh | 359.34 Wh |

The interval bounds use the native lifetime register's persistence clocks,
from 10:04:48 to 10:33:56 MST. Terminal coverage was missing for 0.132 seconds
in total. The separate transition interval preserves the unknown allocation
of its energy across phases. The controller/output and bank-terminal totals
have different physical boundaries. Their difference has no measured
load/loss allocation here. Task 345 remains open for a qualified terminal
interval-mean source.

The original counter responses, installed channel metadata and twice-replayed
diagnostic are in `r76/terminal-meter/` under the private handoff evidence.
The diagnostic ID is
`4cb12927ec376725bd1797ffa0df96b2e74f5861fe185c8d4c1e226ad6c0bc1c`.

### Remaining amp-hours during the measured charge window

For the same November 19 meter intervals, 35 consecutive native BMS
auxiliary receipts passed the existing receipt and sequence validators.
At each meter boundary the comparison used the latest receipt already
persisted there and verified the field's original expiry. The reported
remaining charge rose from 392 Ah to 400 Ah across the bulk interval.
The 15 successive native samples from the final bulk boundary through the
last absorption boundary all reported 400 Ah.

During the absorption interval the MPPT counter still increased by 546 Wh
and the independently held terminal-power readings accounted for 359.34 Wh
of charge over their supported duration. A flat remaining-Ah value therefore
cannot establish that charging stopped or measure the interval's energy.
The data leave recoverable capacity and physical charge completion unresolved.

The retained OpenHAB response, bounded acquisition and matching offline replay
are in `r76/terminal-meter/remaining-ah/` under the November 20 private
handoff. The original response SHA-256 is
`cee2c31ab7f2a91280567b4342df2bbc99dbe0a53c389d3a239a0749e75791a0`.

### SoC gaps and return timing

With `--soc-evidence`, the offline charge recovery report emits v2. Each
discharge or recovery segment includes the count of unsupported SoC intervals
and the bounds of the longest gap. For an observed return it reports the
original SoC and scale observation times, recording time and persistence time.

In the November 18–19 recovery the BMS observed 100% again at
10:11:56.154 MST. Persistence followed 9.044 milliseconds later. The
recovery segment contained 213 gaps, the longest lasting 49.119 milliseconds.
In the unfinished November 19–20 episode, the longest gap from peak to low
was 48.616 milliseconds and the longest from low to cutoff was 11.214
milliseconds. The return observation was absent at cutoff. These times
describe the reported SoC and its evidence coverage. Physical charge
completion remains unknown.

Both captures reproduced their prior v1 output byte for byte. The v1 and
v2 replay receipts are in `r76/incomplete-charge/soc-*.log` in the November
20 handoff.
