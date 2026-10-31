# Shared-state rollout, 2026-10-31

The user authorized continued rollout. Stage B shadow assembly passed on two natural issues (2026-10-31T18:45:15+00:00, 2026-10-31T18:50:15+00:00); Stage C read-only display was selected at 2026-10-31T18:51:15.000965+00:00. Runtime source is `091e75aa3a7a0e288bf02a178f48c459d2408381`. The full revision-4 plan remains incomplete.

The existing `household-calibrated-energy.service` remains the sole new-root publisher. Its previous model, acquisition, component calculations, native interpreter, path activation, 256–768 MiB admission, 24-task and 90-second job budget remain selected. No new permanent daemon or timer was added. The UI service alone was restarted for display selection. OpenHAB, physical owners and their permissions were preserved. The normal six-hourly fit started independently at its existing scheduled 18:50 UTC time; this rollout did not launch or reconfigure it.

Initial shadow attempt at 18:40 UTC failed the component profile's exact source pin because the worker itself belongs to its runtime manifest. The previous worker selection was restored immediately; the dashboard stayed on its previous release. That origin had no new confirmed calibrated emission from this attempt; its valid raw/weather/thermal issue and previous calibrated display remained. Only the worker differed in the complete old/new pinned runtime manifest. A separate private reviewed profile changed only `runtime_sha256`; original profile, selected model bytes, physical configuration and authorization policy were retained. Instantiating the original `ComponentOwner` validator passed before retry. The guard was never bypassed.

Both corrected natural issues retained their confirmed legacy emissions and published nine shared products. SoC points match exactly; PV/capture totals match within 1e-9 kWh. Explicit frozen numerical replay of the actual component receipt independently reproduced native forcing and numerical output exactly. The staged HTTP path returned identical original bytes and clock-driven selectors withdrew expired products. This is source/publication parity, not a new accuracy or physical-effect qualification.

The same immutable state chain was moved into `/home/sat/.local/state/household-intel/shared-state` while its path watcher was briefly paused and its worker was inactive; original state bytes and clocks were preserved. The watcher was restored. The UI now uses the new immutable package and `VITE_HOUSEHOLD_SHARED_STATE=true`. Initial operational HTTP readback was 200 with `Cache-Control: no-store` and matched the handoff state/source IDs. New advice policy is absent: Stage D coordinated advice, model refinements and 72-hour reassurance are not selected.

Verification before this rollout: 175 backend, 3,477 frontend, 82 legacy geometry and two shared geometry checks passed. The subsequent retention/disk-reserve/worker regression run passed 24 checks. The immutable opt-in compatibility build passed. Browser auditing after activation was initially deferred (exit 75) by the existing training reservation; it is not counted as a browser pass. The live browser audit subsequently passed all five routes at both supported sizes, with zero browser errors, mutation attempts, horizontal overflow or retired forecast reads. The 19:00 UTC operational issue published nine products and passed confirmed-receipt parity.

Retention is explicitly capped at 2 GiB / 16,384 objects, no automatic pruning, preserving at least 32 MiB free disk plus write space. Measured full/partial states were 129,466/77,767 bytes. At two objects every five minutes, the object cap is roughly 28.4 days. This finite archive needs dependency-aware retention work before exhaustion; refusal retains originals and legacy output while the shared display expires. It is not an indefinite production archive policy.

Private deployment evidence, manifests, exact overrides, screenshots and guarded rollback live in `/home/sat/earthship-ui/artifacts/shared-household-state-20261031.local/rollout`. Rollback is `/home/sat/earthship-ui/artifacts/shared-household-state-20261031.local/rollout/rollback.sh`; it restores the previous UI/worker selections, retains originals and does not write device state. Original dirty checkout HEAD, status and index were checked unchanged during rollout. Source publication to a remote is separate and has not occurred.

| Capability | Implementation | Deployment | Physical commissioning | Predictive qualification | Action-effect qualification |
|---|---|---|---|---|---|
| Typed state / selected 24-hour products | Initial slice | Stage C selected | No new claim | Original selected methods retained | None |
| Shared dashboard readers | Supported routes tested | Stage C selected | Not applicable | No new model | None |
| Charge semantics / accounting | Contract code | Phase binding incomplete | Not established | No capacity inference | None |
| Coordinated advice / coupled scenarios | Partial | New policy absent | Not established | Incomplete | Unsupported effects withheld |
| H06 source-age candidate | Development experiment | Not selected | Not applicable | Worse than raw/current-load comparator | None |
| 72-hour storage/thermal extension | Incomplete | Not selected | Not established | Not established | None |

## Downstream replay and rollback evidence

The initial downstream score run refused the unregistered new producer. The existing v2 producer registry was extended from 21 to 22 entries, preserving every original entry and independently pinning the supported interpreter. The existing scorer then published successfully at 19:03:38 UTC, retaining 94 sampled origins and scoring an older mature origin. Scorer source, timer and resource limits were not changed. Keep this registration on rollback: already-emitted receipts still require their immutable numerical source.

At 19:04:17–19:04:19 UTC the previous UI and worker were actually selected and their relative config / telemetry HTTP reads verified, then the shared selection was restored. Shared state bytes and clocks remained identical and its path watcher returned active. No physical state was written. The rehearsal occurred before the Home icon patch; later UI-only packages use the same guarded rollback selection mechanism.

## Home weather compatibility correction

The first shared display replaced Home's daily weather icons with a text-only numerical panel. The user reported that regression. The source repair restores the existing DailyForecast renderer, symbols and weather detail selection using the already-published native ten-day weather Item. It does not invent conditions from temperature or irradiance. In shared mode the daily strip omits independent PV estimates and does not subscribe to the legacy daily-PV transport; Home's energy values continue to use shared state. The native weather/detail consumer remains explicitly unmigrated until the shared contract retains its condition/rain/cloud fields and weather horizon. This is a scoped migration, not full S09 completion.

The icon repair passed 18 focused frontend checks plus all 82 legacy and two shared browser layout checks, including rendered SVGs and no legacy PV GET. Live icon repair installation/readback is recorded separately.

## Other-page presentation review

The user also requested all-page review. The Weather page had the same regression: its 14-hour icon/chart strip and ten-day daily icons were replaced by a text panel and an unavailable placeholder. Restore the existing weather views from their retained native weather publication, with independent PV omitted in shared mode (including the detail modal). Weather coverage alone still does not extend battery or thermal qualification.

Earthship's thermal card and chart were also replaced by a text table. The repaired card consumes the selected shared air/mass products with exact matching targets, Fahrenheit units, original computed time and bundle ID. It displays existing forecast values, not a new model. Missing/expired/misaligned products withdraw the card. Observations, confidence bands, model/training dates and action effects are not invented. The shared thermal chart has no uncertainty interval when none was published; mass remains a model state.

Focused page/card/view tests passed 35 checks, and the native weather detail regression suite passed 19. The unchanged 82 legacy geometry checks and two extended shared-mode cases passed with explicit Home/Weather SVG counts and the shared thermal curves. These are presentation checks, not physical qualification. Final live six-page / modal / preview-tab verification and exact UI source selection are recorded in the private rollout evidence. The numerical writer remains immutable 091e75aa3a7a; UI-only fixes do not rebind its profile or promote a model.
