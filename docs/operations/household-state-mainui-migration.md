# Same-state MainUI consumption and held-state expiry

The private MainUI response-override probe reproduced an expiry failure without changing a component or Item. MainUI retrieves page/widget collections, rather than the individual endpoint initially intercepted. After correcting the preview to that observed collection endpoint, the browser rendered a fresh synthetic deadline label. Browser networking was then stopped. After the original deadline plus 2.5 seconds, the label still said fresh and no expired label appeared. `artifacts/shared-mainui-expiry-20261101.local/EXPIRY_PROBE.json` retains the method/result; earlier terminal preview failures are diagnostic only. This synthetic negative case is not a production forecast or physical-data qualification.

Do not migrate forecast numbers by merely embedding JSON/date expressions in held MainUI Item views and claiming automatic expiry. The existing Earthship frontend already has validated same-bundle product/advice selectors and an independent one-second client clock. The read-only `#/shared-summary` route reuses that store and clock for compatibility embedding. It displays potential PV, modeled captured PV, forecast minimum SoC, hallway low/high and as-issued suggestions with original issue/expiry. Forecast totals are labeled by horizon, not relabeled as a full calendar day. No new model, acquisition path, equipment control, permanent service or second numerical state owner is introduced.

The normal application moved byte-for-byte into `OperationalApp.svelte`; its bytes match the selected 805b89a UI's original App. The route wrapper mounts either normal operation or the read-only summary, with proper cleanup/restart on mode transitions. Embedded mode initializes no telemetry, alert or control transport, exposes no controls, and owns one existing shared state store. The six ordinary navigation routes remain unchanged.

Twenty-one view/router/startup/component checks passed under existing frontend limits. The rendered component test holds the same input state and advances only the production client clock: expired numbers/advice disappear without another source update, and timer ownership cleans up on unmount. Mode transitions start/stop normal operation correctly. The production build passed in 2.90 seconds. Existing Home accessibility and bundle-size warnings remain visible; these are not new summary-test failures. Strict OpenSpec and whitespace checks pass.

The UI route is now separately qualified and selected as recorded below. Embedding the qualified view in identified MainUI consumers still requires exact-source guards and actual embedded rendering checks. MainUI component publication, complete legacy forecast migration and S00/S19/S21 acceptance remain open. The existing deployed projection publisher and previous MainUI completion-label fixes are unchanged by this source work.

## UI-only selection and live qualification

The isolated authority is based on selected UI 805b89a, with only the summary route, lifecycle split, presenter and related tests/tracking added. Immutable UI source `edf582e5b727e2c8a5830827ce5758d7a5d36fc6` preserves public relative OpenHAB configuration and the normal application bytes. All 21 isolated checks pass; the immutable build passes. The packaged stylesheet is comparable to the selected packaged baseline, and both private/live visual and geometry checks passed.

Private browser qualification covered every ordinary page at 1340×800 and 1280×720, plus summary widths 1280/650/380. It preserved the requested Home metadata/status/advice, weather icons, Energy low footer and thermal plots. No mutations, page errors, overflow or retired forecast reads were observed. Summary startup reads only the existing shared-state endpoint. In the held-response test, the original state ID remained while the client clock crossed expiry and all numeric/advice values disappeared. One initial GET and the scheduled held refresh belong to the same store owner; this is not a claim of zero polling. Screenshots were visually inspected.

The existing UI service selected this release at 05:53:34 UTC, preserving proxy/configuration/resource limits and the exact prior override for reversal. The forecast publisher/model/owner selections did not change. Independent live six-page/two-tablet and summary expiry/network checks passed. Private package, build identities, source delta, prior/selected override and browser evidence are in `artifacts/shared-summary-ui-20261101.local/`. The Solar consumer has since migrated as recorded below; other identified MainUI consumers retain original bindings pending their separate migration. Full S19 and the full plan remain incomplete.

## Solar consumer publication and embedded qualification

