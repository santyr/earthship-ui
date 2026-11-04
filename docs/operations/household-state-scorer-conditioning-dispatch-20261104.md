# Historical scorer conditioning-source dispatch

At 2026-11-04 05:36 UTC, the actual scheduled thermal scorer withheld scoring
with `validation_refused` at `production_thermal_source.py:103`: the captured
weather context's runtime differed from the executing source. The 05:41 and
05:46 exits were separately verified resource-admission deferrals (75).

The pinned current dispatch selected historical deployment `8b274859...` from
`20261101-5b78534b07f44c55a8ff94f380c21420/final`. Its fitted runtime and model
helper match the current release, but `weather_learning/provider.py` differs:
historical `7775f285...`, current `a324aad5...`. The existing two-field
compatibility check therefore admitted this historical source to a current
worker whose original-context validator correctly refused it. Private evidence:
`artifacts/shared-analytics-commit-rollout-20261104-v2.local/SCORER_DISPATCH_DIAGNOSTIC.json`.

The source repair requires equality of the complete declared v1/v2 conditioning
source closures in addition to the fitted runtime and model helper. Both the
selected historical dispatch and the current worker's bounded historical model
list apply this check. A changed or missing conditioning source sends historical
work to its original sealed worker; the current slot excludes it from in-process
history. No archived source, context, issue clock or fitted artifact is changed.
Original lifetime, slot rotation and the 31-selection inference limit remain.

Two regressions first reproduced the wrong current-worker execution for changed
provider and v1 shade-origin sources. Additional checks cover complete declared
closure coverage, missing source manifests, compatible execution and exclusion
from the current worker's history list. An existing retained-interpreter test
fixture was updated to mock the actual `_producer_records` registry boundary;
mocking `producer_roots` no longer controlled interpreter selection. Early runs
also exposed missing analytics/weather test import paths; production was not
changed to work around test setup.

All **49** affected dispatch, lifetime, retained-worker, slot and shared thermal
schedule regressions passed in **26.62 seconds**, using the original managed
256–512 MiB, 24-task, 90-second profile. `SCORER_TESTS.xml` is retained alongside
the diagnostic. These routing tests do not constitute natural outcome scoring.

Source qualification and deployment are separate. The running native family
still selects `9effd7b`; this repair requires a closed same-model package,
matching writer/entry-point binding, guarded handoff and natural historical
scoring before it is operationally qualified. The full shared-state plan,
normal learner verification, complete retention/lifetimes and recovery remain
open. Collection and model actuation authority remain disabled.
