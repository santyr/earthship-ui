# Last confirmed weather forecast during a publication outage

On December 1, several scheduled common forecast cycles were deferred for
host memory pressure. After the first recovery, the 09:35:15 MST issue expired
at 09:50:15 MST. Later attempts also encountered a publication admission
refusal and a busy acquisition window. The UI previously replaced the
forecast with an empty view instead of retaining the last confirmed issue.

## Source and qualification

The presentation server retains one confirmed daily, hourly, and day-detail
set. The stale envelope preserves the issue, upstream validity, and bundle
identity. The UI renders the prepared stale label without calculating
freshness. A bounded private archive holds at most 12 presentation scopes
and 1,561,024 bytes. At startup it is read with existing private-file
ownership and size checks and is never used as input to forecasting or
household advice. A lone legacy issue without verifiable clocks remains
ineligible for retention.

Focused tests covered fresh-to-stale, refresh errors, restart, fresh recovery,
oversized archives, HTTP and SSE, bounds, and the UI selection transaction.
The safe-compat shared build passed the browser-module audit. Staged Chromium
against the packaged server rendered the original 10 daily cards, 14 hourly
entries, rain amounts including 0.01 inch, and the day-detail modal.

## Deployment and live observations

Only the Earthship UI selection was changed. The initial archive was seeded
from the confirmed 09:35:15 MST state, using the original publication-time
view and the source's original expiry. Live read-only Chromium verified the
stale weather on Home and Weather and in the day-detail modal.

The ordinary 10:49 cycle and paired publication finished successfully. At
10:51:18 MST the deployed daily, hourly and detail endpoints agreed on the
new 10:50:15 MST issue, originally valid through 11:05:15 MST. The private
archive had updated to the new issue and live Chromium confirmed the fresh
display. A later failure will still be reported as stale if updates lapse.

Evidence and the exact source patch are retained at
`artifacts/last-weather-forecast-20261201.local/candidate.zXG0w1fo/`.
The immutable production manifest SHA-256 is
`5c18fa37bc1a03dc7d4c5d6d669ab74fa794c69c9f66dac57ef17e41db59803c`.
The app source is also preserved in the maintenance worktree. The package
adds only this fix to the previously selected release.

## Rollback

Run `node <evidence-directory>/select.mjs <maintenance-worktree> --rollback`
as the service owner. It verifies both immutable manifests, removes the one
exact owned selection drop-in, reloads systemd, restarts the UI, and checks
the original selection against the captured hashes. The private weather
archive can remain. The file transaction was tested in isolation.

## December 3 publication-deadline follow-up

During the December 3 native maintenance window, one daily endpoint sample
at 15:57:40 UTC showed zero days even though its last confirmed issue still
had an original deadline of 16:10:15 UTC. The neighboring ten-second samples
both rendered ten days. The recorded sample did not identify its cause.

A deterministic regression reproduced an empty publication when the
grouped forecast crossed the deadline on both its first projection and
its bounded retry. The snapshot owner now takes the optional retained
weather value at the same point that it withdraws an expired prepared view.
The historical envelope keeps the original source issue and expiry and
has no fresh lease. Expired thermal, energy, and storage views have no
weather fallback. Neither the browser bundle nor its calculation boundary
changed.

All 40 focused tests passed. The packaged HTTP and Chromium regression
observed only `available` followed by `stale`, and the day-detail
dialog remained usable. A separate staged outage test showed ten days,
14 hourly entries, and rain down to 0.01 inches. The two-file server delta
kept the browser assets byte-identical.

The first UI selection reached the service's early startup state before
the process environment could be read. The selector removed its new
drop-in and restored the predecessor. The retry waited for the expected
executable and process environment with a ten-second bound, then
verified the selected immutable release and relative environment binding.
Live Chromium verified Home, Weather, day detail, and five displayed rain
amounts, with zero page errors or write requests. The first ordinary
post-restart issue was published at 16:15:15 UTC. The live daily,
hourly, and day-detail endpoints agreed by 16:16:31 UTC and kept
its original 16:30:15 UTC deadline. The package manifest is
`d1c9b6de1af5408f7261289acc652ee81afba5fb7d7b5a970d17d053aaae7821`.

Evidence, the incremental patch, and the verified selection script are
under
`artifacts/last-weather-forecast-20261201.local/expiry-commit-20261203.vD6C98n6/`.
Apply the incremental source patch to the December 1 weather-display
source. For a UI-only return, use the successor evidence directory's
`select.mjs` with the maintenance worktree and `--rollback`. It removes
only its matching December 3 selection and verifies the restored December 1
runtime. The private retained archive can stay in place.

## December 3 OpenHAB Weather embed

The OpenHAB Weather iframe now receives its own bounded weather projection
from the same forecast owner as Home and Weather. The server prepares daily
and hourly temperature, wind, and rain labels, supplies their original
identity and clocks, and sends a compact lease renewal when those fields
are unchanged. After loss or expiry, the last confirmed projection carries
the historical label and has no current lease. Household advice and the
shared summary continue to require valid current evidence.

The existing private archive retains the embed in an optional field
alongside its original views. The aggregate 1,561,024-byte ceiling remains
in force. The embed contains at most ten days and 240 hourly labels. The
previous release read the archive successfully in the staged test.

All 49 focused Node tests and four Svelte tests passed. The production
build contained zero forbidden browser modules. Staged Chromium exercised
the original 16:30:15 UTC forecast through outage, process restart and
recovery. It rendered ten dates, five rain labels, ten wind labels and
230 hourly labels. The original expiry was 16:45:15 UTC, and the summary
withdrew on source loss. The staged browser reported zero page errors or
write requests.

The guarded selection restarted Earthship UI and verified the inherited
runtime environment. Live Chromium loaded the actual OpenHAB Weather
iframe and matched all ten dates and the rain and wind displays to the
server. At 16:36:30 UTC the embed, daily and hourly APIs, and private
archive agreed on the ordinary 16:35:15 UTC issue. Its original deadline
was 16:50:15 UTC. The embed response was 17,906 bytes and the complete
retained archive was 201,188 bytes. The live source stayed available
during these checks. The staged tests establish outage behavior.

The immutable manifest is
`8da15d314ba2f7f7e1dc468a5e7a61e904d09760c5c36d2cd0cdb8c255c24683`.
Evidence and the source delta are in
`artifacts/last-weather-forecast-20261201.local/embedded-weather-20261203.CgFsZ4rY/`.
The incremental patch applies to the exact server and browser input
recorded by the preceding December 3 release. The selected release
specifically excludes independent weather-sensitivity work from the dirty
maintenance checkout.

For rollback, run the new evidence directory's `select.mjs` with the
maintenance worktree and `--rollback` as the service owner. It verifies
both manifests, removes only its exact matching selection drop-in, and
restarts Earthship UI on the earlier December 3 release. The private
archive can remain.
