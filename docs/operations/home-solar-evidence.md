# Can we count on heat and power tonight?

## January review for the household

**Check heat and battery reserve separately.** The electrical outlook can remain usable while a missing room reading prevents a fresh comfort forecast. Check each product’s horizon and the time of the first predicted problem. A later recovery can hide an earlier cold period or reserve crossing. A blank component leaves that question open.

### What changed after the December audit?

The detailed operating record stays on HOME. The December inventory below describes its original observation period. Three selections have since changed. The production console, the morning comparison reader and the paired scorer and maintenance package have each been verified separately. The forecast writer and the independent controls retain their existing owners. Updating the repository cannot change a selected service.

| Audit question | Finding | Release decision |
|---|---|---|
| Do the two electrical descriptions conflict? | The [installed reader](#what-energy-actually-reads) wraps earlier accounting and AC data with a separate shared forecast. The dependency pin tests compatibility without choosing production. | Keep the existing mapping and source checks. |
| Has the scenario evaluator reached a resident view? | The [worker comparison](../../openhab/scripts/household/decision_comparison.py) can carry a hold reference, a simulated alternative or an explicit refusal through an offline replay. A new observation can withdraw the comparison without rewriting its parent. | Keep unqualified effects out of operating advice. A display and a policy do not establish physical benefit. |
| Does one forecast use the same sunlight for glass and panels? | The [shared calculation](../../openhab/scripts/household/solar_resource.py) supplies the two projections in replay. The [paired outcome test](../../openhab/scripts/test_solar_both_outcomes.py) checks that both scores retain the same issue. | Keep the installed writer. The new original format needs a complete compatible reader and rollback set and verified model bindings. |
| Can we rely on every scheduled service success? | In the two-day review some issues were missed, with previous electrical forecasts remaining valid. Separate thermal gaps followed unavailable or expired input. Some retained outcomes lacked complete measurement coverage. | Check the product, original deadline and supporting observation. A successful job alone proves none of them. |
| Can older readers be retired? | The console, outcome and archive owners can select different packages. Historical readers are still necessary. | Keep adapters with unresolved callers. Verify one-owner rollback before retirement. |

### How to check one decision

1. Follow a confirmed issue through the [winter replay](winter-issue-comparison.md). Preserve its original weather, starting charge, room and wall readings, policy and knowledge cutoff.
2. Compare a proposed action with the same hold reference under each sky. Require both comfort and electricity support when the change affects both. If the assumed action was already in household demand, count it only once.
3. Match the delivery and the later [outcome](../../openhab/scripts/household/decision_outcomes.py) by original parent and target. Keep any observed response separate from the prediction. The unchosen path has no measured outcome.
4. For rollback, verify the selection and predecessor against the private migration record. Reverse the scorer and its maintenance reader together. Observe an ordinary cycle before considering reversal of the morning reader. The console has a separate reversible release. Never refresh the forecast clock to make an older release look current.

### What did the checks establish?

The production build and the unit suites passed. Browser and layout tests covered both view sizes. A repeated browser exercise used an isolated client. It cannot establish performance on a resident’s laptop. The [archive checks](../../openhab/scripts/test_forecast_parent_proofs.py) verified the original identity with solar data present, explicitly unavailable and absent in the older format. Where a large test run exceeded the admission window, smaller runs reconciled the collected test identities. Incomplete runs remain in the private record.

The [winter assessment](../plans/earthship-solar/evaluation-record.md) separates model fit, false reassurance and seasonal qualification. The [acceptance register](../plans/earthship-solar/shared-state-acceptance.md) identifies the remaining gates. Keep the previous reference for the fixed forward trial. Reassess archive capacity before its final target. Neither a replay nor an adequate battery reserve grants permission to change equipment.

## HOME reconciliation, December 30, 2026

A current projection can answer what the household forecast expects. It cannot yet establish that admitting more heat, starting a fan or moving demand will improve the night. A missing measurement needs to stay visible. Continue the ordinary routine for comparison, retain the independent alarms and treat any alternatives here as analysis.

### Source and selection

The [engineering review](../audits/2026-12-30-shared-state-review.md) examined f90916a8. HOME pulled ef1471a6 into an isolated checkout. The local UI branch at 83527460 is heavily modified. The Git status inventory and all 251 worktree records matched across the pull. The Solar_PV working copy also has local changes. Neither checkout selects the running software.

| Responsibility | Checked on HOME | What this establishes |
|---|---|---|
| Household state and forecast issuer | At 07:46 MST the route check matched 22 roles, 658 source files, publisher ad471025, selected deployment d0420f5c9510 and independent issuer ef9d4f810f2b | Common store and pinned deployments. A fixed issuer and a moving learner selection can coexist. |
| Native thermal selection | The ordinary 06:52:30 learner finished at 06:56:49. The family and deployment point to 15e0965a4137, trained through 06:00 MST with the observed hourly hallway rule | The scheduled job succeeded. Its interrupted observer supplies no full resource measurement. |
| Production console | The running service selects e9442b9c23a6, release manifest 11617af6749f. The service invocation matches the immutable installation | A production package with separate private configuration. Pulling main changes no service. |
| Policy | A time-limited owner preference sets Plan ahead at or below 40% and Conserve below 30%, through January 15, 2027 Denver time. Enabled thermal preferences separately provide 70–76°F. | The shared policy file alone has no comfort band. Verify the effective policy in the original advice. Retain the 12% measured alarm, 10% planning boundary, overrides and equipment owners. |
| Shade feedback | Of 517 live Items, the four zone switches declare preferences. No individual shutter positions or vent contacts were found. The Dooya adapter was inactive. | Keep all 26 planned slots uncommissioned. The owner's estimate of 75% opening in daylight can support a sensitivity study. It cannot establish any window position, optical property or airflow. |

### What Energy actually reads

The [Solar_PV contract at 717c715](https://github.com/santyr/Solar_PV/blob/717c715ba8bd5366e99632129cea6ad2cdd58007/docs/architecture/cross-repo-contracts.md#stable-energy-analytics-ui-boundary) describes the v4 accounting foundation and an opt-in v5 forecast. HOME uses a **v6 envelope around validated v4 accounting and AC data** with a separately identified shared forecast. The CI pin 24d2e898 tests a dependency. It does not select the running reader. Keep the v1–v6 adapters and the historical SQL projections.

| Effective service | Installed module digests, scheduled / shared forecasts | Boundary |
|---|---|---|
| energy-current-forecast-snapshot | f2472172de / 4b16f85424 | November 4 collector with --shared-state-store. Acquires the writer barrier and inserts a shared marker into the existing forecast snapshots table. A duplicate source, issue, validity and metric does not replace a row. |
| energy-ui-publish | d7cf74d974 / b1608dac4a | November 1 --shared-forecasts reader and publisher of Energy_Analytics_JSON. Selects the latest eligible marker by issue and capture clocks. A bad marker withholds its forecast. |
| energy-data-quality | d7cf74d974 / b1608dac4a | Same installed reader and shared selection for quality checks. No alternate household producer. |

The shared marker module differs only in the writer barrier. The projection, accounting validator and UI reader sources match across the installed packages. The deployed [server projection](../../src/server/presentation/energyAnalytics.js) uses the current shared root for the forecast and the accounting report for measured information.

| December 30 MST | Accounting generated | Forecast embedded in accounting | Forecast selected by server | Root bytes / OpenHAB bytes |
|---|---|---|---|---|
| Generation 30353 | 07:45:03 | 07:40:15 | 07:45:15 | 285,595 / 2,161 |
| Generation 30355 | 07:50:00 | 07:45:15 | 07:50:15 | 285,494 / 2,161 |

Both samples retained the unmodified accounting bytes across the requests. The first report's own top-level status was degraded even though the server had a usable presentation and the health section was nominal. Treat payload status, presentation availability and forecast validity separately. Two samples leave intermediate generations unobserved.

### Release constraints and earlier evidence

The active pool allows eight CPU equivalents, a 5 GiB memory high threshold, 6 GiB hard limit, 256 tasks and zero worker swap. Admission still protects 3 GiB of host memory. The paired calibrated archive changed at 04:37 MST to 16 GiB and 98,304 entries split between 65,536 forecasts and 32,768 outcomes. This is separate from the shared store, the 512 KiB published root and the 32 MiB / 1,024-entry numerical cache. The 07:46 read found 168 active scores and 446 scheduled multiday origins. Counts alone do not establish rollover or an unbounded retention guarantee.

All ten required **private** handoff artifacts exist in the December 29 checkpoint and their manifest hashes verified. The December 30 integration draft linked 31 evidence lists. This resolves the location question. It does not close the learning, decision or migration gates. Preserve the prior handoff unchanged. Keep the [F03 maximum backlog](audit-findings-repairs-20261031.md#f03-remaining-workload) open. Its retained 256-entry attempt exited unsuccessfully after 120.13 seconds. Normal later scoring does not qualify it.

No installation, model selection, data export, equipment action or policy change accompanied this reconciliation. The rollback targets remain the paired prior deployment and its selected input family, the recorded independent issuer, and the previous complete UI package. Never reconstruct a rollback from a dirty branch or an expired snapshot.

### Evidence behind the test names

The December 30 working copy indexed 979 Python files and found 96 of 107 suggested names, with zero parse issues. The [indexer](../../scripts/audit-shared-state-acceptance.py) deliberately stops at names. The seven new matches exercise chronology, demand invalidation and common sunlight. Running the tests separately is essential.

| Topic | Other behaviors to exercise in the same checkout |
|---|---|
| S05 | In [source handoff](../../openhab/scripts/test_household_source_handoff.py) check expiry on reread and the unchanged old forecast after a new snapshot. In [preparation](../../openhab/scripts/test_household_forecast_preparation.py) check missing thermal inputs alongside a valid energy result. |
| S07 | The [graph](../../openhab/scripts/test_household_state_graph.py) pairs one evaluation per numerical key with independent replay. The [native graph](../../openhab/scripts/test_household_state_native_graph.py) checks load reuse across a bank change. Check the corresponding storage withdrawal in publication as well. |
| S08 | [Preparation](../../openhab/scripts/test_household_forecast_preparation.py) rejects a model change after capture. The [opportunity test](../../openhab/scripts/test_household_forecast_opportunity.py) exercises the original issue deadline. [Common weather and thermal](../../openhab/scripts/test_household_common_weather_thermal.py) checks a later observation against the same retained selection, with new provider reads forbidden. A live deadline race still requires actual before and after roots. |
| S10 | [Demand learning](../../openhab/scripts/test_household_state_demand_learning.py) changes held-out labels to detect a fitted preprocessing transform leaking information. |
| S18 | [Horizon tests](../../openhab/scripts/test_household_state_horizons.py) preserve a prior cutoff even when a bright interval restores charge. |

The first 59 focused checks of the review tools, lineage and weather passed here. The installed Solar_PV reader, run in a read-only repeatable-read transaction at each captured accounting clock, reproduced both embedded markers exactly. At 07:50:00 the accounting report embedded the 07:45:15 generation already captured by the earlier read. This is useful corroboration of the different clocks. It does not establish that accounting may renew an expired forecast.

### From measurement to display

The read-only verifier compared both archived roots with their confirmation markers and the corresponding HTTP bytes. It reproduced both OpenHAB v2 projections byte for byte at their recorded evaluation times. For each root it verified six independent server presentations against the original issue, bundle, validity and accounting digest where applicable. Those were energy forecast, storage, daily and hourly forecasts, thermal model and energy analytics. Both retained advice receipts had zero candidates. These responses establish server delivery. Browser geometry, a resident seeing the advice and the effect of changing behavior require separate evidence.

| Denver issue | Published | Confirmed | OpenHAB evaluation | Original expiry | Verification cost |
|---|---|---|---|---|---|
| 07:45:15 | 07:46:09.405 | 07:46:18.934 | 07:46:22.329 | 08:00:15 | 12.12 s wall, 175,796 KiB peak RSS |
| 07:50:15 | 07:51:04.475 | 07:51:13.555 | 07:51:16.982 | 08:05:15 | 7.76 s wall, 189,324 KiB peak RSS |

The checks used different generations and input validation reuse. These timings exclude cold numerical replay and cannot show a speed change. An initial 38-second cold replay attempt and a retry both timed out after the household readbacks. They remain in the private record.

At the first exact expiration, substituting the first confirmed state into the second accounting report preserved its original lineage with an explicit stale label. The numerical predictions disappeared while the Battery, Energy and Lifecycle sections stayed identical. Removing the root produced unavailable forecast status and no embedded fallback. Advancing the state without renewing the report preserved its generation time. The first test incorrectly required deletion of the stale bundle ID. The corrected check requires the stale reason, original clocks and absence of numerical rows. Both recorded projections matched the server exactly.

### Acceptance during baseline work

| Revision 4 tasks | Checked | Still needed |
|---|---|---|
| S00–S02 | Release, policy and clock ownership. Actual receipt versions, bank declaration, uncommissioned openings and sensor availability. | Per-epoch exclusions, restart and binding evidence for each admitted signal. |
| S03–S05 | Retained issue inputs at the two clocks. A later view cannot change the reported bank or renew a forecast. | Full cold replay, archive omissions, bank and charging history across regimes. |
| S06–S09 | Exact selected bundles reach six server views. Both preserve weather, thermal and energy parentage. | Physical calculation counts, unsupported and partial cases, races and the browser. |
| S19–S22 | Independent Item, installed analytics consumers, separate archive and worker budgets, private handoff and prior reversal references. | Rule and page inventory refresh, interval coverage, workload comparisons, consumer retirement decisions and rollback rehearsal. |

The household can inspect the selected, conditional forecast and the measured accounting separately. The next checks follow the later outcome receipts and compare the December miss with the contrasting case under the [frozen evaluation policy](../plans/earthship-solar/evaluation-record.md).

### Physical reference reconciliation

The subsequent main revision 49bac25c added a README link to the [physical inventory](https://github.com/santyr/earthship/blob/main/data/physical.json). Revision 2026-12-30.1, Git blob b8f1d799738d, matches the working array, the proposed glazing assumptions and all four zone counts. The reference's living room corresponds to the existing living zone. All 26 slots remain unmapped. Treat dimensions and alignment as owner estimates. The [physical history](https://github.com/santyr/earthship/blob/main/HISTORY.md) distinguishes the old AGM bank from the current lithium bank. Actual epoch receipts govern inclusion.

Keep the [representative clear-day example](https://github.com/santyr/earthship/blob/main/energy/passive-solar.md) separate from the private horizon run. It uses a different angle approximation. Both are plausibility checks. Follow the [field protocol](https://github.com/santyr/earthship/blob/main/experiments/thermal-response.md) for overnight comfort. The reference has no measured effective thermal capacity or heat loss coefficient.

### Recompute an issued winter morning

The third cold run passed under the same admission and wall budget. It used the selected issuer, a disposable numerical cache, immutable-input validation reuse and the issuer's publication pressure guard. The guard checked headroom 3,224 times in 1.49 seconds. The complete process took 33.45 seconds wall, 29.92 seconds user and 3.49 seconds system, peaked at 189,212 KiB RSS and reported 10,248 input blocks and 32 output blocks. These are independent verification costs with a warm filesystem possible. The two earlier timeouts remain failed attempts. This run provides no evidence that generation got faster.

| Denver issue | Generation | State | Bundle | Original preparation | Electrical receipt |
|---|---|---|---|---|---|
| Dec 30 at 07:45:15 | 30353 | 2fcd4fe4fccd | 9eb885b87a8e | 927408b8d29f | fce38b28f19f |

The issuer validated its runtime manifest, original completion clocks and selections. It reproduced the numerical energy fields, weather production, hallway preparation and extended PV. The [offline verifier](../../scripts/review_household_issue.py) checks the confirmed state, advice, reported expiry, six HTTP views and the corresponding OpenHAB projection. No synthetic forecasts or observations enter the archive.

On HOME the private evidence folder contains the full digests and frozen commands. From the project checkout, verify saved evidence first. The second command is a single optional check for the next free validation window, subject to the same admission and one-job rule. The working command requires the selected originals to remain available. If an original has aged out, record that loss. Never substitute the current release or an adjacent issue.

```sh
bash artifacts/earthship-solar-20261230/issue-verification/issue.sh verify
bash artifacts/earthship-solar-20261230/issue-verification/issue.sh replay
```

The retained forecast can explain the household's expectations at that time. An actual outcome and the consequences of a different household routine are separate questions. The next check follows the confirmed 09:00 issue into its later score receipts.
