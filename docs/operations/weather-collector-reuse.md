# WeatherNext collection and reuse on HOME

## December 18–25, 2026

The week from 16:50 UTC December 18 through 16:50 UTC December 25
(end exclusive) contained 168 hourly service starts and 168 worker
results. Exactly one result fell within each service interval on the
same boot. Worker and service invocation IDs were independently unique.
The collector reported an Earth Engine exception at 07:41 UTC December 22.
It archived results in the other 167 hours. The failure record cannot
tell us how many snapshots, if any, completed in that attempt.

| Downloads reported per successful collection | Collections | Counted transport / SDK requests per collection |
| ---: | ---: | ---: |
| 0 | 39 | 6 |
| 1 | 106 | 8 |
| 2 | 22 | 10 |

The successful results reference 329 profiles. They reported 150
downloads and reused 179 profiles that predated service start. The
original completion time and digest stayed fixed on repeat references
to the same horizon and run. The archive grew from 1,182 to 1,332 objects
between the first and last successful reports.
A read-only check of all 29 full-range and 123 interim originals verified
their digests, common site, original availability and all twelve bands.

The full week including the failed attempt had 1,308 counted requests
and 178,991,453 response bytes. The 39 runs with no new snapshots still
received 38,652,895 bytes. The collector initializes the SDK and
discovers runs even on archive hits. The aggregate counters cannot
assign bytes to individual calls, measure cloud compute, identify
downloads by other services or establish a change from October.

### Which issue used the new run?

Seven consecutive confirmed states, generations 27580–27586, contained
four distinct forecast bundles. At 09:41 MST the collector reused the
06:00 UTC full-range run and obtained the 10:00 UTC interim run.
The 09:35 and 09:40 MST issues retained the 09:00 UTC interim run.
The 09:45 and 09:50 issues used the new interim run. The original
availability, run ID and digest matched each profile in the archive
references. The 09:40 forecast was confirmed after collection but
its origin preceded collection. Comparing only the current diagnostic
to the current pointer would miss that distinction.

## Reproduction

Use filtered local journal records. Collector JSON can appear under
a managed worker scope. For each start of `weathernext-ingest.service`,
require an unambiguous terminal event with the same boot and service
invocation ID and one worker result between them. Preserve missing or
failed intervals. Scope names alone cannot prove ancestry.

Pass chronologically ordered records to
`scripts/review_weather_collection.review(rows, first_hour=..., hours=...)`.
Use the UTC hour containing the first scheduled start and at most
31 days. Each row contains offset-aware ISO `start`, `recorded` and
`finish` times, `service_id`, `worker_id`, terminal `result` and the
collector result as `value`. This review covers the existing full plus
interim core profile only. Keep all raw records and site data private.

For service-level reuse, compare original completion to service start.
Check each referenced digest with the archive's read-only reader.
For issue-level use, read confirmed originals, match both the extended
and near-term profiles, and compare against the original forecast
clock. Treat a state update retaining a bundle as the same issue.

## Site identity

The core cache lookup now requires the authoritative OpenHAB site
including its timezone. For the same run it skips originals from other
sites. The collector also checks the returned site before storing a
fresh snapshot. Existing originals retain their timestamps. This
change is limited to collection. It does not authorize changing the
configured site, station epochs or training population.

## HOME rollout on December 25, 2026

The collector release `4b4132da` applied the site checks from
`79e95ecc` to HOME's pinned source. The review tool in `9a0ca5eb`
runs offline. The release passed 104 tests including SDK coverage.
No historical wrong-site selection was established.

At 10:57 MST the user service manager loaded a source override for
`weathernext-ingest.service` while idle. The next scheduled run at
11:41 reused both original profiles with unchanged hashes and clocks.
It made six requests totaling 991,098 response bytes. Neither profile
needed a new download, so a live cache miss remains unverified.

The confirmed 11:40 and 11:45 forecast issues overlapped their
predecessors' validity. At 11:49 the five forecast presentation
endpoints and the read-only openHAB projection agreed on the 11:45
issue and its original deadline. This check covered HTTP responses.

For rollback, verify that the source override and underlying configuration
still match the activation record. With collection idle, reverse only
this override using the retained selector, reload the user manager and
verify the previous selection on the next timer run. Preserve the
original weather archive and all published forecasts.

### Scheduled download and downstream checks

At 12:41 MST the same release downloaded a new 48-hour profile and
reused the 360-hour original. Eight requests returned 1,028,946 bytes.
Read-only archive checks verified both short-range originals and the
extended original against their digests, completion times, run IDs,
site and twelve forecast fields. The 12:45 issue referenced the new
short-range profile and unchanged extended profile. The service
diagnostic's extended-profile match alone cannot establish this.
Check both sources in the confirmed issue.

At 11:50 and 12:45 the daily PV endpoint and energy presentation
agreed with the confirmed array DC intervals. An independent elapsed
time integration checked ten calendar totals, the remainder to Denver
midnight and eight rolling three-hour labels per issue. At 12:45 the
remaining potential was 7.56 kWh. The next 24 hours had 22.43 kWh
potential and 6.47 kWh modeled capture. These are conditional forecasts.
Both issues showed rain on the two days that met the 0.01 inch
threshold. The checks covered server responses. Five Node tests and
twelve Python tests passed, including synthetic Denver DST cases.
