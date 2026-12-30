# Earthship UI master goal · One household state for decisions about heat and power

**HOME · v2 · December 30, 2026 · America/Denver**

[Start the HOME agent](HOME-Earthship-Solar-Agent-Prompt.txt) · [Architecture and operating evidence](../../audits/2026-12-30-shared-state-review.md) · [Shared-state acceptance](shared-state-acceptance.md) · [Detailed engineering requirements](physical-models.md)

[HOME release checks and results](../../operations/home-solar-evidence.md) · [Evaluation protocol](evaluation-record.md)

## What the household should be able to decide

On a cold morning with clouds expected tomorrow, **can we count on enough heat and electricity through the next night, and would changing anything now help?** From one screen, a resident should see what has been measured, what will probably happen if the household continues as usual, the first time comfort or battery reserve is at risk, what could change that outcome, and when to look again. The next morning the system should be able to explain what actually happened, including what it got wrong.

Finish the common household state and use it to compare ordinary behavior, passive solar admission, ventilation and genuinely flexible loads. Make electricity production and thermal performance equally important. When a choice depends on missing information, say which observation would change the answer. Preserve a useful live console even if every forecast, archive operation or external service fails.

**Starting judgment.** The [December review](../../audits/2026-12-30-shared-state-review.md) found coherent published data on a real issue, consequential errors during cloudy weather, and a gap between the tested scenario engine and the operating advice path. Keep the existing acquisition, archive, graph and publication mechanisms. Prove the whole path for one decision first, then improve the physics behind the same interfaces. Retain each previous producer so earlier predictions remain reproducible.

## 1. Working agreement on HOME

Read [AGENTS.md](../../../AGENTS.md), the review and the [acceptance register](shared-state-acceptance.md). The [revision 4 plan](../../earthship-shared-state-plan-2026-10-26-v4/FULL_PLAN.md) defines the shared-state invariants and release gates. This goal sets implementation order. [Physical models](physical-models.md) is part of this goal and retains the equations, configuration, experiments, UI requirements, commissioning conditions and source map. Keep the existing filenames so other projects can continue to point here.

- Verify local changes, running units, selected release and model profiles, original receipt readers, source and mapping epochs, scheduler budgets and rollback references before editing. Trace what runs. Git history and a passing helper test alone cannot identify it.
- Implement with existing sensors, intake and admitted resources. Preserve private configuration, unrelated worktrees, deployment pins, selected forecasts, independent protections and original records. Keep location, raw household data and bindings on HOME.
- This release is **read-only for equipment**. No commissioning, new movement queue, schedule, preference changes, equipment commands, protection changes or implicit approval. Existing manual controls retain their paths. Only deploy within current authority. Test against disposable fixtures and archived inputs first.
- Keep one evidence record as described in the register. Reconcile [outstanding work](../outstanding-work.md), including archive capacity and legacy backlog, against actual receipts. Apply no historical cutover from an unchecked box.

### Ownership across the Earthship

