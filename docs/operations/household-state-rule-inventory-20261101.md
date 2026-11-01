# Installed rule inventory refinement, 2026-11-01

A bounded read-only OpenHAB acquisition at 04:45:35 UTC retained all 44 installed rules. Original response SHA-256 is `4d12a4576a4d04d90a1e2e42f14e0b720a2f2cf5d36e42bb18f1198edad5e0ba`. Originals, acquisition metadata, reproducible extraction and per-rule identities are private in `artifacts/shared-rule-resolution-20261101.local/`.

The refined lexical extraction records 129 configured/literal/local-constant Item reference candidates and 35 dynamic `getItem` calls. These figures use a different scope from the earlier 86 literal operations / 116 unresolved operation calls and must not be interpreted as 81 resolved dependencies. Helper calls, receiver aliases, imported scripts and non-getItem event APIs still require review. Lexical references alone do not prove a writer or consumer; no absence/retirement claim follows.

## Runtime estimator source review

The installed `hex_bms_ttd_smooth` source explicitly publishes three observational diagnostic Items through local receivers: `BMS_TimeToDischarge_Smoothed` (lines 118–123), `BMS_Runtime_Basis` (same helper), and `BMS_TimeToFull_Smoothed` (line 237 onward). It reads source-bound runtime/BMS receipts and uses `ConextGateway_ACPowerValue` persistence in its completed-night demand fallback (line 138). Its elevation helper consumes `Sun_Position_Elevation` (line 164).

The installed rule describes time-to-full zero as a sentinel for full **or** not charging, and derives a current/Ah estimate where supported. Zero does not prove physical charge completion. Its conditional current/load diagnostic is not the common weather-driven SoC forecast, acceptance model, or a qualified completion estimate.

Current integration source displays the smoothed discharge diagnostic on Home and Energy and the smoothed full diagnostic on Home. These are consumers to retain explicitly in the compatibility table until their diagnostic semantics and display tests have passed; migrating the common forecast does not establish that these Items are unused. This review did not modify the rule, Item state, persistence, controls or source selection.

Complete S00 consumer coverage and S19/S21 migration/retirement remain open. The raw acquisition can support further source review without additional OpenHAB requests.
