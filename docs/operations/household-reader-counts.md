# Checking forecast compatibility readers

The production UI process emits an `earthship_reader_counts_v3` JSON event
to its existing journal after one minute, hourly thereafter and at orderly
shutdown. No new HTTP endpoint, service or browser subscription is required.

Inspect a bounded period of the local journal with

    journalctl --user -u earthship-ui.service --since '24 hours ago' -o json --no-pager |
      jq -c '(.MESSAGE | fromjson?) as $r | select($r.event == "earthship_reader_counts_v1" or $r.event == "earthship_reader_counts_v2" or $r.event == "earthship_reader_counts_v3") | {invocation: ._SYSTEMD_INVOCATION_ID, elapsed: $r.elapsedMs, final: $r.final, totals: $r.totals}'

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

## Comparing multiple UI invocations

Run from the repository root with the production Node version. Keep the
journal and output on the host. Use a fixed end time for a repeatable review.

    set -o pipefail
    journalctl --user -u earthship-ui.service --since '7 days ago' --until now \
      --grep 'earthship_reader_counts_v[123]' --no-pager -o json \
      --output-fields=MESSAGE,_BOOT_ID,_PID,_SYSTEMD_INVOCATION_ID,_SYSTEMD_USER_UNIT |
      node scripts/review-reader-counts.mjs

Discard output if the pipeline fails. The offline report gives each
invocation's first and last journal timestamps, process ages, sample count
and shutdown flag. Compare an open invocation with the live ID from
`systemctl --user show earthship-ui.service -p InvocationID --value`.
A different ID with no final snapshot means an unobserved tail. Check
service history separately for invocations with no snapshots at all.

* `latestTotals` adds the last cumulative count per invocation. It includes
  requests before the journal window if a process was already running.
* `betweenSnapshots` subtracts each process's first available snapshot.
  A process with only one snapshot contributes nothing to this field.
* `observedMs` sums elapsed time between first and last samples within
  each process. It excludes restarts, initial samples and open tails.
  It measures process time coverage, not continuous wall-clock uptime.
  Missing intermediate reports limit timing resolution.

The script refuses empty input, invalid shapes, counter or clock regression
within a process, changed boot or PID within an invocation, records after
shutdown, unsafe sums, lines over 16 KiB or more than 8192 samples. For
longer reviews partition by whole invocation. Never add totals from two
windows containing the same invocation. No result establishes permission
to remove a reader or stop a writer.


Version 2 counts seven additional observation routes. The chronological
summary, captured PV and battery performance, weather capabilities,
marginals, rain shadow and sensitivity keys cover only v2 invocations.
The report omits those keys when the input contains only v1 events.
Use `supplementalObservedMs` for the paired sample duration of these seven
routes, and check each invocation's event version. One v2 startup sample
gives cumulative totals but no paired duration. Update journal filters
to include both versions when comparing across the release.

Version 3 adds separate GET counters for advice feedback and operator
state. POST interactions remain excluded. For these two routes use only
`adviceJournalObservedMs` and v3 invocation records. Earlier versions omit
these keys entirely when reviewed without v3 samples. A zero duration
means no paired observations. The seven counters added in v2 continue
to use `supplementalObservedMs` across both v2 and v3 processes.

The running v2 process through December 24 at 04:08 UTC provided 76
consecutive hourly snapshots. The last seven intervals added 13,911
loopback and 14 other presentation attempts. None of the remaining 24
measured route totals changed. Advice feedback and operator state GETs
were unmeasured. The deployed browser contains a partial advice path
assembled at runtime, so searching built assets for literal routes alone
cannot rule out consumers. Preserve the compatibility surfaces.

## December 23 review through 22:44 MST

The seven-day query included 99 samples across three v1, eight v2 and
two v3 invocations. Twelve reported final samples. The remaining invocation
matched the running service and had only its initial sample. Paired
intervals covered 280,052,234 ms of process time across all versions.
They included 156,505 loopback and 222 other presentation attempts,
64 loopback shared-state attempts, six loopback daily PV attempts and
two loopback daily PV performance attempts.

Only the previous v3 invocation contributed paired v3 observations.
During its 833,409 ms interval, 622 loopback presentation attempts
were the only increases across all 27 keys. In particular, the two
advice journal GET counters had no increments over that short interval.
The review cannot establish the identity of occasional readers or
authorize retirement. Include all three versions in the journal filter.

At 22:58 MST the first hourly sample matched the active v3 invocation.
Across its 3,600,001 ms paired interval the presentation key gained
1,992 loopback attempts. The other 26 keys stayed constant. Every field
of the earlier three records matched on re-read despite different JSON
key ordering. This observation excludes the startup minute and open tail.
