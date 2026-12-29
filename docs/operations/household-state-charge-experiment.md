# Retained charger-phase diagnostic, 2026-10-31

The H04 endpoint diagnostic retains the selected operational storage baseline.
It does not qualify a taper/acceptance model, infer capacity from saturated SoC,
or complete S14 or the shared-state plan.

## Originals and interpretation

At cutoff `2026-10-31T23:28:06.198587+00:00`, the existing calibrated-outcome
index contained 94 origins. Its original bytes were frozen with SHA-256
`40072946c62f4f3f2145c579a0a70b2e146eb5d087bf665895210f9f23341f94`.
Eight read-only, one-second-paced OpenHAB persistence requests captured 313
`MPPT60_Native_ChargerStatusCode` events from October 24 through October 31
23:00 UTC. Original responses, acquisition clocks and hashes are retained.
No persistence write or new sensor collector was introduced.

`household/charge_learning.py` verifies original samples, complete scores,
endpoint source pins, forecast identities and original score arithmetic. Each
row keeps its actual selected calibrated-PV/profiled-storage baseline, raw-PV
comparison, initial SoC, physical bank and BMS source epochs. The data has one
bank/BMS cohort with 20.48 kWh nominal capacity. Missing or immature measured
endpoints are excluded, never filled from a prediction or with zero.

Phase is associated only inside a bounded pair of original persisted events;
unsupported codes, invalid barriers, unbracketed endpoints and brackets longer
than 24 hours remain unknown. These are **retrospective event brackets**, not
native acquisition times, confirmed physical phase-transition times or proof
that a stage was fresh/available at a historical forecast origin. The documented
current enum mapping does not establish a historical hardware/mapping epoch.
No row is relabeled as an as-served charger feature. Actual current serving
context has a separate source/expiry contract and rollout evidence in
`household-charge-model-context.md`.

## Candidate and evaluation

The diagnostic fits a median endpoint residual for each initial phase, requiring
at least three training rows for a phase. Unsupported/unseen test phases have
no candidate prediction. A training-only global median residual is the feature
ablation. Both corrections stay within 0–100% SoC and leave nominal capacity
unchanged. The initial phase is not repeated as a future phase schedule, and
this residual correction is not an identified physical acceptance curve.

Whole America/Denver days are held out. Training uses the last two eligible
complete days, a one-day embargo, purged overlapping target windows and actual
label-maturity cutoffs. Physical bank/BMS epochs and horizons are separate
cohorts; each row retains its original selected baseline/model identity. The
reported phase-support count is observational row support, not independent
charge-cycle support. Phase and time of day may be confounded. No fixed promotion
policy, prospective qualification or as-served phase reconstruction is claimed.

| Horizon | Qualified rows | Phase supported | Matched held-out targets | Matched coverage | Selected MAE | Phase MAE | Global ablation MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 hour | 93 | 88 | 47 | 68.12% | 0.61144 | 0.62504 | 0.62447 |
| 6 hours | 88 | 88 | 47 | 73.44% | 1.07710 | 0.84443 | 0.84667 |
| 12 hours | 82 | 82 | 42 | 72.41% | 0.99578 | 1.04131 | 1.11161 |
| 24 hours | 70 | 70 | 31 | 67.39% | 0.76540 | 0.93200 | 0.76625 |

MAE is in SoC percentage points on identical matched measured endpoints. The
candidate worsens overall MAE at three of four horizons. Its six-hour gain is
almost matched by the phase-free global residual. Upper-initial-SoC (>=95%)
slices have only 8/8/8/5 matched targets, with 26.67/32/33.33/25% coverage; the
24-hour upper-SoC MAE worsens from 0.26709 to 1.08139. There are no matched cases
with initial SoC <=30% or target SoC <=20%. Consequently there is no depletion,
storm-trough or full charge/discharge-cycle qualification. Coverage, phase,
upper-SoC and low-SoC slices, overprediction tails and fold parameters remain in
the machine-readable reports, including empty slices.

## Reproduction and verification

`scripts/run-household-charge-experiment.py` reads the frozen acquisition/index
and original scores. Invoke through the existing `household_job_run.py` launcher
and supported Python interpreter with `PYTHONPATH=openhab/scripts` plus the
Solar_PV analytics sources. Required arguments are `--state`, `--acquisition`,
`--output` and `--horizon-hours` (1, 6, 12 or 24). This CLI performs no network
acquisition, model selection, publication or equipment command.