| Owner | Contract with this project |
|---|---|
| OpenHAB and existing telemetry adapters | Own physical observations, alarms, manual actions, device permissions, overrides and schedules. Preserve original event and receipt clocks through weather station, LoRaWAN and other adapters. Greywater, the Lightning Goats feeder and nightly policy remain independently controlled. Their observed demand stays in the energy balance. |
| [Solar_PV](https://github.com/santyr/Solar_PV/blob/main/docs/architecture/current-system.md) | Owns electrical meaning, topology, mapping, meter boundaries, hardware constraints and history. Check its agent guidance, [cross-repo contracts](https://github.com/santyr/Solar_PV/blob/main/docs/architecture/cross-repo-contracts.md) and [forecasting reference](https://github.com/santyr/Solar_PV/blob/main/docs/operations/pv-forecasting.md). Reconcile differences at the adapter. Keep the household forecast in earthship-ui. |
| Earthship UI on HOME | Owns the selected issue, shared computation, model comparison, conditional advice and outcome review. The server prepares views. Svelte renders them through the same-origin interface. Neither a browser nor an OpenHAB rule selects a different model. |
| [LEX](https://github.com/santyr/lex/blob/main/TRACKER.md) and [Lexmem](https://github.com/santyr/lexmem/issues/6) | May later consume a permitted, redacted account of a decision and its outcome. Household service must work with no memory system, network export or agent present. No downstream record can grant equipment authority. |

## 2. Finish shared state as a coherent architecture

Keep the current program modular within its existing processes. Use a small common vocabulary, independent domain calculations and one owner for composing and confirming a release. **One state is a consistent view over several clocks.** Avoid a growing mutable object containing every sample or a new service for each domain.

| Record | What it means | Change rule |
|---|---|---|
| Observation snapshot | Measured, reported, estimated and unknown facts with entity, units, source, observed and available times, quality, epoch and expiry | New evidence advances current conditions. Corrections are appended and can revoke applicability. |
| Issued forecast | Frozen input snapshot, knowledge cutoff, original weather segments, selected models, configuration, supported intervals and baseline assumptions | Reproduce from original inputs without network access. A new reading cannot recenter the old trajectory or extend its deadline. |
| Comparison set | One parent issue and baseline, distinct child scenarios with prescribed actions, weather realizations, results, dependencies and gaps | Every candidate uses the same starting conditions. Keep weather alternatives separate from action IDs. Compare each action with hold under the same weather. |
| Decision | Evaluated comparison, current snapshot, policy revision, eligibility, reason, constraints, validity and next review | Recheck eligibility on material evidence or policy change. Revoke stale advice independently of the original issue. |
| Outcome | Issued prediction, delivery evidence, resident response if known, independent measurements, actual exposure, model errors and unresolved causes | Score only mature targets. Keep corrections, missing outcomes and changed behavior visible. No measured outcome exists for the unchosen path. |

These are logical boundaries. Reuse existing IDs, immutable stores, schemas and release mechanisms wherever they express the contract. Version incompatible changes. Bind a compact confirmed root to exact, bounded details by identity. Never resolve an old reference against a mutable “latest” file. Keep the root within 512 KiB. Preserve the current 32 MiB and 1,024-entry numerical cache ceilings and tighter runtime limits where applicable.

### Target data flow

The two paths into the console serve different needs. Live measurements and alarms stay available while the household evaluates alternatives. The outcome review is downstream of delivery and cannot change an issued result.

```mermaid
flowchart TD
    sources["Existing sensors and OpenHAB"] --> live["Current conditions and alarms"]
    sources --> snapshot["Frozen input snapshot"]
    weather["Selected WeatherNext runs"] --> sun["Shared site sunlight"]
    snapshot --> issue["Issue and scenario inputs"]
    sun --> issue
    issue --> power["PV, demand and storage"]
    issue --> heat["Glazing and thermal response"]
    power --> publish["Confirmed baseline and comparison references"]
    heat --> publish
    publish --> decision["Policy and applicability review"]
    live --> decision
    decision --> console["Household console"]
    publish --> console
    live --> console
    console --> review["Delivery and outcome review"]
    sources --> review
```

The baseline can publish before optional comparisons. Each later comparison references that exact baseline and goes through the same confirmation rules. A thermal failure leaves supported electrical products available and vice versa.

### Make the dependencies testable

1. Existing acquisition owners supply facts once. Freeze the available inputs, selected forecast sources and policy as of the decision. Preserve each product's original cutoff. A missing source degrades the dependent product.
2. A single orchestration path supplies frozen inputs to pure calculations. Pass time, weather, parameters and model versions explicitly. Calculations may depend on contracts and other declared calculations. They may never acquire data, inspect mutable policy, publish, operate equipment or import UI code.
3. Start by extracting a public weather input contract from the reciprocal thermal/weather imports and a neutral validator shared by publication and confirmation. Add dependency checks covering local imports. Prevent new cycles across these boundaries. Remove each old dependency after an equivalence test. Keep historical producers available for replay.
4. Select each semantic forecast once. Coalesce work by actual numerical dependencies. Recheck provenance, admission, validity and deadlines even on cache hits. Keep independent verification replay cold. Prove the same result under concurrency, retry and reordered inputs.
5. Stage exact children, validate references, commit atomically under the existing owner and expose only confirmed generations. An obsolete writer cannot win. A failed optional child yields explicit partial coverage. A corrupt root prevents dependent views from claiming currency. Measurements and alarms continue independently. Restore a previous valid selection only within its original lifetime.

For a future domain, require a mapping, units, clocks, quality, owner, validity, fallback and a decision that the new evidence would improve. Test this boundary with a synthetic water example. Rain capture, measured tank level, supply pressure, pump runtime, valve state and well input are distinct facts. A stopped pump cannot prove zero use. An estimated rain harvest cannot prove cistern volume. Missing water data must leave power and thermal forecasts intact. No new water equipment or control path belongs in this release.

## 3. Build one shared WeatherNext solar resource

Use the [site inventory](physical-models.md#2-establish-one-inventory-and-one-source-of-truth) and [solar contract](physical-models.md#3-build-one-shared-weathernext-solar-resource). Freeze the existing WeatherNext near-term and extended runs, availability and UTC interval coverage. Reuse intake on its own cadence. A five-minute household issue need not download new weather.

Promote the existing radiation reconstruction upstream of both receivers. Keep original horizontal and component energy, solar geometry, terrain, direct and diffuse light, source quality, uncertainty and fallback together. Prepare the urgent thermal interval prefix first. Extend the same immutable segments for longer products without changing the confirmed prefix or holding it for slower work. If support ends, end that product.

Use one projection routine for the 165° facing array at 57.4° and the glass at 64.5° from horizontal. Prove one reconstruction per distinct source segment and weather realization, one projection per distinct plane and obstruction profile, and zero extra fetches across heating, PV, all shade schedules, reads and retries. Trace shared identities through the extended path. A new shade position changes admission. It cannot change site sunlight or array generation. An altered bank affects storage dependents alone. Test these as invariants.

## 4. Improve PV generation, capture and battery forecasts

Follow the [electrical requirements](physical-models.md#4-improve-pv-generation-capture-and-battery-forecasts). Separate potential DC generation, MPPT input, controller delivery, inverter demand, DC auxiliaries, battery-terminal energy, usable storage and gauge SoC. Account for acceptance, taper, clipping, external charging, uncertain snow, curtailment and meter gaps. A full gauge with positive charging does not establish added capacity. Show unexplained energy as a residual.

Compare ordinary demand, established cloudy-day behavior and documented extra changes. Attribute a movable load only once and carry its rebound. Preserve essential loads. Show the first reserve crossing, minimum and time, unmet demand after the 10% planning cutoff, and next supported recharge opportunity. A bright ending cannot erase an earlier shortfall. Keep the independent measured SoC alarm at or below 12% authoritative. Evaluate Plan ahead (≤40%) and Conserve (<30%) separately from protection settings.

## 5. Forecast comfort and stored heat

Use [the thermal balance and reserve tests](physical-models.md#5-learn-thermal-storage-and-heat-loss). Begin with 26 clear double-pane 32 × 88 inch apertures, about 47.24 m² total, no reported overhang and uncertain optical properties. Distinguish solar energy reaching the glass, unshaded potential, conditional admitted heat and energy retained for the night. Keep thermal and electrical kWh labeled separately.

Preserve the horizontal forcing for exact hallway replay. Refit the response when changing the physical input. Compare a simple air and effective-mass model with the selected forecast, a recent-cycle baseline and persistence. Report the next peak, evening release, morning minimum, likely comfort crossings and uncertainty. Keep absolute heat storage and room-specific claims unavailable when the measurements cannot identify them.

## 6. Compare household choices and prepare for shades

Make the existing scenario evaluator part of the operating path in shadow mode. Hold means continuing the declared ordinary routine, including already scheduled behavior. A comparison has one immutable parent and up to seven alternatives in addition to hold. Each child retains its own valid scenario ID, schedule, assumptions, dependencies and outputs. Check identity within each child and agreement on shared parents across children. Preserve the current baseline reader. Never relax a mismatch check to admit a different scenario.

- First prove a synthetic fan comparison. One schedule must drive both the electrical and thermal calculations, including any fan demand already present. If the thermal effect is unsupported, expose an electrical sensitivity and withhold the joint recommendation. A missing capability must never become an assumed saving.
- For a real issue, preserve the baseline when the alternatives are unsupported. Show **hold preferred**, **illustration only**, **advice eligible** and **withheld** as distinct results. Unknown positions make hold uncertain. Require scoped operator policy and verified effects before any actionable advantage can be asserted.
- Implement the [shade simulator and future commissioning plan](physical-models.md#6-prepare-predictive-shade-automation-now) for all four zones. Compare open, closed, delayed and staged schedules under common skies. Apply privacy, ventilation, manual holds, minimum movement and reserve constraints before comparing comfort and next-morning consequences. Keep trade-offs explicit when the owner has supplied no preference.
- Preview, request, acknowledgement, movement estimate and independent stopped position are different. Preserve per-zone opt-in and the Bathroom and Bedroom exclusion when `OverrideSwitch` is on or unknown. Re-evaluate after manual movement, override transitions, stale evidence and restarts. No pending action survives to be dispatched. Any later Dooya installation requires separate mapping, attended commissioning, observation, effect qualification and explicit authorization.

## 7. Learn from outcomes and protect existing experiments

Use the [comparison and scoring protocol](physical-models.md#7-prove-which-changes-help) and [existing comparison policy](../../operations/household-comparison-policy.md). Retain the rule with its evaluation owner before opening holdouts. Define independent episodes, minimum practical improvement, tolerable downside, coverage by regime, resource bounds and stop conditions. Preserve measured failures and withheld forecasts in the denominator. Analyze timing, signed errors, missed reserve or comfort limits and false reassurance alongside average error. A forecast can improve and still be unsuitable for a particular decision.

Keep original forecasts, later diagnostic substitutions and prospective challengers distinct. Respect sensor and model epochs, delayed observations, as-of feature visibility, training-only transforms and nonoverlapping holdouts. Record whether a decision was delivered, whether a response was observed and whether assumptions changed. A resident conserving energy after advice does not prove what an unchanged day would have produced.

**Protect the [fixed forward DC study](../../operations/multiday-outcomes-20261223.md#fixed-forward-check-for-the-dc-adjustment).** Leave the 21.383275373198686 W adjustment, 30 scheduled starts, exclusions, source identities and scoring rule unchanged. The final 72-hour target matures January 25, 2027. Put new experiments in distinct cohorts. Record losses, inconclusive results and next eligible evaluation dates. A failed challenger stays out of production.

For future LEX use, demonstrate a disposable local example of one forecast and its outcome, including a missing observation, possible explanations, uncertainty and a subsequent correction. Retain original references and distinguish household evidence from later interpretation. An approved export must be asynchronous, bounded, privacy-reduced, attributable, correctable and withdrawable. Defer any real transfer until source approval and Lexmem recovery, withdrawal and independent client checks are met. Memory loss, delay or refusal cannot affect a household issue.

## 8. Make the console trustworthy under failure

Follow the [view requirements](physical-models.md#8-bring-it-into-earthship-ui). Home should prioritize actual warnings, present conditions, the next consequential change and review time. Show a time window and why a suggestion was made or withheld. Put the comparison with hold and alternate assumptions in Earthship, Energy and Shades details. Make it possible to inspect yesterday's forecast against what happened without reading logs.

All views must agree on the relevant parent IDs, units, intervals, assumptions and original expiry. Keep the difference between measured, estimated, projected, simulated, stale and unavailable visible. Show shorter supported coverage even when another product extends farther. A weather forecast for ten days cannot establish ten days of heat or power security. Display a missed threshold before a later recovery.

Test loss of weather, storage, thermal inputs, publication, presentation and connectivity separately. While telemetry is available, measured information and alarms survive forecasting failures. On loss of telemetry itself, show age and unknowns. No read, reconnect, replay or page load may send control traffic. Reproduce the [Home layout finding](../../audits/2026-12-30-shared-state-review.md#verification-in-an-isolated-checkout) on supported fonts and browsers before adding display density.

## 9. Execution order and proof of completion

Treat each step as a releasable, reversible change with a runnable check. Work in dependency order. Continue independent tests and implementation while seasonal outcomes mature. A later step cannot claim a gate whose evidence is missing.

| Step | Work | Exit evidence |
|---|---|---|
| 0 · Confirm the baseline | Refresh S00–S09 and S19–S22 ownership and status. Resolve the [analytics version discrepancy](../../audits/2026-12-30-shared-state-review.md#a-specific-mismatch-to-resolve-with-solar_pv). Reproduce one confirmed winter issue, then the December 22–23 miss and a contrasting clear or charge-limited case. | Offline replay command, original IDs, input gaps, active reader map, budgets, baseline timing and rollback target. Distinguish candidate and operational origins. G0 and source-specific G1. |
| 1 · Follow one decision end to end | Wire a shadow comparison through the actual worker, retained originals, server presentation and existing view to outcome review. Use a synthetic coupled rival and a real unsupported-action case. | Replay shows the baseline, valid child or explicit refusal, matching view and later outcome. A newer observation invalidates advice without modifying the issue. Simulate forecast loss. No commands or new sensors. |
| 2 · Share the physics | Isolate dependencies, extract the solar resource, preserve existing forecasts and integrate both receiving surfaces. | Count actual calculations, prove interval conservation and unchanged incumbent replay. Compare bounded elapsed time, memory, I/O and delivery coverage. G2. |
| 3 · Prove read-only delivery | Extend existing readers first. Test the previous and proposed producers, scorer, historical archive, projections and rollback together. | Both viewport sizes, original and partial states, interrupted publication and compatibility pass. Verify natural confirmation, downstream score and screen independently after approved installation. G3. |
| 4 · Improve the responses | Evaluate PV, demand, storage and thermal candidates separately, then jointly. Run the shade simulator and conditional ventilation and load examples. | Per-product decisions against frozen references, including negative slices, independent leads, support gaps and unchanged selection where necessary. G4 and separately G6. |
| 5 · Qualify human advice | Recheck policy, constraints, measured evidence, uncertainty and review time for every supported comparison. | Integrated stories A–J, conflicts, expiry, overrides and member exclusions pass. Hold, withholding and supported advice are distinguishable. Only qualified proposals advance through G5. |
| 6 · Close the transition | Reconcile S00–S22, Q01–Q34, H01–H06 and G0–G7. Resolve current consumers and duplicate paths, keep replay and document deferred evidence. | Ten private handoff artifacts, redacted review, resource comparison, one-owner reversal and release decision for each product. Explicitly report open gates. G7 requires migration evidence. |

### First review for the household

For the difficult and contrasting days, present one hourly table per case with original issue times, horizontal radiation, sunlight on each surface, unshaded heat potential, available PV, modeled capture, controller measurements, demand, battery trajectory and observed and forecast hallway temperature. Include totals, coverage and uncertainty. Start with what the originals support. Add new calculations as labeled reconstructions in step 2. Never splice different origins into an apparent single issued forecast. If exact receipts are unavailable, document the loss and use the nearest qualifying pair for a separate reproducible example.

Explain when the forecast first diverged, which assumptions could account for the difference, what remains unresolved and whether a household decision would have changed. Test substitutions one at a time. Keep both days out of final qualification if they inform the model design.

### Operating and retirement requirements

- Run focused domain, replay and acceptance checks, the affected Python and Node suites, `npm run test:unit`, `npm run build`, `npm run test:e2e` and `npm run test:geometry`. Report failures and exclusions. Use only provisioned isolated stacks for sensor integration.
- Measure capture, wait, compute, archive, commit, confirmation, delivery and scoring separately. Track valid seconds and longest gap per product, stale or mismatched reads, projected retention runway, peak memory, CPU, I/O and pending work. Respect existing training opt-in, deadlines, concurrency, memory pressure, free space and admission checks. Shed optional work first. Never raise limits or purge originals to get a pass.
- Compare equivalent workloads. Require no extra provider requests, duplicate calculations, new permanent service, unbounded artifacts or loss of required coverage. Stage compatible readers before producers. Verify naturally scheduled work, delayed scoring and confirmed readback across OpenHAB and the browser. Rehearse reverting one coherent release and model selection without a second writer or refreshed timestamps.
- For each legacy consumer identify actual callers, replacement, fallback, observation period and a reversible retirement test. Preserve a bounded adapter when a caller remains unresolved. Keep historical receipt readers. Record implementation, tests, installation, publication, natural outcomes, qualification and authority separately at every step.

**Completion means a resident can trace one practical choice from what the house knew, through its comparison with leaving things alone, to what happened afterward.** The answer stays useful when data are missing. Earlier forecasts remain reproducible, new observations can change the decision, and neither simulation nor improved accuracy grants control.
