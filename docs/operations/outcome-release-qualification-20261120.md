# Outcome scorer release qualification

On November 20 the historical November 1 package bfd59b9 matched all 2,876
entries in its retained file manifest. Compared with f69918b, Git records
changes to two worker modules, their two test files and two OpenSpec files.
The packaged versions of all six match Git. The selected service configuration
differs only in its release paths and revision.

The two frozen worker suites passed all 22 checks in 29.23 seconds under a
256 MiB audit job with eight tasks and a 120-second deadline. The original
private database replay took 27.94 seconds. Its two passes inspected 64
receipts, recovered 44 and identified 20 undeclared legacy receipts. The
qualification record confirms exact reproduction of the single original score
and its scope, with zero observation reads and zero operational database writes.

The 04:43 UTC selection precedes the failed first scheduled compact report.
That report lacks the completion time and its nested digest fails recomputation.
The corrected 8c1e5ff release was selected at 04:55 UTC. Its 05:52 UTC
scheduled invocation preserved the original score and produced three new
scores. The retained verification checks both identities and the ordering of
assessment, completion and service exit. The first-run failure and sustained
backlog requirements remain open. This historical review made no deployment.

The reproducible manifest, source, configuration and receipt checks are in
`artifacts/shared-state-handoff-20261120.local/r76/outcome-rollout/verify.py`.

## November 20 compatibility and recovery trial

The installed release reproduced the first retained shared score byte for byte.
Under the current reader the sole score-body difference before sealing was its
source manifest (weather_originals.py and weather_blob_storage.py). All metric
fields and clocks matched. Both implementations still generated the original
scope. Retain the original scorer for exact replay and qualify how prospective
scores identify their producing implementation before selection.

The source recovery report now exposes the total archive receipts and unindexed
receipts observed at discovery, including receipts left for later bounded
passes. All 22 focused queue and monitor checks passed under 256 MiB. On a
temporary copy of the live index under 512 MiB, a single 32-receipt discovery
pass completed in 46.74 seconds. It registered 32 receipts, added 38 target
keys, and preserved all 1,670 stored scores including scope, key and body.
At scan time 3,828 of 5,308 receipts were unindexed. The retained archive had
201 to 287 confirmations per trailing 24-hour interval over the preceding week.
The trial measures discovery alone. Scheduled end-to-end processing, backlog
drain and operational deployment remain open.
