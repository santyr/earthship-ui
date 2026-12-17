# Acceptance, failure tests, and evidence gates

This matrix makes the design testable. Tests named here are future requirements; creating this document does not demonstrate passing application tests. Map every requirement to a task and to retained execution evidence in `REQUIREMENTS_STATUS.json`.

## 1. Non-negotiable invariants

| ID | Requirement and expected result | Tasks |
|---|---|---|
| Q01 | Existing immutable snapshot/evidence ownership is extended; no competing physical-state collector. | S00–S02, S21 |
| Q02 | Entity, physical scope, units, source and mapping epochs remain explicit. Unknown is never off/closed/zero by default. | S01–S03 |
| Q03 | Observed, operator-reported, estimated, predicted, proposed, requested and confirmed information remain different classes. | S01–S03, S10, S17 |
| Q04 | Historical feature visibility honors both event and availability clocks; corrections do not rewrite old knowledge. | S03, S10–S11 |
| Q05 | Current telemetry and actual alarms continue without the forecast/state publisher. | S05, S09, S20–S22 |
| Q06 | A forecast retains its input snapshot and does not silently rebase on newer measurements. | S05, S08–S09 |
| Q07 | Each selected semantic forecast key has one operational source/model/scenario policy. | S06–S09, S21 |
| Q08 | Equal numerical dependencies are computed once in production; independent replay remains explicit and intact. | S07–S08, S20–S21 |
| Q09 | Daily/hourly/remaining-day summaries reconcile over the same interval and energy domain, including DST. | S07, S18 |
| Q10 | One publication owner commits atomically; older jobs cannot replace newer releases. | S05, S08, S21–S22 |
| Q11 | Normal component failure stays local; corrupt root integrity fails closed. | S05, S08–S09 |
| Q12 | Fresh wrappers, UI reads and repeated message delivery do not renew old evidence or expired forecasts. | S01–S03, S05–S09 |
| Q13 | 100%/absorption does not imply fault, completion, extra capacity, zero ETA or guaranteed surplus. | S04, S14, S16–S18 |
| Q14 | Post-100% terminal energy is retained continuously, without claiming all of it is recoverable storage. | S04, S14 |
| Q15 | Cutoff is 10% operationally; <=12% actual UI alarm and BMS/owner protections are preserved. | S00, S04, S16, S22 |
| Q16 | Full trajectory minima/crossings precede any reassuring later recovery; modeled unmet demand is explicit after cutoff. | S07, S16, S18 |
| Q17 | Existing cloudy-day reductions and additional savings are not counted twice; protected loads remain protected. | S12, S15–S17 |
| Q18 | Each coupled scenario uses one action schedule across affected thermal and electrical products. | S13, S15–S16 |
| Q19 | Missing action effects are not zero; incompatible suggestions are resolved or withheld. | S13, S15–S17 |
| Q20 | Training/serving transforms match; training-only fitted preprocessing is frozen; future labels cannot leak. | S10–S11 |
| Q21 | Evaluation groups episodes and purges overlapping targets; matched coverage and negative slices are reported. | S11–S14, S20 |
| Q22 | Predictive skill, action-effect qualification, commissioning and actuator authority remain separate. | S11–S17, S22 |
| Q23 | Manual behavior and response to advice are retained without claiming counterfactual success. | S03, S10–S13, S20 |
| Q24 | Shade previews/commands/autoupdates never become physical positions or confirmed training labels. | S02–S03, S13, S17 |
| Q25 | Weather horizon alone never authorizes longer storage/thermal reassurance; supported horizons are per product. | S06–S08, S18 |
| Q26 | UI/API/compatibility projections cannot acquire weather, fit models, run inference or send new device commands. | S09, S17, S19, S21 |
| Q27 | Same state/bundle/scenario/parent IDs appear across operational consumers; selected daily PV matches interval PV. | S07–S09, S17, S19 |
| Q28 | No new permanent forecast service, provider downloads, uncontrolled queue, or unbounded archive duplication. | S00, S03, S08, S20–S22 |
| Q29 | Existing operational behavior first passes parity; model refinements and deployment have separate gates. | S00, S06–S14, S22 |
| Q30 | One-owner rollback preserves original clocks, live protection and historical replay. | S05, S21–S22 |
| Q31 | No freezer-off feature, hardware-setting change or automatic shade/vent/load enablement is introduced. | All tasks |
| Q32 | Public content is bounded, privacy-reduced and free of commands/credentials/private coordinates. | S01, S05, S09, S17, S19 |
| Q33 | Model promotion policy is explicit and fixed before final comparison; missing support leaves baseline selected. | S11–S14, S20, S22 |
| Q34 | Source/deployment/physical/scientific status is reported separately; absent data is not software success. | S00, S20–S22 |

## 2. End-to-end fixture stories

### A. Full display, finishing charge

Input: fresh 100% BMS observation, source-verified absorption, positive battery-terminal power, valid ordinary demand/PV products. Expected: measured 100%, absorption, net charging, no unsupported completion ETA, no fault solely because finishing continues. Forecast outlook is evaluated independently. A synthetic one-hour 500 W terminal input remains 0.5 kWh accepted terminal energy, not extra capacity. Repeat with negative battery power, missing phase, stale phase, unknown mapping and fault evidence.

### B. High SoC with an approaching deficit