Private originals and results are in
`artifacts/shared-charge-experiment-20261031.local/`. Each `h1`, `h6`, `h12` and
`h24` directory contains immutable index, acquisition, dataset and experiment
artifacts. All four CLI replays yielded identical dataset/experiment IDs; an
existing artifact with different bytes is rejected. The acquisition used the
existing 75-second read budget, eight-request cap and five-second request limit;
experiments and tests used 256–768 MiB, 24 tasks and a 90-second admission.

The final 47 affected checks cover the six S14 accounting/conditional-baseline
invariants, source expiry, original-score mismatch rejection, bounded inventory,
phase bracketing, unseen phase censorship, training/test isolation, separate
physical cohorts and the previously deployed phase-bearing model paths. The
first test run found two fixtures passing strings to the aware-datetime API;
the fixtures were corrected without changing that API or weakening assertions.

The numerical model and services were unchanged by this experiment. S14 remains
open for synchronized terminal/controller/AC boundary reconciliation, continuous
post-100% terminal-energy targets, independent charge/discharge/storm episodes,
identifiable acceptance candidates and full common-feature/serving integration.
Completion ETA stays unknown. Neither Float nor terminal charge energy becomes
extra recoverable capacity or an automatic battery reset.

## Reconcile simultaneous meter intervals offline

Use `scripts/meter_intersection.py` after qualifying the AC and power
packets with the original source policies. Verify the bank and AC topology
and retain the original stream identifiers, receipt clocks and cutovers.
Use the Solar_PV held-power builder for each of `pv.output_power_w`,
`battery.dc_power_w` and `inverter.ac_output_w` with the respective power
and AC parsers. Keep receipt barriers and expired intervals in that step.
Do not use scalar Item history to fill gaps.

Pass those three ordered interval sequences to `reconcile` in that order,
with aware `start` and `end` one elapsed hour apart. The function accepts
up to 6000 intervals per input, matching the larger hourly reader bound.
It validates all three lists, intersects their half-open windows and uses
Solar_PV accounting on the same seconds for all three meters. No common
coverage returns `None`. Measured zero remains zero. Report coverage and
retain each meter's independent accounting alongside the common result.

The balance is controller output plus terminal discharge less terminal
charge and inverter AC output. Retain either sign. DC loads, meter error,
different sample clocks and conversion losses can all contribute. Do not
derive a storage efficiency or adjust bank capacity from this difference.
The calculation is offline and does not grant model selection authority.

Run the focused checks with Solar_PV analytics on PYTHONPATH.

    python -m pytest scripts/test_meter_intersection.py

### Attribute common intervals to recorded phases

Use `partition` from the same module with the three qualified interval
sequences, the same endpoints and an ordered list of disjoint
`(left, right, label)` tuples. Intersect retrospective charger event
brackets with the BMS evidence intervals before supplying the labels.
Split at every observed change. Keep unknown phase labels explicit and
retain uncovered seconds under the returned `None` key. The input bounds
and UTC comparisons apply even when local clocks repeat.

Sum the groups for each energy field and duration and compare them to
the unpartitioned result. Keep the measured terminal charge and discharge
separate at reported 100% SoC. Count dates as well as seconds because
multiple readings from one morning are dependent. Do not use later phase
events or BMS outcomes as historical forecast inputs. For hourly errors,
separate hours spanning a transition from hours entirely in one recorded
phase. Assigning a whole hour to the final observed phase can misclassify
the energy before the transition.

### Prospective controller capture comparisons

The offline `scripts/capture_trial.py` function accepts the frozen
fraction, first and last evening dates, and a mapping of each evening to
either an exclusion reason or three ordered morning-hour comparisons.
Bind the original issue, availability and date selection, verify bank,
stream and topology continuity and intersect the three meter histories
before scoring. Do not reselect an earlier issue when the selected one
has missing inputs. Keep unresolved dates pending until the observation
window closes. Freeze the input packet identities with the output.

Each comparison includes original forecast captured, rejected and
potential energy in kWh, measured controller output in kWh over the
intersection, and supported seconds. The scorer checks energy conservation
and requires 99% common coverage. It prorates each hourly estimate over
the covered seconds, leaving measured energy unchanged. The candidate
credits the predeclared fraction of forecast rejected energy to controller
capture only. No resulting energy is added to the battery.

