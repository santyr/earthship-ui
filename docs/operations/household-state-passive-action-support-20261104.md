# Current passive-action hypothesis support

A new read-only audit refreshed the older October 31 evidence snapshot before
assessing H02 (vent/window/fan), H03 (shade/solar admission) and H05 (combined
passive actions and later fan energy). The 2026-11-03 UTC persistence window
returned 30 ChargerStatus events, 30 native charger-code events and 359 BMS
SoC events. These are retrospective persistence timestamps, not native
as-served freshness or action labels.

The actual advice journal contains 2,542 reports and zero retained action
events, physical feedback, shade predictions, shade scores or shade episodes.
The dedicated shade-observation journal is not configured. The installed shade
profile has an empty slot list and commands disabled. A bounded OpenHAB Item
name discovery found 13 shade/window/vent/fan substring matches, including
preferences and environmental sensors. Such names do not establish position
feedback; this filter is not an exhaustive semantic inventory of all devices.

Current reports for each hypothesis are retained under
`artifacts/shared-learning-reader-audit-20261104.local/`:

- `CURRENT_LEARNING_CONTEXT.json`
- `PASSIVE_SUPPORT_INVENTORY.json`
- `H02-CURRENT-DECISION.json`
- `H03-CURRENT-DECISION.json`
- `H05-CURRENT-DECISION.json`

The support inventory ID is
`77cb2bc35b8e97c4b662769aa6297f10de71a5a031757f952823571feaf93a63`.
It pins the actual installation profile, UI zone catalogue and context audit.
The decision reports distinguish the four UI target zones from installed
position sensors. They record zero qualified shade-position episodes, unknown
vent/fan episode support, no evaluated action-conditioned candidate, and
unsupported action effects. No measured benefit is assigned, including zero.
The selected native thermal baseline and usable temperature history remain
valid inputs for their existing purposes.

H02 needs verified opening durations and fan power paired with temperature
and AC outcomes. H03 needs independent positions, installation epochs and
glazing-to-zone solar-admission mapping paired with later temperatures. H05
needs confirmed action sequences, later fan/AC use and comfort outcomes, with
comparable episodes and confounder analysis. Current-position prediction
evidence would still not establish intervention benefit. No hardware was
commissioned and no missing history was replaced with commands or previews.

Existing action/episode/history regression suites passed 51 tests and
24 subtests in 0.66 seconds under the unchanged 256/512 MiB, 24-task,
90-second profile. These tests qualify their existing software boundaries,
not unavailable physical observations or a completed S13 candidate pathway.
Reproducible thermal-action candidate features/evaluator hooks, complete
zone/season comparisons and the remaining original S13 criteria stay open.
The current reports replace no historical experiment artifacts and perform
no training, selection, equipment action or production configuration change.
