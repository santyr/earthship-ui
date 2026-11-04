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

## Shared candidate feature preparation

`household/thermal_action_features.py` adds a pure development adapter over
the existing v2 shared feature builder. Callers must supply eight distinct
registered source mappings: measured air, mass proxy, outdoor temperature,
wind, glazing-plane irradiance, shade opening, vent opening and fan power.
The adapter validates original ledger fact identities, bounded reads, explicit
units, point-in-time availability, expiry and source epochs. Commands cannot
be supplied as facts; operator reports and derived position previews are
unavailable for measured-position features. Glazing irradiance alone may be
an explicitly retained derived estimate, with that status preserved in the
shared feature vector. Array-PV scope is refused.

Candidate-only interactions include indoor/outdoor temperature difference,
opening-weighted temperature difference, wind/opening and a linear
solar-aperture proxy. The latter is a declared feature approximation, not
absorbed thermal-mass heat or a qualified shade-action benefit. Unknown
inputs yield `None` and named missing dependencies rather than zero. The
cohort identity includes the source registry and per-role sensor epochs.
Fan power and thermal features share one origin and knowledge cutoff; this
does not itself implement a forecast action schedule or energy integration.

42 feature, learning and episode tests plus 15 subtests passed in 0.69 seconds
under the existing 256/512 MiB, 24-task and 90-second profile. They cover
command/preview exclusion, air/mass distinction, array-PV refusal, missing
action inputs, explicit estimated glazing forcing, epoch splits and replay.
No learner, selected numerical coefficients, service or hardware was changed.

This supplies reusable candidate feature preparation, not a completed S13
model/evaluator integration. Observed duration features, explicit solar-angle
inputs, integration with retained native candidate datasets, later-episode
and season comparisons, and physically qualified action labels remain open.
The missing-evidence decisions above remain in force.

## Retained solar-angle candidate features

`attach_candidate_geometry` now binds the candidate vector to an exact
validated `NativeGeometrySeries` point and its original descriptor. It reuses
the retained native elevation/azimuth, without calculating another solar
position, querying OpenHAB or changing the existing geometry classes. Geometry
computed after the vector's knowledge cutoff is refused; absent exact points
do not fall back to interpolation or today's geometry.

Callers explicitly declare glazing azimuth, tilt measured from vertical and
absence of overhang. The adapter computes the nonnegative dot product of the
solar direction and glazing normal, with zero direct incidence below the
horizon. Tests use the owner's 165-degree azimuth and 25.5-degree tilt from
vertical: alignment approaches one, higher seasonal sun and side azimuth
reduce incidence, and night yields zero. An overhang declaration is refused
until an actual shading model is provided.

The serialized feature retains both angles, glazing declarations, native
geometry identity and incidence rule. Its cosine is neither transmitted
irradiance nor absorbed thermal-mass heat; those qualification flags and
action-effect authority remain false. Existing glazing-plane forcing remains
a separate input, avoiding double application of incidence to that forcing.
No transmittance, thermal efficiency or learned coefficient is fabricated.

25 candidate/geometry-calendar tests passed in 1.56 seconds under the
unchanged 256/512 MiB, 24-task and 90-second profile. Native packets in these
tests are explicitly synthetic and verify binding/geometry behavior, not
astronomical accuracy or actual temperature response. The implementation is
source-qualified only; production sources/models remain unchanged. Duration
features, native candidate dataset/evaluator integration and physical outcome
qualification remain unfinished S13 work.

## Observed position duration

`thermal_action_duration.observed_position_duration` derives a bounded
lower bound on how long a measured shade/vent position has been supported.
It uses original history fact validation, actual knowledge clocks and native
validity intervals. It stops at position changes, sensor epochs, observation
gaps, ambiguous clocks or unqualified observations. A currently missing, stale
or estimated position produces unknown duration, not zero. Late corrections
cannot alter an earlier origin. It never claims physical action onset.

38 duration/action/episode tests and seven subtests passed in 0.65 seconds.
An initial resource defer was retried only after all three named reserving
scopes were confirmed terminal; the 256/512 MiB, 24-task, 90-second profile
was unchanged. These are source fixtures, not new measured house history.
The helper remains a development feature: native candidate dataset/evaluator
integration and real held-out action/season qualification are still pending.