Report the original, candidate and potential comparator together with
excluded counts, affected days, worse days and maximum hourly errors.
These statistics cannot establish physical acceptance, future performance,
or eligibility for selection. Run the unit suite with
`python -m pytest scripts/test_capture_trial.py`.

### December 23 high-charge observation

On December 23, 2026 from 12:25 to 13:30 MST, the recorded controller
phase was absorption and all three BMS readings in each of 13 consecutive
five-minute intervals reported 100%. The battery DC meter recorded 1.0914
kWh charge and 0.0000 kWh discharge over 3,899.742 covered seconds.
The median interval net charging power was 979 W and the largest interval
mean was 1,843 W. The median midpoint station light proxy was 72.79 W/m².

Seven other intervals in bulk with all charge readings above 90% and at
least one below 100% recorded 1.3882 kWh charge over 2,099.869 seconds.
Median net charging was 2,561 W and median station proxy was 155.24 W/m².
Light differed between these groups. Their power difference cannot
isolate a phase effect. Both groups come from one day.

The nominal storage kernel limits added energy to remaining capacity.
At the ceiling this accounts for no further increase in nominal storage.
The observed DC flow shows why this ceiling cannot establish zero charging
power. Do not add the measured energy to bank capacity, infer recoverable
energy, declare unrestricted solar production or mark charging complete.

The offline function in `scripts/charge_phase_review.py` accepts one bank's
verified ordered five-minute records, original UTC charger events and an
assessment cutoff. Supply interval start, three SoC samples, battery coverage
seconds, separate charge and discharge kWh and the station midpoint proxy
or null. It uses the existing retrospective phase brackets. Intervals
spanning an event and intervals with no closing event remain separate.
The December 23 replay reconciled both energy totals across all 60 records
from 09:00 to 14:00 MST. The 90% boundary is a reporting stratum here.
All bands remain in the review. No phase from this retrospective join
enters a forecast. Run the focused tests with the repository scripts and
openhab/scripts directories on PYTHONPATH.

## Reconcile terminal energy at reported full charge

Use the qualified analytics environment and a private directory of retained
hourly energy originals. Run under the normal offline admission launcher,
in small batches. For example, the inner command for one day is

```sh
PYTHONPATH="openhab/scripts:$HOME/Solar_PV/analytics/src" python3 -BP \
  scripts/household_terminal_saturation.py "$originals" \
  2026-12-26T01:00:00Z 24 --known-at 2026-12-29T03:52:00Z
```

This emits one JSON record per UTC hour, up to 168 per invocation. Keep the
input hashes and output private. The source must have arrived by the stated
assessment time. Missing files emit `missing_original`. An identity failure,
wrong hour or future receipt stops the run. Check the exit status before
using any partial output. The prospective PV score archive can skip an hour
when a job yields or its selected forecast has expired. For retrospective
analysis, recover missing hours separately with the existing read-only
openHAB energy capture and retain actual retrieval times. Never insert
those records into the prospective archive or recreate a missed score.

The partition uses the original bank epoch, power policy and supported
intervals. It splits held power where a persisted SoC reading becomes
usable or expires. `at_100`, `below_100` and `unknown_soc` must sum to
`total` for charge, discharge, covered time and gaps. Positive charge and
the magnitude of discharge are separate kWh quantities. A null energy
means no power coverage. The two directions remain observable when the
percentage is pinned. Neither direction identifies recoverable storage.
No controller power, AC energy, nameplate capacity adjustment, completion
estimate or equipment command is derived from this accounting.

The 72-hour check ending December 28, 2026 at 18:00 MST matched the
existing five-minute energy summaries in every hour. Three missing files
were retrieved later from openHAB for this retrospective check only.
Across 36,193.565 seconds of matched terminal power and reported 100%,
2.225936 kWh entered and 0.111188 kWh left the terminals. Another 2.172
seconds at reported full charge lacked power coverage. A separate native
phase review found 16 qualified five-minute intervals with three full
readings and an absorption bracket. Those intervals saw 1.592144 kWh of
charge. This subset uses sampled SoC and whole intervals, so its totals
are not interchangeable with the exact supported-time partition.
