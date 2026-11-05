# Forecast wind and precipitation presentation

The requested UI change adds forecast wind to daily cards, the hourly strip,
weather detail and the shared weather view. Speeds use the selected forecast's
existing mph fields. Daily cards show the range across available hourly points;
tooltips retain local hourly mean versus native instantaneous forecast scope.
Missing speeds create neither a calm value nor an invented direction or gust.
Actual zero wind remains visible.

Wind badges accompany the primary sky, night or source hazard icon, rather than
replacing it. The display bands are breezy from 15 mph and windy from 20 mph,
informed by [NWS forecast terminology](https://www.weather.gov/ppg/forecast_terms).
These are UI cues for forecast points/periods, not official warning products or
proof of sustained-wind duration. A daily badge refers to qualifying forecast
periods within that day's available hours. The wind glyph is included in the
small local icon collection.

Forecast precipitation amounts below **0.01 inches** are omitted, including the
old `<0.01″` label. Exactly 0.01 inches remains visible. Positive probabilities
remain separate from amounts; tiny positive probabilities render as `<1%`
rather than rounding to zero. Known zero/trace amounts do not become missing
data. Genuine absence of both probability and depth remains unavailable.

The same amount threshold applies to hourly/daily text, accessible summaries,
chart bars and tooltips. Raw forecast quantities and retained source arrays
remain unchanged; separate chart display arrays suppress trace-depth bars.
Sky/precipitation classification and numerical/model selection are unchanged.

## Source and fixture qualification

The final affected unit/component suite passes **91 cases** across eight files.
Coverage includes threshold boundaries, calm/missing wind, source wind
statistics, badge coexistence with sunny/night/hazard icons, positive probability
traces, amount suppression, actual 0.01-inch display, selected-forecast mapping,
gap preservation and withdrawal on the existing expiry clock.

All **28 supported browser cases** pass for the Home, Weather, modal and
Earthship views at 1340×800 and 1280×720. They verify visible wind badges and
values, hidden trace amounts, card/modal fit, focus restoration, forecast gaps,
and absence of unexpected fixture network/command activity. Both existing
maintenance and safe-compat fixture builds complete.

The first browser pass found a 33-pixel forecast row overflowing its 28-pixel
allocation at 1280×720. Adjusted metadata line height resolves that regression.
Earlier test expectations and that failure are retained separately. The first
UI package is superseded because the user subsequently requested trace
suppression and wind badges.

The final browser scope peaks at 690,987,008 bytes and 92 tasks. Its disposable
check cap is 1 GiB/128 tasks, retaining the existing host reserve, shared pool and
swap guards; the task margin follows earlier observed 92–94-task peaks. The
candidate build peaks at 735,416,320 bytes. Both final scopes record zero memory
or task limit events. Production resource settings are unchanged.

## Package and selection boundary

The revised candidate is
`artifacts/forecast-wind-ui-20261105.local/v2/ui-wind-20261105`.
It copies the actually selected `ui-0e9f973fe21c` release, replacing exactly nine
frontend files: seven existing presentation files, the common icon JSON, and
the new shared condition-icon component. All other source bytes and the working
relative OpenHAB configuration are preserved. No shared numerical producer,
backend API source, model, Item, equipment policy or control authority changes.
The isolated package's production build succeeds.

`v2/UI_PACKAGE.json` SHA-256 is
`b06a74fe04ee66a71b8d49790c99e7af8d07ccab2fbbee74e0e490f0e6767e15`.
`v2/QUALIFICATION.private.json` binds source/test files, original/current source
comparisons, fixture results, build, package, exact proposed UI selection diff
and rollback helper. Its SHA-256 is
`311c6d38dde8eeb83b29e1356784a004a09ee691c12bcb0c15292ae28cd86721`.
Main and original implementation checkout status/index fingerprints are
unchanged.

At source qualification, production still selects the previous release. The
prepared selection changes only the two UI release paths in its existing
service drop-in, restarts only the UI, checks source/routes/resource settings,
and restores the original drop-in and UI on a failed switch. This narrow UI
delivery follows the user's specific requests to change the displayed wind,
precipitation and icons, with the existing service-impact approval workflow.
It is separate from the pending review of the shared numerical runtime closure.
Production selection and natural browser observations require their own record;
source/fixture success does not establish either.
