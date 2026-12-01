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
