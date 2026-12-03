# OpenHAB Earthship Thermal Buffering

The Earthship embed now displays the server-prepared Thermal Buffering
ratio and both temperature swings. The Home presentation owner already
reads the four indoor and outdoor 24-hour extrema, and shares the swing
calculation across both displays. The MainUI label keeps its original
0.5 °F comparison, rounding, and color thresholds. Its native Thermal
buffering history card still opens the analyzer for both temperature
sources. The installed `temp-highlow-24h` rule runs every 15 minutes.

The MainUI projection checks each original OpenHAB Item update timestamp.
The four updates must belong to the same quarter-hour cycle. The ratio
becomes unavailable when any required update is missing, a cycle is
mixed, or two scheduled intervals have passed since the oldest update.
This two-interval presentation allowance tolerates one missed rule run.
It measures the age of the published extrema and does not imply complete
underlying persistence coverage.

## Source and qualification

Fifty-two focused Node tests and 24 Svelte tests passed. The immutable
production build audit reported zero forbidden browser modules. The
staged browser rendered 3.1×, withdrew the ratio for mixed cycles,
restored it after all four inputs matched again, and released the
subscription when leaving the embed. Its scoped response was 597 bytes.
The registered HTTP scope ceiling grew by one, to 54. The existing
stream, acquisition, timer and buffer limits still govern the workload.

## Deployment and natural observations

The guarded Earthship UI selection verified the inherited environment,
weather, the temperature difference and the new observation scope. At
17:05:03 UTC, the live response matched all four Fahrenheit Items from the
ordinary 17:00 UTC extrema cycle. Outdoor high and low were 51.8 and
36.14 °F. Indoor high and low were 67.46 and 62.42 °F. The derived
display was 3.1×, with swings of 15.7 °F outside and 5 °F inside.

The exact proposed component passed private preview at 1280 × 720 and
1340 × 800. The browser-selected `ui%3Apage` namespace accepted the
single Thermal Buffering card change at 17:05:20 UTC and the complete
readback matched its prepared body. Live Chromium matched the ratio and
both swing labels at both widths. Activating the retained history card
requested persistence for both original sensors. Both checks reported
zero page errors, Item writes or horizontal overflow.

The manifest SHA-256 is
`284d71f5c9a3a52a53c33b31761d0beba657df06bc1fc45967e58166c5b04788`.
The exact source delta and private evidence are in
`artifacts/last-weather-forecast-20261201.local/earthship-buffer-20261203.mp332675/`.

## Rollback

As the service owner, run
`node <evidence-directory>/publish-live-page.mjs --rollback`. This
compares the currently selected MainUI component with the exact
post-write readback before restoring the saved original body. Then run
`node <evidence-directory>/select.mjs <maintenance-worktree> --rollback`.
The selector verifies both manifests, removes its matching service
drop-in, and checks the restored Earthship UI selection after restart.
The original page and preceding release were captured before the change.
The existing static wrapper serves both releases.
