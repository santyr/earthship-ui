# MainUI deliverable reconciliation

Two earlier checklist deliverables have complete later release evidence and
can now be marked done: summary UI rollout through MainUI embedding, and the
expiry-safe shared-weather view through guarded Weather page migration. This
does not complete S19, the consumer inventory, algorithm migration or retirement.

## Requirement-to-evidence check

| Required result | Inspected evidence |
| --- | --- |
| Isolated immutable summary package and actual selection | `shared-summary-ui-20261101.local/UI_PACKAGE.json`, activation and delta/build records; all 2,887 source files match their package manifest |
| Normal six-page behavior and tablet geometry | Retained private and live `browser.json` for both summary and weather releases: six routes at both 1340 and 1280 widths, no overflow, mutations, page errors or retired forecast reads |
| Held-input expiry without new input | Original `LIVE_SUMMARY_BROWSER.json` for both releases and `LIVE_WEATHER_BROWSER.json`: held state identity preserved, client-clock expiry, shared reader only |
| Read-only weather route and original forecast scope | Selected `sharedWeatherSummary.js` still calls `selectSharedWeather`; `SharedWeather.svelte` consumes the existing shared store/client clock and preserves Today/Tomorrow/outlook, hourly weather and explicit unsupported fields |
| Weather package/build/selection | `shared-weather-summary-ui-20261101.local` manifest, build and activation records; all 2,891 source files match |
| Guarded publication and actual embedding | Solar, Earthship and Weather original publication/readback and accepted live browser records, including the corrected Solar rasterization run; tablet geometry and served IDs checked |
| Current configured definitions | Six new fixed read-only GETs: each of the three MainUI page definitions twice; all match their published full-component originals |
| Current rendered Weather consumer | New live browser pass at both tablet sizes, ten forecast dates, exact received/rendered weather and bundle IDs, shared reader only, no legacy forecast Item subscriptions, no mutation or JavaScript page errors; screenshots visually inspected |

Historical six-page and held-state expiry evidence proves the corresponding
original releases. Today's fresh browser check covers the embedded Weather
page only; it is not relabeled as a new six-page or expiry test. The current UI
is the separately qualified forecast-wind v5 package, not a reactivation of
either historical source. All three current component readbacks are unchanged.

The browser restricts requests to the existing local OpenHAB and UI origins.
Denied external Iconify mirror requests, the pre-existing `/icon/-` 404 and
read-only subscription cleanup aborts remain in its report. MainUI outer
navigation icons can therefore be missing in this restricted test. Embedded
forecast icons, dates and values are visible in both inspected screenshots.
No claim of zero console/network diagnostics follows from the passed geometry
and forecast identity checks. Only the established read-only state-subscription
POST is allowed; Item/control mutation requests remain blocked.

## Reproducibility and limits

Evidence directory: `artifacts/shared-mainui-task-reconciliation-20261105.local/`.
It retains the exact capture, current page originals, historical evidence hashes,
fresh browser controller/result/screenshots, package-verification controller and
qualification. `QUALIFICATION.private.json` SHA-256:
`2e92149a2bc24cef2df47c7a1beedcfb0082ff558ec7be44ff0bafd06a390375`.

The initial package audit refused an 11,815,146-byte original experiment file
under its 8 MiB read bound. That attempt is retained. The final verifier hashes
files in 1 MiB chunks, within a 16 MiB per-file and 256 MiB aggregate bound;
the two actual packages total 45,492,005 and 45,501,337 bytes respectively.
No file is skipped or treated as matching after refusal. Resource admission and
reserve/pool guards are unchanged; final audit memory/task limit events are zero.

This turn changes the tracking and evidence only. It performs no package
selection, service restart, component publication, Item update, persistence write
or equipment command. Original runtime, configuration and evidence remain intact.
The two external shade-history mappings, remaining roots and consumers, loaded
API qualification, algorithm migration, coupled scenarios, experiments, lifecycle,
producer retirement and the full-plan acceptance gates remain open.
