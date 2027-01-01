# Can the Earthship act on its forecast?

**Engineering review • December 30, 2026**

Reviewed [earthship-ui at f90916a](https://github.com/santyr/earthship-ui/tree/f90916a8f3d7cd7f5e99bd94a0214c78176b42b8) against the [original revision 4 plan](../earthship-shared-state-plan-2026-10-26-v4/FULL_PLAN.md). Read the [acceptance register](../plans/earthship-solar/shared-state-acceptance.md) for the evidence still needed and the [master goal](../plans/earthship-solar/Earthship-Solar-Thermal-PV-and-Shades-Master-Goal.md) for implementation order.

**HOME follow-up.** The [deployment and outcome record](../operations/home-solar-evidence.md) checks the selected releases directly. HOME uses v6 around v4 accounting and independently advancing shared forecasts. All ten private December 29 handoff documents were found and their hashes verified. Statements below about repository coverage describe the original review.

The [January review](../operations/home-solar-evidence.md#january-review-for-the-household) supersedes the earlier console and outcome reader inventory for release decisions. The original observations below remain the baseline for replay.

## Decision

Keep the immutable household state, its original forecasts and the independent observation and protection paths. Finish the work between **a consistent forecast** and **an informed household choice**. The project has demonstrated the former on real issues. It has yet to demonstrate that routine operation consistently compares alternatives, improves consequential decisions and learns from their outcomes.

Start with one difficult case. On the morning of December 22, would the household have been right to count on a battery recharge and enough passive heat for the night? Replay the answer that was available then, compare it with what happened, and carry the same evidence through a contrasting clear day. Require the system to say when evidence is missing. Only after the existing answer is reproducible should a new solar or thermal model be allowed to change it.

This audit examined repository code, isolated tests and dated HOME reports. It did not query HOME, operate equipment, recover private receipts or inspect the currently selected live release. Dates below identify observations in the records. Neither GitHub main nor the newest model file identifies every running producer and reader.

## How well the project serves the household

| Household question | Evidence | Assessment and next decision |
|---|---|---|
| Do the screens agree? | The [December 29 review](../operations/household-state-consumers-20261220.md) matched 658 files across 22 unit roles. Generation 29738 agreed across the confirmed root, OpenHAB and nine views. Ten Denver PV totals matched 500 interval portions. | Strong evidence for consistency at that issue. Keep the common root. Extend parity checks through changing observations, failed domains, forecasts crossing midnight and new scorer versions. |
| Can I still see the house when forecasting stops? | [Delivery and alarm tests](../operations/household-state-consumers-20261220.md) include a 661.977 s coverage gap despite successful dispatches, and a different 312.923 s thermal gap during continuous overall coverage. Alarm fixtures retained measured priority. | Count valid seconds per domain and what reached the screen. Show the missing product and reason. Never let a successful timer, a stale forecast or another healthy domain mask the gap. |
| Can we count on recharge? | For the [December 23 08:00 MST endpoint](../operations/multiday-outcomes-20261223.md), actual SoC was 52%. Multiday candidates at 24, 48 and 72 hours were 68.84%, 73.08% and 75.54%. The last day paired 3.831 kWh modeled capture with 0.383 kWh measured controller output and 5.598 kWh modeled demand with 4.891 kWh inverter output for the 24 h case. | The 24 h forecast was optimistic by 16.84 percentage points. Most of the discrepancy had appeared by dusk. Check radiation, terrain, snow and sensor quality, then conversion, acceptance, loads and gauge response. Controller output alone cannot identify available sunlight. |
| Is the longer forecast safer? | [72 h mean absolute error](../operations/multiday-outcomes-20261223.md) was 2.0745 vs 2.2118 percentage points for holding charge over 557 overlapping pairs. The candidate lost on 9 of 12 eligible spaced pairs. In 2,502 hours of historical coverage the measured minimum was 52%, with gaps. | Keep extended estimates conditional. Crossing skill at Plan ahead (≤40%) and Conserve (<30%) is unproven. Neither boundary replaces the independent 12% measured alarm or the 10% planning cutoff. |
| Will the hallway overheat? | In the [December 20 comparison](../operations/hallway-curve-comparison.md) the recent-cycle baseline won at 1, 6 and 12 h. At 6 h, MAE was 0.617°F versus 0.996°F issued, but the worst overprediction rose from 3.41°F to 3.60°F. At 24 h, persistence won 1.016°F to 1.106°F. On December 22 the forecast high was 8.07°F too high. | Do not automatically switch to either baseline. Score peak time, temperature crossings and cold mornings by independent weather episode. These are hallway outcomes. They do not validate separate rooms. |
| Can changing demand help? | The [demand study](../operations/household-demand-20261220.md) on 91 remaining-55-minute pairs showed 57.9 vs 95.0 W absolute error against constant load, but 3.957 vs 3.185 kWh cumulative underprediction. A separate weather adjustment had no held-out matched cloudy daytime targets. | Existing demand estimates are useful but can underbudget. Keep the baseline and quantify downside. Do not recommend saving energy already absent from the historical cloudy-day profile. |
| Which shades should move? | The [action inventory](../operations/thermal-action-evidence-20261220.md) found no independently confirmed physical values in the reviewed ledgers. December 29 had 26 preview slots, zero mappings and zero manual targets. | Simulate conditions and publish the reasons advice is withheld. Position effects, savings and motor authority require different evidence. A display toggle or an acknowledgement cannot fill that gap. |

**The most useful joint experiment is already in the archive.** The December 22 overcast case coincided with optimistic multiday electricity candidates and an overly warm issued hallway forecast. These records have separate forecast origins. Compare them as evidence about the same weather episode, keeping their issue times and selection status distinct. Provider cloud cover was already near 100%. On December 23 substituting observed outdoor temperature and the station light proxy changed the hallway peak error from +5.40°F to −10.25°F. Neither a fixed cloud penalty nor treating the lux conversion as a calibrated meter is defensible. Use the paired miss to test a shared cause, then try to disprove it with contrasting cases and separate receiver errors. Do not fit and evaluate on the same incident.

## Where the architecture works and where it stops

### One household state with several clocks

The [snapshot checks](../operations/forecast-snapshot-binding.md) show observations advancing while the original forecast remains fixed. Preserve observation time, knowledge time, issue time, expiry and confirmation separately. A new temperature reading can invalidate an action without issuing a new forecast. An OpenHAB projection can skip an intermediate generation. Match identities and coverage, rather than comparing endpoints merely because two HTTP calls were simultaneous.

The [server presentation layer](../operations/server-presentation-calculation-migration.md) already prepares views. Trace `src/server/presentation/plugin.js`, `forecastInputsReader.js`, `forecastProducer.js`, `sharedStateReader.js` and `src/lib/presentation/state.js` together. Extend the current delivery path. Another polling store or client-side reconstruction would create a second answer. Preserve independently acquired live conditions and alarms when forecast views expire.

### A specific mismatch to resolve with Solar_PV

The [Solar_PV contract at 717c715](https://github.com/santyr/Solar_PV/blob/717c715ba8bd5366e99632129cea6ad2cdd58007/docs/architecture/cross-repo-contracts.md#stable-energy-analytics-ui-boundary) describes a v4 accounting payload and a v5 successor. The [November rollout](../operations/household-state-analytics-rollout-20261101.md) and [December inventory](../operations/household-state-consumers-20261220.md#energy-analytics-and-reserve-provenance-on-december-26-2026) document v6, and the [UI parser](../../src/lib/energy/analyticsResult.js) accepts v1 through v6. The [CI pin](../../.github/workflows/ci.yml) and the installed analytics releases serve different purposes. Passing against that pin cannot prove the deployed contract.

Before changing formats, record the exact collector, UI publisher and quality reader in service, including their projection sources and database write rules. Round-trip the actual accounting payload and separately advance the household forecast while accounting lags. Confirm that the Energy view retains measured accounting if forecasts expire and cannot fall back to a stale embedded forecast. Preserve the original database projection for historical analysis. Resolve the version discrepancy with the electrical owner before retiring an adapter.

### Selection, calculation and confirmation

Under [openhab/scripts/household](../../openhab/scripts/household), follow `source_handoff_worker.py` through `forecast_compute.py`, `state_cycle.py`, `state_publication.py`, `state_confirmation.py` and `state_advice_originals.py`. The active path uses original component selections and product-specific weather and thermal owners. Direct Python calls to `forecast_selection.select_forecast_inputs` found by source search were in tests. Implementing another selector to match an old filename would increase ambiguity. Trace one real issue through the owners actually selected.

The [weather collector](../operations/weather-collector-reuse.md) reported 167 successful hours of 168. Reusing an existing profile is different from making no provider requests. [Worker accounting](../operations/household-worker-accounting.md) measured 64.05–64.45 s to confirmation for three issues and only 3.766–3.771 s inside the numerical graph. Eight distinct keys per issue had no repeated evaluations **and no cache hits**. Five of 19 scopes lacked complete accounting. These results do not establish a speedup or one physical radiation calculation across consumers. Measure wait, acquisition, validation, archive I/O, calculation, commit, confirmation, delivery and scoring separately. Avoid optimizing the model kernel first.

The [native solar reconstruction](../../openhab/scripts/weather_learning/solar_components.py) already conserves incident energy before terrain masking. The [hallway model](../../openhab/scripts/hallway_curves.py) explicitly consumes horizontal radiation. [Common thermal weather](../../openhab/scripts/household/common_thermal_weather.py) pins that legacy meaning and reaches into private preparation stages. A common provider and matching clocks are insufficient. Expose one immutable resource **before** PV-specific adjustments, deliver the thermally urgent prefix first, then extend the same result without blocking confirmed short-horizon work. Keep the existing horizontal feature for exact replay and refit any changed predictor.

### The missing comparison

[The scenario evaluator](../../openhab/scripts/household/scenarios.py) supports an explicit baseline plus up to seven alternatives, a prescribed schedule and dependency checks. Direct call-site search found tests only. The [source handoff](../../openhab/scripts/household/source_handoff_worker.py) and [observation worker](../../openhab/scripts/household/observation_worker.py) supply empty candidates and capabilities. The [cycle](../../openhab/scripts/household/state_cycle.py) seals a baseline. [Advice](../../openhab/scripts/household/advisories.py) requires a candidate's scenario identity to match that bundle. [The retained thermal comparison](../../openhab/scripts/household/state_scenarios.py) explicitly represents the baseline. This does not negate existing risk messages or separate legacy rule-based guidance.

Do **not** weaken the identity comparison or label every alternative “baseline.” Compare separate, internally valid child results under one immutable parent decision. Make hold, hypothetical, eligible and withheld results distinct through publication, the UI, and outcome review. An unknown shade position should survive this whole journey without becoming a false recommendation.

### Structural coupling

An audit of the 205 direct Python modules in `openhab/scripts/household/` counted 37,467 source lines. Static `from` imports at module top level gave 784 distinct directed sibling edges and no cycles. Including nested and conditional imports gave 1,121 edges and a largest mutually reachable group of 79 modules. This is structural exposure, not proof of runtime calls. Both `source_handoff_worker.py` and `state_archive_catalog.py` reference 30 siblings. Reciprocal links include thermal inputs and common weather, and publication and confirmation.

To reproduce, parse each direct Python file with `ast`, inspect level-one relative imports (including `from . import sibling`) and absolute `household.<sibling>` `ImportFrom` nodes, keep only other direct modules, deduplicate ordered pairs, and compare top-level statements to a full AST walk. Exclude dynamic imports and subpackages. Count connected groups by mutual reachability. Make the first two dependency cuts around a frozen weather input contract and a neutral publication record validator. Preserve historical replay adapters. Reject new dependencies from pure calculation into persistence, UI, acquisition or control.

## Evidence that must survive the transition

- The [December 26 reader incident](../operations/household-state-consumers-20261220.md#independent-reader-repair-and-delivery-rollout) showed that a primary issue could succeed while extended scoring or delivery failed. Upgrade readers first. Exercise old and new writers, scorer, archive and projections in a disposable release pair. Verify matured outcomes after rollout.
- The [consumer review](../operations/household-state-consumers-20261220.md) still describes eight legacy surfaces, actual loopback reads and gaps in identifying callers. Maintain a replacement, fallback and retirement decision per consumer. [Recovery drills](../operations/household-recovery-drill-20261220.md) support specific failure cases. A disposable rehearsal cannot establish live reversal or power-loss behavior.
- Preserve the [fixed forward DC test](../operations/multiday-outcomes-20261223.md#fixed-forward-check-for-the-dc-adjustment). Its 30 exact starts run from December 24, 2026 to January 22, 2027 at 08:00:15 MST. The final 72 h target matures January 25. Preserve the original 21.383275373198686 W adjustment and scoring policy. No tuning, replacing missing starts or declaring a winner from partial outcomes. Use a separate cohort for new work.
- The root limit is 512 KiB. Numerical cache limits are 32 MiB and 1,024 entries under the present graph. The repository's 30 tracked shared-state report files are historical slices. The ten named v4 closeout documents are absent at those exact tracked names. Check private HOME evidence before calling any missing. Keep private records outside the public tree.

## Verification in an isolated checkout

These checks used source at `f90916a`, Node 24, Python 3.12 and the [pinned Solar_PV analytics revision](https://github.com/santyr/Solar_PV/tree/24d2e8984810cb596fe9792768510a356786f709). They assess the starting software. No HOME configuration or equipment was involved.

| Check | Result |
|---|---|
| Acceptance discovery | Original plan integrity passed. The scan covered 971 Python test files with no parse errors, 117 checklist items across 23 tasks, 34 invariants and eight gates. See the [name and evidence review](../plans/earthship-solar/shared-state-acceptance.md#release-decisions). |
| Python domain and integration selection | Of 911 tests, 891 passed on the first run. One failure and 19 setup errors concerned the environment's interpreter provenance. All 36 tests in the affected files passed on rerun with a user-owned interpreter copy. All selected tests passed across the two runs. A focused 400-test run also passed and overlaps this selection. |
| Frontend and server | 3,472 unit tests in 240 files passed, as did 95 selected Node tests. The production build succeeded with existing Home accessibility warnings about focus and the Rain button description, and large chart and icon chunks. |
| Playwright fixture project | 172 passed, four skipped, four failed. The Home power-flow tile body measured 73 px for 72 px available, in settled and stale or long-content tests at 1340×800 and 1280×720. The standard browser download was unavailable. The run used a temporary Chromium 149 executable and fixture configuration outside the checkout. Recheck with the supported browser and fonts before changing layout. |

To reproduce, use the project's supported dependency environment, including Solar_PV analytics and the repository's test import paths. Use a copied virtual environment interpreter for receipt tests if the system binary fails the runtime ownership check. Keep the checks intact. The commands below show the selections, with the normal browser command for HOME. The fixture run includes the layout files. It excludes the separate sensor integration project.

```bash
npm run test:unit -- --maxWorkers=3
npm run build
node --test --test-concurrency=1 tests/shared-*.test.mjs tests/presentation-*.test.mjs tests/mainui-shared-solar.test.mjs tests/server-{multiday-cutoff,storage}-presentation.test.mjs
python -m pytest -q openhab/scripts/test_household_state_*.py openhab/scripts/test_native_solar_components.py openhab/scripts/test_shade_position_observations.py openhab/scripts/test_shade_thermal_orchestration.py scripts/test_hallway_alignment.py scripts/test_review_forecast_weather.py scripts/test_review_pv_delivery.py
npm run test:e2e
```

These results do not qualify a model, a physical sensor, a deployed release or an intervention. Verify against live evidence on HOME using the [staged acceptance process](../plans/earthship-solar/Earthship-Solar-Thermal-PV-and-Shades-Master-Goal.md#9-execution-order-and-proof-of-completion).
