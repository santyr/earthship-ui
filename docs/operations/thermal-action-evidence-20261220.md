# Thermal action evidence on HOME, December 20, 2026

Keep the current hallway air forecast. No measured intervention effect is
qualified for any zone. The review adds offline evaluation hooks only.
Shades remain excluded from the selected model.

## Live observations

At 21:48:10 MST, generation 25013 declared 67,297 records. The three
selected ledgers contained 16,771, 32,762 and 17,764 entries. The read used
the active forecast family's verified capture configuration and original
history reader. The current pointer stayed byte-identical during the read.

The index contained 13,997 facts with thermal keys. The December 14 count
was 10,415. The action inventory stayed at 52 originals. We opened each,
checked event and availability clocks against its index and found no
correction chains. There were 11 thermal journal events, 39 feeder events
and two load events. By evidence type there were 11 operator reports, one
observed request and 40 transport acceptances. No record contained a
confirmed physical value or linked recommendation. An operator report alone
cannot establish a change of state, its duration or its cause.

The census covers the selected shared ledgers. It cannot establish the
absence of actions in the home, or rule out other evidence in openHAB
persistence. Key classification is a discovery aid. It cannot substitute
for a verified sensor binding.

### South planter fan

The installed rule matched `openhab/file-config/automation/js/south-planter-fan.js`.
It maps the fan to `SouthOutlet_Outlet1_Switch`. A search for a fan by Item
name alone misses that mapping. The live inventory of 517 Items included
the switch and no power Item under the SouthOutlet prefix.

For December 14 07:00 through December 21 04:00 UTC, the default openHAB
persistence endpoint returned 233 ordered points at 144 distinct times.
There were 41 OFF/ON pairs, 42 ON/OFF pairs, six ON/ON pairs and 55 single
ON values. Both page requests returned the same counts and endpoints.
Never add the two pages. A transition can appear as a chart step with
both values at one timestamp. These aggregate results alone do not establish
the physical switching order. The longest gap was about 16.9 hours.
The configured strategy includes change-based persistence and startup
restore. No duration, wattage, airflow or measurement availability clock
was reconstructed from these points. Even a verified outlet state would
need a measured power source and zone mapping to assess combined effects.

| Hypothesis and scope | Decision | Evidence still needed |
|---|---|---|
| H02, hallway air and fan or vent | No qualified incremental prediction or physical effect | Matched opening feedback and duration, fan watts, wind, indoor and outdoor temperatures and synchronized AC intervals |
| H03, hallway or room glazing | No shade predictor selected or effect assigned | Zone and glazing mapping, feedback, retained solar geometry and admission, and later comparable seasons |
| H05, combined passive actions | No demonstrated fan savings or retained comfort benefit | Joint action episodes with measured fan use before and after, weather, occupancy or response evidence, and later air and AC outcomes |
| Other rooms and building mass | No transfer of hallway accuracy | Independent sensor epochs and verified zone or mass targets |

Heat-triggered actions, simultaneous changes and household responses can
confound observed associations. A hypothetical fan schedule must affect
both thermal and electrical projections over identical intervals. An
already-off interval offers no incremental saving.

## Offline comparison

In `openhab/scripts/household`, call
`thermal_action_dataset.build_thermal_action_dataset` with at most 512
original shared scores, original feature vectors by forecast origin ID and
an offset cutoff. Supply a single forecast cohort, feature cohort and lead
per comparison. The forecast cohort includes the air sensor epoch and
selected model. The join validates score arithmetic, input snapshot and
feature clock. Keep published and forecast input snapshots separate.

Call `thermal_action_evaluation.evaluate_thermal_candidate` with the sealed
dataset, retained prediction receipts and a policy fixed before evaluation.
Training labels must precede midnight in Denver on each held-out issue
date, including both daylight saving transitions. Do not equate local dates
with independent physical action episodes. An observation of zero fan power
counts as a value. A missing reading does not.

Read the comparison's support field alongside the common scorer. The latter
describes supplied vectors only. Overall coverage includes mature scores
missing their original vectors. Inspect measured days for each role and
both directional temperature errors. Statistical criteria alone cannot
select a model. Original-query replay, independent training custody,
whole action episodes, later seasons and feature ablation remain separate
checks. The evaluator does not fit, publish, actuate or change a timer.

The private HOME evidence packet is under
`artifacts/thermal-action-review-20261220`. The read-only job used a
512 MiB ceiling, 24 tasks and 27 seconds with isolated networking. SQLite
used connection-local memory for temporary sorting. No database setting
was persisted. To roll back the source, revert the offline comparison
commit. There is no production rollback step.
