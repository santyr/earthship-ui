# OpenHAB Earthship temperature difference

The Earthship embed displays the prepared indoor-minus-outdoor Fahrenheit
difference from the household telemetry owner. It uses the existing atomic
OpenHAB state and last-update evidence for
`AmbientWeatherWS2902A_IndoorSensor_Temperature` and
`AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature`.
The server validates the units, applies the existing temperature freshness
deadline and station availability, and exposes the display label and source
clocks in one bounded scope. The native Temperature history card still
opens the analyzer for both Items. The ordinary Solar summary and the
shared Weather embed retain their existing routes.

## Qualification

Forty-nine focused Node tests and 18 Svelte tests passed. The packaged
production build audit reported zero forbidden browser modules. The
candidate rendered a fixture difference of 30.3 °F, withdrew it at
station expiry, recovered on a fresh reception, and released the
temperature scope on leaving the Earthship embed. The staged response
was 837 bytes. One fixed HTTP view registration increased the ceiling
from 52 to 53. Stream, buffer, source acquisition and timer limits
retain their existing bounds.

## Deployment and live verification

Earthship UI selected the qualified package and verified the inherited
runtime environment, fresh weather and the new temperature scope.
The new OpenHAB static wrapper was installed additively and its served
bytes matched the source. Private Chromium preview at 1280 and 1340
pixels verified the complete prepared page before publication.

The first administrative PUT targeted `ui_page`, a separate component
namespace. Its readback confirmed the write, while the live browser still
read `ui%3Apage`. At 16:53:18 UTC, the guarded return restored the
`ui_page` component body. OpenHAB generated a new metadata timestamp
for that return. The browser-selected original exactly matched the
retained preview input. At 16:53:46 UTC, the fixed
`/rest/ui/components/ui%3Apage/earthship` endpoint accepted the prepared
component and its readback matched. Only the analyzer card and the
selected summary frame changed within that page.

Live Chromium at both widths matched the 20.2 °F label and the served
forecast bundle. At 1280 pixels, activating Temperature history caused
read-only persistence requests for both original Items. Both viewport
checks reported zero page errors, Item writes and horizontal overflow.
The browser-namespace census reread all 13 pages and four widgets.
Separate MainUI expressions remained open at this check. The later
`household-state-mainui-buffer-20261203.md` records the Thermal Buffering
migration. The corrected 1280-pixel preview screenshot was recaptured
after the private rollback preview reused its filename. The original
preview JSON and both live browser records are retained.

The selected immutable manifest is
`da6c393057b605dd4543ac243b79c4c88f0296d70d491294f6d630a789aa6bac`.
Source delta, private evidence, and scripts are in
`artifacts/last-weather-forecast-20261201.local/earthship-temperature-20261203.vZqWPGsW/`.

## Rollback

Run `node <evidence-directory>/publish-live-page.mjs --rollback` as the
service owner. It compares the live component to the exact post-write
readback, restores the captured original body, and verifies the result.
The private rollback preview rendered that original with the prior
same-host summary route. The alternate namespace return also verified
the fixed component write and readback procedure.

For a combined UI return, run the page rollback first. Then run
`node <evidence-directory>/select.mjs <maintenance-worktree> --rollback`.
The selector verifies both immutable manifests, removes its exact matching
service drop-in, restarts Earthship UI on the preceding release, and verifies
the original environment and configuration. The additive wrapper may remain
installed.