At 06:19:31–06:19:33 UTC on November 1, the fixed Solar page
`page_a7cb064d99` migrated its two legacy PV/trough forecast columns to one
read-only shared summary frame. The transformation preserves remaining capacity,
cycle count, measured diagnostics, actions and every other component. The
previous Completion unknown repair is retained. The additive static wrapper
follows the reached OpenHAB host and selects the existing UI port/summary route;
it forwards no URL credentials or query. No fixed historical LAN address is
introduced. The wrapper was installed with exact source bytes and mode 0644;
no service restart, Item mutation or equipment command was performed.

The publisher compared the current complete component against its retained
original immediately before PUT and confirmed the complete prepared definition
on GET readback. Exact originals, prepared/readback definitions and publication
clocks remain in `artifacts/shared-mainui-solar-migration-20261101.local/`.
Rollback restores the retained ORIGINAL_COMPONENT through the same endpoint,
only after guarding against changes since published-page.json; do not overwrite
subsequent user edits or restore the earlier false-Full version. The unused
wrapper may remain harmlessly installed after reversal.

Actual live MainUI browser checks at 1340×800 and 1280×720 loaded one real
wrapper/frame, one served bundle, and only the existing shared-state API in the
child. Both documents had no horizontal overflow or JavaScript errors. The
parent no longer subscribed to the four removed PV/trough/error Items. No
commands or mutations occurred (the existing read-only event subscription POST
was allowed). The authoritative visual run is RASTER_LIVE_BROWSER.json and
raster-live-*.png, inspected after enabling Chromium software rasterization in
the test harness. Disabling both GPU and software rasterization had produced
stale overlapping screenshot glyphs; waiting for fonts/paint did not resolve
that harness artifact. Production source and resource limits were unchanged.
A pre-existing `/icon/-` 404 and subscription/interception cleanup aborts remain
recorded; this is not a claim of zero network diagnostics.

The separate held-input/client-clock expiry proof applies to the identical
selected summary route. This migration adds no new numerical or control owner.
Earthship/weather MainUI consumers, complete dynamic/import/API inventory,
algorithm migration, retirement and all remaining full-plan gates stay open.

## Earthship consumer publication

The original Earthship and Weather page definitions were captured at
06:21:14 UTC with exact bytes/hashes. Source 303c83f adds the fixed Earthship
transformation, preserving every component except the isolated legacy thermal
advisory and the reactive Free Cooling card configuration. The old advisory
column is replaced by a separate full-width shared summary row. The former
Open vents instruction becomes a signed measured indoor-minus-outdoor
Fahrenheit difference, with ventilation effects explicitly unqualified.
Malformed/missing/Celsius values are unavailable, not zero; signed values,
real zero and decimal Fahrenheit values remain supported. No control or
analyzer for other measurements is modified.

The existing UI endpoint published this page at 06:23:06–06:23:08 UTC after
comparing its complete current definition against the retained original. Full
GET readback matched the prepared component. Both the private preview and
actual live page passed at 1340×800 and 1280×720: one real wrapper/frame, same
served bundle identity, no legacy thermal/weather forecast subscriptions, no
JavaScript errors, no overflow, no HTTP/console errors, no Item/device mutations.
Existing read-only event subscription POSTs remain allowed; cleanup aborts are
retained as diagnostics. The measured-difference text was present and the old
Open vents instruction absent. Preview and live screenshots were inspected.

Evidence is under `artifacts/shared-mainui-home-weather-20261101.local/`:
CAPTURE.json, earthship-original.json, PREPARED_COMPONENT.json, REVIEW.json,
PREVIEW_BROWSER.json, PUBLICATION.json, published-page.json, LIVE_BROWSER.json
and live-*.png. Initial preview artifacts are retained separately before
strengthening the temperature-value parser. Rollback uses earthship-original
through the fixed endpoint with a guard against changes since published-page;
never overwrite later user edits. No service restart or numerical/model change
was required.

Weather page page_69e95753c4 remains unmigrated: its Today/Tomorrow/7-Day
cards reference legacy temperature/high/low/precipitation/UV Items. Its measured
weather, solar geometry, feed health and analyzer functions must be preserved.
The existing validated selectSharedWeather reader already offers same-bundle
weather with independent use-time expiry; a weather-specific read-only view
should reuse it before replacing these cards. Substituting the current
energy/thermal-only summary would lose weather functionality and is not an
acceptable completion of that migration. Full consumer inventory, algorithm
migration and remaining plan gates remain open.

