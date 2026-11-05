# Forecast wind and precipitation presentation

The requested wind/rain/icon update is deployed in
`artifacts/forecast-wind-ui-20261105.local/v5/ui-wind-20261105`.
The UI service is active from that release. Source is isolated on
`feature/forecast-wind-ui-20261105`, commits `8174d7f` and `4018d09`, based on
its actual previous production source `0e9f973fe21c`. The broader shared
numerical runtime was not selected or changed by this UI rollout.

## Behavior

Daily cards show the range across available hourly wind forecasts in mph.
The hourly strip, detail and shared weather view also show forecast wind.
Tooltips retain local hourly mean versus native instantaneous scope. Missing
wind creates neither a calm value nor an invented direction or gust; actual
zero wind remains visible.

A wind badge accompanies the original sky/night/source-hazard icon. Display
bands are breezy from 15 mph and windy from 20 mph, informed by
[NWS forecast terminology](https://www.weather.gov/ppg/forecast_terms).
These point/period display cues do not assert sustained-wind duration or an
official warning. Daily badges refer to qualifying forecast periods. The wind
glyph is included in the small local icon collection.

Forecast precipitation amounts below **0.01 inches**, including the previous
`<0.01″` label, are omitted from daily/hourly text, accessible summaries, chart
bars and tooltips. Exactly 0.01 inches remains visible. Positive probabilities
remain distinct from amounts; tiny positive probabilities display `<1%`.
Known zero/trace amounts do not become unavailable data. Raw forecast quantities
are preserved; separate chart display arrays suppress trace-depth bars.
Existing sky/precipitation classification and numerical selections are unchanged.

## Source and fixture qualification

The actual production-base overlay passes **114 unit/component cases** across
11 files and **28 supported browser cases** at 1340×800 and 1280×720. Cases cover
wind/rain thresholds, calm/missing wind, preserved sky/night/hazard icons,
original expiry and gaps, station-outage masking, native recovery in shared
mode, source identity, every day card, remaining-day temperatures, wet
remaining-period labels alongside wind/PV, modal fit and focus restoration.
Both existing maintenance and safe-compat fixture builds complete. Review
screenshots are retained in the final browser output directory.

The completion tree's earlier 91-case qualification is a separate forward-source
phase, not extra production-base test credit. Its planned forecast selector is
not substituted for the currently deployed selector. The final daily renderer's
spacing fixes are also retained in that forward tree.

## Packaging, selection and corrections

Relative to the original production release, exactly nine frontend files change:
seven existing presentation files, the common icon JSON and the new shared
condition-icon component. All other source bytes and the working relative
OpenHAB configuration are preserved. No backend API source, Item, numerical
producer, model, equipment policy or control authority changes. The working
`selectDisplayWeather` selector and source-identity attributes are explicitly
preserved and functionally tested. The final v5 stage changes only the daily
renderer's spacing relative to the already selected v4 wind update.

An initial v2 package copied an unrelated modal-selector difference from the
completion tree. It was detected after selection and the original UI was
restored; that activation does not count as a successful wind deployment.
The corrected overlay was applied to an isolated checkout of the actual
production base. Six stale browser fixture expectations were corrected to
respect the existing station freshness owner, without weakening that owner.

A live v4 check then found the current-day temperature/remaining label occupied
32.375 pixels in a 28-pixel row. The final line-height correction and expanded
all-card browser regression resolve it. One initial v5 source/layout observation
failed without detailed field output; the immediate single-view recheck passed.
Final full checks use a bounded wait for matching DOM/selected-forecast identity
and settled layout before comparison. Original clocks and data are not renewed,
replaced or injected. All failures, superseded packages, rollback and intermediate
observations remain retained separately.

The UI-only selections followed the user's specific requests through the
existing service-impact approval workflow, with exact drop-in rollback.
Only the UI was restarted. Energy, Weather, Shades and Controls routes return
200; the existing performance API returns its v4 schema. UI resource settings
are byte-for-byte unchanged from before the first switch. The pending review
of the shared numerical closure remains a separate gate.

## Natural browser observations

The final read-only browser check passes on Home and Weather at both sizes.
Each view shows ten days from the currently selected **shared** weather, with
matching issue/bundle identity between the view and its modal. Weather shows
13 available hourly wind values, preserving its missing slot. Every rendered
wind range, hourly speed, badge decision and rain amount matches the selected
forecast. All cards and modals fit, with no page errors, external-origin
requests or HTTP mutations.

Across the four views, 36 of 40 repeated day rows suppress actual amounts below
0.01 inches. Current forecast speeds are below the badge threshold, so no
windiness badge is expected naturally; controlled fixtures separately prove
breezy/windy rendering. This is UI verification, not wind-model skill or
physical-sensor qualification.

## Resources and retained evidence

Final fixture browsers peak at 700,157,952 bytes / 92 tasks; the candidate build
at 756,506,624 bytes; natural browsers at 393,056,256 bytes / 69 tasks. These
recorded successful scopes have zero memory/task limit events. Disposable
checks use existing host reserve, shared pool and swap guards, with measured
headroom in the 768–1024 MiB / 128-task browser/build profile. Production limits
are unchanged. Main and original implementation checkout status/index
fingerprints remain unchanged.

Evidence is under `artifacts/forecast-wind-ui-20261105.local/`.
The final package manifest SHA-256 is
`e970677ad609ec46535dfbc294f745b9d6ad20e18da8b4e270340621c1371759`.
`v5/FINAL_QUALIFICATION.private.json` binds the selected source, tests, build,
package, activation, rollback history and natural observations; its SHA-256 is
`214a964e4961e65e09097d43fc54477e712e3ecf3001ef303a6b3cc44fbf148a`.

This closes the two scoped UI follow-ups. Full consumer inventory/migration,
scientific qualification, producer retirement and broader shared-state gates
remain open; the full plan is not complete.
