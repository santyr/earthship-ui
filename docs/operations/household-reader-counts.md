# Checking forecast compatibility readers

The production UI process emits an `earthship_reader_counts_v1` JSON event
to its existing journal after one minute, hourly thereafter and at orderly
shutdown. No new HTTP endpoint, service or browser subscription is required.

Inspect a bounded period of the local journal with

    journalctl --user -u earthship-ui.service --since '24 hours ago' -o json --no-pager |
      jq -c '(.MESSAGE | fromjson?) as $r | select($r.event == "earthship_reader_counts_v1") | {invocation: ._SYSTEMD_INVOCATION_ID, elapsed: $r.elapsedMs, final: $r.final, totals: $r.totals}'

Totals are cumulative for the process. For each invocation use its last
sample or subtract two samples for a specific interval. Never sum successive
snapshots from one process. A missing startup, missing final sample, journal
rotation, or unobserved period limits what can be concluded. Check service
continuity and journal coverage before comparing intervals.

Each fixed route key in src/server/readerCounts.js counts GET attempts after
host validation, including rejected queries, failed responses, probes and
reconnections. The presentation key covers the entire v1 presentation
prefix. Each request counts once regardless of how many events it streams.
The split uses the socket peer. Loopback can include forwarded traffic,
local clients and operator checks. Other can include proxies. Unknown means
the socket did not supply a peer. Forwarded headers are ignored.

These totals carry no client identifiers or response content. They cannot
measure unique callers, successful consumption, direct openHAB, database or
file reads, or compute invocations. A positive count calls for investigation.
A zero count alone never authorizes withdrawal. Check the owner map, external
dependencies, parity and rollback separately. Reverting the server release
ends collection without modifying the underlying forecasts.