## Read-only weather route selection

Immutable UI 743809c1326e3c0af56845885414adca91eee1d3 selected at
06:27:27 UTC, retaining the prior edf582e package/override for exact reversal.
Normal OperationalApp bytes, relative public OpenHAB configuration, numerical
producers, equipment permissions and service resource limits are unchanged.
The explicit shared-weather route reuses selectSharedWeather, the original
weather/bundle/state identity and existing store/client clock. It displays ten
forecast dates where supported, daily temperature scope, precipitation amounts,
explicitly unavailable probability/UV and expandable hourly temperature/rain/wind.
No legacy scalar fallback or acquisition/model/control transport is added.

The affected source run passed 31 checks plus the rendered weather expiry case;
the immutable build passed in 5.91 seconds. Private and independent live browser
audits passed all six ordinary pages at both tablet sizes, both embedded routes
at 1280/650/380, and held-response expiry with unchanged state identity. Only the
existing shared-state GET is used by either embedded route. Requested ordinary
Home wording/metadata/status/icons, Energy low footer and thermal plots remain
qualified. Weather screenshots were inspected at desktop and narrow width.
Evidence/package/build/assets/selection/reversal and browser reports are in
artifacts/shared-weather-summary-ui-20261101.local/. The initial weather harness
used a clock before root publication and then a multi-card strict locator; both
terminal harness failures were corrected without changing production evidence
or validation. Existing Home accessibility/chunk-size warnings remain.

The fixed Weather MainUI builder and same-host wrapper are source-tested,
preserving all measured/control/solar-geometry/feed-health blocks and replacing
only the isolated forecast block. Installation, private embedded preview,
guarded page publication and actual embedded rendering remain pending. The
standalone route rollout does not prove that consumer migration or full-plan
completion.

## Weather MainUI publication and embedded qualification

The additive fixed-host Weather wrapper was installed at 06:28:51 UTC with
mode 0644 and exact source digest 7df501ba6f774da5bc0fe5a7492ed0c9d9fbe0cdb8275df5b9dbfe8a65f6c5fb.
The fixed page page_69e95753c4 published at 06:30:11–06:30:13 UTC after full
current-source comparison against the retained original. Complete GET readback
matched the prepared definition. Only the isolated forecast block changed;
measured weather, geometry, feed health, controls and all other component
content remain structurally exact. No Item mutation, equipment command,
service restart, numerical inference or producer selection was involved.

Private preview and actual live embedded browser checks passed at both tablet
sizes. Each loaded the real static wrapper, ten day cards, one served state/
bundle/weather identity, and only the existing shared-state GET in the child.
There were no JavaScript errors or horizontal overflows. Parent subscriptions
no longer included any of the eight removed legacy weather forecast Items.
The expandable hourly view remains available. The identical selected route's
held-state expiry was qualified separately before consumer publication.
Screenshots were inspected. A pre-existing icon/- 404 and subscription/test
interception cleanup aborts are retained, not counted as new forecast errors.
The first private harness used the prior card title and ended in a lookup
timeout; the corrected title passed without production changes.

Evidence is artifacts/shared-mainui-weather-migration-20261101.local/: original
component, prepared component, complete preservation review, wrapper receipt,
PREVIEW_BROWSER.json, PUBLICATION.json, published-page.json, LIVE_BROWSER.json
and live screenshots. Reversal restores ORIGINAL_COMPONENT through the fixed
UI endpoint only after checking against published-page, preserving subsequent
user edits; the unused additive wrapper can remain installed.

All three identified legacy MainUI forecast pages now use selected shared
readers. This establishes those configured/rendered consumers only. Complete
operation/import/dynamic/API/artifact inventory, algorithm migration, producer
retirement, coupled scenarios, learning qualification and all remaining
full-plan gates remain open. MainUI success alone does not close S19/S21.
