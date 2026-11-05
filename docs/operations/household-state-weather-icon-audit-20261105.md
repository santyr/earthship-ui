# WeatherNext icon audit, 2026-11-05

The live UI renders the mapped glyphs, but the selected shared WeatherNext
product does not currently provide complete icon context. The audit found a
real day/night gap, separate from glyph loading and precipitation-type support.
No UI, producer, model or service was changed by this inspection.

## Live findings

The selected UI is
`artifacts/station-health-owner-20261105.local/ui-0e9f973fe21c`.
Its presentation mapper, WMO mapper, icon renderer, daily/hourly components and
detail modal match the audited repair-worktree bytes.

The final browser audit reads the exact source held by the application stores,
without injecting telemetry or changing store values. It checks SVG path data
against the declared icon assets for 164 glyphs: ten Home daily cards, ten
Weather daily cards, fourteen strip hours, ten modal headings and 120 modal
hours across all ten days. All render checks pass, without browser errors or
mutating requests. Forty-one existing condition, color, asset and component
tests pass separately; synthetic case coverage does not prove physical weather.

The held selected product is shared WeatherNext, with 232 forecast hours:

- All 232 normalized `isDay` fields are null.
- Its solar source is `UNAVAILABLE`, reason `NOT_PROVIDED`, with null original
  source/availability clocks and identity.
- No hourly weather-condition codes are supplied.
- Of the checked glyphs, 92 are the generic `mdi:cloud-outline` fallback.
  That asset loads successfully from the full same-origin offline collection.

Thus the displayed glyph matches its inputs, but clear hourly periods cannot
select the appropriate sun/moon icon. Generic partly-cloudy periods similarly
lack day/night discrimination. Daily summaries force a daylight presentation,
but lose the qualified daylight-hour filtering used for predominant conditions
and precipitation timing. Brief/overnight precipitation is intentionally distinct
from a whole-day rainy glyph; unavailable timing remains explicitly labelled.

The independent native `Forecast_10Day_JSON` capture contained daylight booleans.
The initial browser comparison crossed the independent native versus selected
shared source boundary near ordinary publication and correctly refused identity
equality. The final audit uses the actual held selected source. It does not mix
that native issue's daylight into another shared issue.

## Source attribution and required repair

`household/cycle_weather.py` calls
`load_selected_publication_forecast(self.archive, native_forecast=native)` without
its existing optional `astro_source` argument. The selected-publication/provider
path therefore retains unavailable solar context, consistent with the observed
`NOT_PROVIDED` product. Retain/pass qualified original Astro context through the
same captured provider and replay path rather than borrowing current Astro
events or another forecast issue in the browser. Preserve original source
identity, availability cutoff, expiry, numerical/model selection and weather
lineage. Qualify ordinary and frozen/restart replay plus hourly/day-summary views
before claiming this repaired.

WeatherNext condition codes and precipitation type remain a separate limitation:
the current feed supplies cloud fraction and precipitation depth. The mapper
does not infer snow, freezing rain, hail, fog or thunderstorms from temperature
alone. WMO glyphs for such source-provided conditions exist, but that does not
establish availability of those classifications in this WeatherNext product.

## Evidence

`artifacts/weather-icon-audit-20261105.local/ICON_TESTS.json` records 41 passing
cases. `attempt3/LIVE_ICONS.json` retains exact selected issue, solar-source
status, counts and per-view glyph observations. Its browser scope peaked at
373,780,480 bytes/61 tasks with zero memory/task limit events under the original
512-MiB/96-task/90-second admission and host/pool/swap guards. Earlier cross-source
and incomplete-audit-catalog attempts remain separate; neither changed the UI.

This is an audit finding, not an icon repair, scientific condition validation or
completion of shared weather acceptance. Shared publication had resumed naturally
by the audit; source lifecycle changes in this worktree were not deployed.
