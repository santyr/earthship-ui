# Installed rule inventory refinement, 2026-11-01

A bounded read-only OpenHAB acquisition at 04:45:35 UTC retained all 44 installed rules. Original response SHA-256 is `4d12a4576a4d04d90a1e2e42f14e0b720a2f2cf5d36e42bb18f1198edad5e0ba`. Originals, acquisition metadata, reproducible extraction and per-rule identities are private in `artifacts/shared-rule-resolution-20261101.local/`.

The refined lexical extraction records 129 configured/literal/local-constant Item reference candidates and 35 dynamic `getItem` calls. These figures use a different scope from the earlier 86 literal operations / 116 unresolved operation calls and must not be interpreted as 81 resolved dependencies. Helper calls, receiver aliases, imported scripts and non-getItem event APIs still require review. Lexical references alone do not prove a writer or consumer; no absence/retirement claim follows.

## Runtime estimator source review

The installed `hex_bms_ttd_smooth` source explicitly publishes three observational diagnostic Items through local receivers: `BMS_TimeToDischarge_Smoothed` (lines 118–123), `BMS_Runtime_Basis` (same helper), and `BMS_TimeToFull_Smoothed` (line 237 onward). It reads source-bound runtime/BMS receipts and uses `ConextGateway_ACPowerValue` persistence in its completed-night demand fallback (line 138). Its elevation helper consumes `Sun_Position_Elevation` (line 164).

The installed rule describes time-to-full zero as a sentinel for full **or** not charging, and derives a current/Ah estimate where supported. Zero does not prove physical charge completion. Its conditional current/load diagnostic is not the common weather-driven SoC forecast, acceptance model, or a qualified completion estimate.

Current integration source displays the smoothed discharge diagnostic on Home and Energy and the smoothed full diagnostic on Home. These are consumers to retain explicitly in the compatibility table until their diagnostic semantics and display tests have passed; migrating the common forecast does not establish that these Items are unused. This review did not modify the rule, Item state, persistence, controls or source selection.

Complete S00 consumer coverage and S19/S21 migration/retirement remain open. The raw acquisition can support further source review without additional OpenHAB requests.

## Parsed helper candidate analysis

A subsequent non-executing Acorn 8.17.0 pass over the same original captured source records 70 actual `getItem` AST calls. Bounded literal/object/array/helper/callback propagation resolves argument candidates for 67 calls in the supported subset. Three SouthOutlet calls remain dynamic; the native DSL mapper and a nested-scope owner module require separate analysis. The runtime diagnostic's extracted union exactly matches all ten manually reviewed read identities.

These counts are candidates, not a complete semantic proof: assignment/mutation, closures, imports, reflective methods and non-getItem event operations need independent review. This pass does not close the entire Item/artifact consumer inventory or authorize retirement. The private `ast-review/` directory retains the extractor, parser version, exact original hash, full candidate report and manual crosscheck; the redacted source map records its extractor SHA-256. No rule script was executed and no operational state changed.

## SouthOutlet dynamic actuator argument review

The three remaining SouthOutlet `getItem` arguments are resolved against the captured installed source, whose exact rule hash is recorded in the source map. The state helper receives fixed CFG fields and the two-element pump list. The command helper receives only that list or the selected cycle pump. The delayed callback captures `beginCycle`'s pump; both actual automatic/manual callers explicitly pass `selectedPumpItem()`, whose two branches are the configured South and East pump Items. External request content does not supply an arbitrary actuator Item.

This owner consumes existing observed/safety inputs, including qualified SoC receipts, voltage/comms, current sky condition and sun elevation. It does not consume the new projection or a forecast Item. Retain this protected owner and its guards; shared advice is not a replacement for its safety chain. Existing switch Item state is not thereby qualified as physical device feedback. This source review sent no command and does not prove physical operation, complete all non-getItem operations, or close unrelated consumer coverage.

## Remaining owner/module review

The captured native status mapper is DSL, not unsupported JavaScript. Its entire script reads `MPPT60_Native_ChargerStatusCode`, maps 768–788 to 21 distinct labels and post-updates `ChargerStatus`; it sends no command. Existing energy input context accepts codes 768–776 and retains unsupported raw code/label evidence without inventing charge acceptance or completion. This is an explicit model-context limit.

The NightLoad module contained same-named callback helpers in separate function scopes. Refining function-scope identities admits that module without executing it: the updated pass sees 85 getItem calls, 78 candidate-resolved in its supported subset and seven residual calls. Three are covered by the SouthOutlet review. The four NightLoad sites use fixed state/provider identities, two literal command matrices, or `DEVICE_ITEMS[request.device]` after own-key validation in `parseDeviceRequest`. The configured device keys map only to dishwasher, Shureflo and goat-camera Items. The fixed override matrices address dishwasher/Shureflo, not arbitrary request-supplied Items. This control owner consumes no shared projection or forecast Item and remains under its existing request/result/ledger/override authority.

The mapper and both protected owners are retained, not forecast producers to retire. Manual reviews cover the residual call arguments; the parser's mutation/import/reflective/non-getItem limitations and full consumer-inventory gaps still apply. Exact captured source hashes and scoped conclusions are in the redacted source map. No operational rule or equipment behavior was changed.

## Installed file and configured MainUI consumers

A separate bounded read-only capture covers 30 entries under installed automation, rules, scripts, HTML and sitemap directories. It retains 27 text originals totaling 98,578 bytes. The 39,678,680-byte notification utility exceeds the existing 16 MiB file-hash bound and is explicitly excluded; backups/extensionless entries are not asserted as loaded code. One service-owned source required an administrative read; no permissions changed. Ten literal application-JavaScript rule registration IDs match the captured installed rule list. Matching registration IDs do not prove cached executing bytes equal the file snapshot.

The installed planter-fan source retains its existing qualified-SoC/daylight/telemetry control owner. Shade recommendation persistence is a policy owner with no motor command; the provider-history file has an empty prepared mapping and no implicit default mapping path. Neither is evidence of commissioned shade positions or effects. No installed application file was modified.

Current JSONDB UI configuration adds concrete compatibility consumers outside the Earthship application: page `earthship` references weather high/low and `Thermal_Advisory`; page `page_69e95753c4` references weather temperature/high/low/precipitation/UV Items; page `page_a7cb064d99` references predicted daily PV, predicted trough, legacy error metrics and runtime diagnostics; widget `battery-metrics-vertical` references discharge/full runtime diagnostics. Three current JSONDB files contain 16 configured components. Raw configured sources, hashes and acquisition clocks are private in `artifacts/shared-installed-files-20261101.local/`.

These are configured consumers, not proof of selected/rendered use or current numerical validity. No page/widget was changed. Resolve their selection, Item semantics/freshness and migration or explicit compatibility status before retiring writers or claiming complete consumer consolidation. UI dynamic expressions, external webviews, imports and runtime artifacts still require review.
