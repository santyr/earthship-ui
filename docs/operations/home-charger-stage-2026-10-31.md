# Home metadata and charger stage

The user requested feels-like/RH on the same row as local-day H/L, and the
existing OpenHAB charger-stage Item in place of generic battery-direction text.

UI release `d89a60c1b8be5b7ea85ae8682c20d9c29a55df02` was built from the previously
selected `1ab31ce` UI source plus the isolated presentation change. It was
selected at 2026-10-31T22:47:16 UTC by changing only the UI service's immutable
source paths. Relative OpenHAB connection bytes, shared-state flag, numerical
producers, model selection and equipment settings remain unchanged. The earlier
UI release and exact service drop-in bytes are retained for rollback.

Four source fixture cases verified normal and long/unavailable Home layouts at
1340×800 and 1280×720. The live six-page/modal/thermal audit passed at both sizes
with no mutations, page errors or overflow. The outdoor row is one line with
14.07 px and 13.44 px text respectively; its groups do not overlap. The Home
label matched the actual `ChargerStatus` Item, `Float`. Current-direction glyph
and charging animation remain independently derived from the existing electrical
signals. An unavailable charger Item displays unavailable rather than inventing
a stage. The initial cold-start audit sampled before weather readiness; retained
recheck waited for the real icon strip and verified all ten daily and fourteen
hourly icons. Evidence, source manifest and rollback definition are private in
`artifacts/home-outdoor-meta-20261031.local/` (`UI_ACTIVATION.json`,
`live-ready/browser.json`, `ui-before.conf`).

## Energy modeling request remains active

The subsequent user request explicitly requires charger state in energy
modeling. The display deployment alone does not satisfy it.

Live OpenHAB readback confirmed `ChargerStatus=Float`, native
`MPPT60_Native_ChargerStatusCode=773`, and a current
`Schneider_ChargerStatus_LastUpdate`. The managed `mppt60_native_status_mapper`
maps 768 to Not Charging, 769 to Bulk, 770 to Absorption, 771 to Overcharge,
772 to Equalize and 773 to Float, with other distinct protection/transition
codes. The managed `hex_schneider_safety` owner maintains source freshness;
it must not be weakened or reinterpreted as proof of completed battery charge.

Existing historical PV proxy training already restricts potential-proxy labels
to bracketed Bulk code episodes, low qualified SoC and rising charge; its
persistence-based held-mode assumption remains explicitly labeled. This does
not establish a live charger-phase input to the selected storage forecast.

`household_charge_context` and terminal-energy accounting currently provide
source-only primitives. The live cycle still needs original charger-stage
acquisition/clock/epoch binding, retention and actual model consumption. Reuse
the existing collector and native-source freshness; retain source-update clock
semantics rather than inventing a device measurement time. Preserve old receipt
versions and replay. Historical stage-conditioned acceptance/finishing-charge
evaluation must distinguish potential PV, captured energy and recoverable
storage. Float/absorption cannot set SoC, add bank capacity or establish a zero
completion ETA. Add and verify that integration before claiming this user
request complete; source/fit/activation and natural publication are separate.