Input: 85% initial SoC, a modeled trough of 9%, and later recovery to 95%. Expected: cutoff risk identifies first crossing and trough, not green based on the endpoint. Exactly 10% counts as crossing. Do not continue to portray unmet normal load as delivered energy below cutoff. Current actual <=12% warning stays authoritative even if forecast recovery is rapid.

### C. Clouds with already-reduced demand

Input: established cloudy routine excludes a discretionary fan and pump. Expected: extra-conservation scenario does not subtract either again. A windowed 0.5 kWh additional nighttime reduction is permitted only within a supported discretionary budget; protected water/ventilation/fridge demand is not silently removed. Low but nonzero PV remains part of the energy balance. Shifted use carries its later rebound.

### D. Conflicting thermal and energy suggestions

Input: one candidate would run a fan for cooling; another assumes the fan off to preserve reserve. Expected: one scenario evaluates both thermal and electrical effects, with joint advice or explicit trade-off. Independent benefits are not summed. If fan thermal response is unqualified, the claimed comfort improvement is unknown. Existing owner overrides and required-ventilation constraints cannot be optimized away.

### E. Shade state unknown or preview-only

Input: UI preview shows 30% open but actual motor mapping/feedback is absent. Expected: physical position unknown; no precise action benefit, training label, or automatic action. A request acknowledgment without feedback remains unconfirmed. Later real feedback appends evidence without claiming the earlier decision already knew it. Valid independent energy/thermal baseline products remain available within their assumptions.

### F. Updated snapshot, old forecast

Input: current SoC and action state change after a forecast issue. Expected: current values update through fresh evidence; frozen forecast values and input IDs remain intact. Advisory applicability is re-evaluated by policy and can become stale/conditional. Do not silently splice current SoC into old trajectory points. A material action change invalidates dependent suggestions without forcing an unnecessary weather fetch.

### G. Temporal leakage trap

Input: forecast origin 10:00; a 09:50 shade event reported at 11:00; weather correction available at 10:15; target label observed at 12:00. Expected: neither later input appears in the 10:00 operational feature set. The target can be evaluated later but only becomes available to a subsequent training run. An appended correction must not alter retained original fold inputs or published scores.

### H. Publication and partial failure

Input: valid new weather/PV, thermal deadline failure, a newer snapshot while an older job finishes, then a simulated crash. Expected: only dependency-affected products unavailable, no mixed parent IDs, old job cannot supersede new release, interrupted pointer update leaves a complete committed state. A fresh state wrapper never extends expired storage. Current BMS alarms and existing local control owners remain functional.

### I. Multiday coverage and calendar boundaries

Input: 72-hour weather, 24-hour load/storage, a DST transition and remaining-day totals. Expected: no 72-hour energy reassurance until load/integration support is qualified; daily sums use exact local boundaries, and interval energy is conserved. Newer near-term weather and older extended weather retain segment provenance. Missing future data is not zero PV.

### J. Advice changes actual behavior

Input: original prediction assumes ordinary load; a resident responds to advice and curtails; observed SoC ends higher. Expected: keep original error and assumption mismatch visible; record behavior evidence, evaluate a separately labeled conditioned diagnostic, and make no claim that the original battery model gained capacity or that unobserved no-curtailment success is proven.

## 3. Release gates

| Gate | Required evidence | Does not authorize |
|---|---|---|
| G0 — Scope/baseline | Local source/owner map; existing tests; approval boundaries; protected configuration recorded | Production edits or model promotion |
| G1 — Evidence/state | Contract tests, source freshness, snapshot immutability, event replay, charge semantics | New numerical accuracy claims |
| G2 — Forecast parity | Selection/lineage parity, consistent interval totals, dedup call counts, partial-failure tests | Silent model replacement |
| G3 — Read-only consumer release | UI fixture/geometry tests, one read path, no command traffic, real deployment readback after approval | Automatic equipment action |
| G4 — Learning decision | Chronological matched outcomes, ablations, support/tail/coverage/resource policy, baseline/rollback identities | Causal or control qualification by association |
| G5 — Advisory release | Approved reserve/comfort policy, valid scenario support, no conflict, clear limitations, human review | Executable shade/vent/freezer schedules |
| G6 — Multiday capability | Complete source/behavior/integration support and horizon-specific tests/outcomes | Unsupported 120-hour or annual-risk claims |
| G7 — Retirement/closure | Consumers migrated, old writers dispositioned, one-owner rollback exercised, all requirements status | Deletion of retained source/replay evidence |

Different components can be at different gates. Hardware-dependent action effects can remain unavailable while state/energy advice is deployed. A pending scientific gate is not permission to make up numeric benefits; a passing code gate is not proof of scientific skill.

## 4. Required evidence record

Each requirement/test record includes task, source revision, environment/interpreter, command, time, result, output reference, fixture provenance, known limitation and reviewer. Tests skipped for missing hardware are not marked passed; equivalent synthetic logic tests are labeled separately. Record pre-existing failures, not just totals. Report source qualification and excluded cases so success cannot be achieved by removing difficult examples.

Final review must explicitly inspect five failure classes: wrong source/time/scenario; mistaken physical-action label; optimistic charging/surplus claim; cross-domain conflicting advice; and duplicate publication/control authority. The independent reviewer should receive this matrix and the as-issued fixture pack, not only the implementer's narrative.
