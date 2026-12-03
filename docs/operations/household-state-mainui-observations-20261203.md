# OpenHAB Earthship zone and circulation observations

The Earthship embed now renders server-prepared zone temperature and
humidity, thermal mass and glazing comparisons, pump status, and last
circulation age. It reuses the existing station model, the existing Home
Item reader, and the existing observation transport. The scoped response
contains presentation values and source clocks. AmbientWeather readings
follow the station's reception times and expiry. The independent Shelly
temperature and humidity show their original OpenHAB update times as the
last reports. Temperature comparisons show the measured difference and
its direction. The existing controller status determines the pump reason.

The MainUI page keeps one link per distinct history action, including
the zone temperature, glazing comparison, zone humidity and pump series.
The duplicate links previously opened identical analyzer Item lists.
The removed Last Circulation card had display fields only. Its information
remains visible inside the embed.

## Source and staged verification

Thirty-four focused Node tests and 24 Svelte tests passed. The production
build audit reported zero forbidden browser modules. Capped staged
Chromium rendered all three zones and the source-specific clocks,
withdrew AmbientWeather readings at station expiry, retained the
independent Shelly observation, and reconciled on recovery. Leaving the
Earthship embed released its observation subscription. The staged
response was 2,270 bytes.

## Deployment and live verification

The guarded Earthship UI selection verified its inherited environment,
the ordinary 17:15:15 UTC weather issue, and the three zone readings.
The complete proposed page passed private preview at 1280 × 720 and
1340 × 800. The browser-selected `ui%3Apage` endpoint accepted the page
at 17:17:49 UTC and its complete readback matched. Four history rows and
the existing frame height changed. All distinct analyzer bindings were
preserved. The installed page contained zero configured value expressions.

Live Chromium matched the server's displayed values at both tablet sizes.
At 1280 pixels every affected history link issued the expected read-only
persistence requests for its original Items. Both viewport checks reported
zero page errors, Item writes, or horizontal overflow.

The remaining browser-namespace census covered 13 pages and four widgets.
It found 150 expression fields across five other pages and seven fields
across four widgets. These counts include constant and display expressions
and give the next migration a bounded inventory to classify.

The selected manifest is
`4ca54ceab817f5f6169380901dfcff0d448c51aa563e31db04a67a37446e4101`.
The incremental source delta and private evidence are in
`artifacts/last-weather-forecast-20261201.local/earthship-observations-20261203.UA8Otltv/`.

## Rollback

As the service owner, run
`node <evidence-directory>/publish-live-page.mjs --rollback` first.
It checks the current complete page against the exact publication readback
and restores the saved previous page. Then run
`node <evidence-directory>/select.mjs <maintenance-worktree> --rollback`.
The selector verifies both manifests, removes its matching UI drop-in,
and verifies the prior selection after restart. Both releases use the
existing static wrapper.
