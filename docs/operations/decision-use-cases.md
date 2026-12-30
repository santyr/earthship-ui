# Current decision coverage

## December 30, 2026

The [master goal](../plans/earthship-solar/Earthship-Solar-Thermal-PV-and-Shades-Master-Goal.md) defines current work. The [engineering review](../audits/2026-12-30-shared-state-review.md) distinguishes published forecasts from supported decisions. Track each remaining check in the [shared-state register](../plans/earthship-solar/shared-state-acceptance.md).

| Household choice | Evidence available | Limit today |
|---|---|---|
| Count on recharge or conserve | Confirmed PV and storage views, outcome comparisons and measured alarm priority | Low-reserve crossings need independent examples. A projected recovery cannot cancel the measured alarm. |
| Admit heat or prepare for overheating | Issued hallway curve, weather and peak error history | Compare conditional gain with hold. Room-level response and physical shade effects remain unqualified. |
| Ventilate or move a flexible load | Existing guidance, policy checks and tested scenario calculations | Verify the actual schedule, constraints and both effects through the operating worker before offering coordinated advice. |

Keep greywater, feeder, nightly override and device scheduling with their existing owners. Use the shared household-advice presentation for current evidence. Preserve the [original design](../superpowers/plans/2026-10-22-decision-support.md) and installation history below for earlier releases.

## October 2026 implementation record

| Decision served | User outcome | Required evidence | Source readiness / exact gap | Acceptance |
|---|---|---|---|---|
| Shade position/timing | Open/close/hold a named group; review time | Declared comfort/privacy policy, fresh indoor and solar state, actual or declared shade state | Existing preview is not truth; 26 unmapped logical slots; observation normalization, movement history, JDBC bridge and rule-based advice implemented; physical mappings absent | Cold sunny / overheating / unknown / partial / privacy / per-member target tests |
| Ventilation window | Bounded opening or close/review | Fresh indoor/outdoor, explicit opening state, environmental/user checks | bounded rule-based opening and close/review paths implemented; real opening state/preferences remain absent | Favorable / adverse / stale / missing constraint / close-window tests |
| Flexible electricity | Run/defer useful approved load | Explicit flexible-load profile/deadline, battery reserve, source-bound storage scenarios | single approved-task comparison implemented with existing storage; actual approved task profile/attribution absent | Energy shift accounting / reserve / excluded or essential loads / deadlines |

No software completion, installation, real-input availability, device commissioning, or action-effect qualification is implied by this adoption record.

Incoming motor expectation: approximately one month from 2026-10-22; no commissioned devices inferred. Prepare software now, commission actual feedback with attended authorization when available, evaluate thermal action-response only with retained real episodes.

Forecast priority: shade position/solar geometry → shade timing; indoor/outdoor bands → robust shade/vent comparison; wind/rain/moisture → specific ventilation conditions; PV/load/storage → approved flexible-load window. Broader predictor/model expansion deferred unless it repairs a reproduced decision blocker.


## Current acceptance dimensions (2026-10-23)

| Domain | Source implementation | Software verification | Installation | Real-input availability | Device observation | Action-effect evidence |
|---|---|---|---|---|---|---|
| Shades | Closed source-bound advice; native precision/epoch/movement history; existing JDBC bridge; actual-state UI | Final frozen source and fixture/browser matrix passed; explicit qualification/profile skips recorded | Installed e6085e9; see deployment readback | Needs actual operator comfort/privacy/declared state or commissioned feedback | No motor Items found in460-Item GET inventory;26 logical slots remain unmapped | Thermal benefit null; retained as-of episodes/evaluation path prepared |
| Ventilation | Bounded cooling window; conditional environmental checks; close/review | Final frozen source and fixture/browser matrix passed; explicit qualification/profile skips recorded | Installed e6085e9; see deployment readback | Needs target/opening state and actual preferences; unresolved rain/wind/security/smoke remain explicit user checks | Physical opening confirmation not inferred from acknowledgement | Directional rule, no drying/clean-air/condensation or numeric thermal benefit claim |
| Flexible electricity | Original-baseline replacement and bounded hourly alternatives using existing nominal storage | Final frozen source and fixture/browser matrix passed; explicit qualification/profile skips recorded | Installed e6085e9; see deployment readback | No approved useful task/profile and attributed baseline supplied; generic household load is not task attribution | No automatic actuation | Nominal SoC comparison is a model scenario; calibrated/causal savings unqualified |

Current source: isolated branch`feature/decision-support-20261023`, repaired baseline`09363f1`. Existing root overlays and previous release files are preserved. The authorized deployment now selects e6085e9; see the [installed-source record](decision-support-deployment-2026-10-23.md). See [commissioning/installation runbook](decision-support-commissioning.md) for reader-before-writer staging, original replay, exact private input contracts, telemetry acceptance, retention bounds and rollback. Local software verification passed; see the [final verification record](decision-support-verification-2026-10-23.md) for exact counts, pinned profiles, skipped qualifications and retained logs. This does not establish installation or real household advice availability.

Active tasks are now ordered by **decision served; user-visible outcome; acceptance test; evidence limitation**. The advice/telemetry source is verified and installed. Next provide actual operator inputs, then commission motor feedback when hardware exists. Further forecasting work must repair a named decision blocker or improve later matched decision evidence. Optional predictor expansion remains behind those tasks.


Operator clarification on 2026-10-23: shades still require connection; use the existing Dooya installation handoff. Nightly override scheduling is already adequately covered by OpenHAB and requires no ML. Current command-oriented planner capabilities are empty; descriptive/manual catalogs and historical numerical producers remain retained. Standalone flexible-task advice is separate, explicitly opt-in, and never inferred from night-control membership. Its modeled baseline still includes independently operated pump/essential demand.

Independent review found implementable source defects in effective evidence expiry, feedback deduplication/correction, packet identity, auxiliary failure isolation, current device scope, episode stability and thermal evaluation wiring. These have focused RED/GREEN regressions. Thermal orchestration now invokes the existing model, retains original model/source pins, binds pre-action context durably, and scores later qualified known-action windows; it is experimental and initially supports complete uniform house endpoint states. Mixed/partial positions remain native observations without a proportional heat-gain assumption. The final local integrated checks passed. Hosted/capped and other explicitly skipped profile qualifications remain separate; installation is evidenced separately; actual household inputs, motor commissioning and action-effect evidence remain pending.
