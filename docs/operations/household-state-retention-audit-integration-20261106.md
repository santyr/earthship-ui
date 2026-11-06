# Integrated read-only retention audit

## Operator interface

Revision `b52e3b60df56ba39667c4a4af0301bca220e4ca5` extends the existing
`openhab/scripts/household_state_audit.py` command with an explicitly requested
v5 retention-report path. Existing invocations keep their prior paths and report
schemas. The new path composes the already qualified consumer/custody readers;
it does not query a live database, acquire observations, run forecasts, select a
model/policy, change schedules or invoke collection.

Use the command from the retained qualified namespace or isolated completion
worktree under the existing resource launcher. The immutable execution copy is
`artifacts/shared-retention-audit-integration-20261106.local/closed/sources/`.
The exact supported Python, companion import path, resource envelope and actual
argument vector are retained in `EXECUTION_PROFILE.private.json` and
`ACTUAL_INVOCATION.private.json` alongside the evidence.

| Option | Contract |
| --- | --- |
| `--analytics-census`, `--analytics-census-sha256` | Complete pinned census manifest and every declared page; separate from legacy row-selected snapshots. |
| `--shared-weather-census`, `--shared-weather-census-sha256` | Exact pinned typed weather-scoring census; database and recovery dependencies remain protected. |
| `--weather-observation-custody` | Requires the weather census; exports referenced original measurement custody and its separate retention graph/plan. |
| `--retention-partition-rows` | Explicit size from 1 through 4096, preserving existing local/import/partition limits. |
| `--retention-seconds` | Explicit combined report deadline from 1 through 180 seconds; defaults to 60 in this path. |

The existing retention store, completed paged catalog, isolated report directory,
legacy analytics snapshot and optional energy/thermal-owner flags remain
available. Complete analytics-census mode cannot be mixed with row-selected
legacy snapshot mode. The new orchestration deadline leaves existing underlying
archive, projection, scoring and production limits in force. The actual combined
scope uses 180 seconds internally and a 210-second admitted outer job.

Reports must use a new private namespace isolated from every archive, catalog,
input-evidence folder, observer owner and supplied native owner. Inputs are
detached and byte-pinned; original parent/page signatures are rechecked before
output. Changed bytes, same-byte rewrites, incomplete arguments, future census
clocks and exhausted deadlines refuse. `REPORT.json` is written last after the
completed audit body and other report artifacts. Partial output is not a
successful report and must not be overwritten as a retry.

## Source qualification

The retained red test reproduces the unsupported command options. The initial
scope passes 43 cases. The final affected command/legacy/paged-consumer/health
scope passes all 55 cases in 30.90 seconds. It includes the combined 17-row
analytics census with weather and measurement custody, complete-page handling,
input/owner/report isolation, source drift, deadline refusal and legacy paths.

The frozen 623-source namespace passes the same 55 cases in 30.60 seconds,
peaking at 141,455,360 bytes under the admitted 1-GiB cap with zero memory/task
limit events. All source and relative fixture hashes are rechecked, and
production imports cannot fall through to the mutable checkout. Synthetic
fixtures are source qualification; the following actual data check is separate.

## Actual canonical-script execution

The actual `__main__` script runs with the recorded argument vector from the
qualified source namespace and produces the isolated v5 report. Its provided
catalog contains 16,525 files / 3,592,934,003 bytes. It binds every one of the
959 analytics census rows across sixty pages, 1,480 weather registrations,
408 recovery-discovery receipts and the 55 retained scores' fourteen original
measurement files. All exported analytics, weather-root and measurement-custody
binding bytes equal their independently qualified predecessor artifacts.
Original snapshot clocks and inputs are not recaptured or renewed.

The shared-archive plan uses five bounded partitions and retains all 16,525
objects with zero candidates. The separate measurement plan retains all 69
provided nodes with zero candidates. These graphs retain unknown lifetimes and
false live/global ownership, lifecycle and collection qualifications. They do
not establish complete current consumers, pending/other-domain ownership or
approved evidence lifetimes.

The complete run takes 83.569 seconds and peaks at 673,734,656 bytes under its
actually admitted 1-GiB cap. It records zero memory/task limit events. All 623
source hashes and exact predecessor binding equality are rechecked at closure.
Report audit ID:
`e57bb986269645c6a320d7d12451db712368407805406d1e036e79ee9cdc9438`.
Shared-archive plan ID:
`d9a2176d0987d6b531687b3978cb435734343940cb710219cb6c402bf113cbad`.

Private evidence is retained under
`artifacts/shared-retention-audit-integration-20261106.local/`. Full qualification
is sealed in `QUALIFICATION.private.json`, SHA-256
`d50f1d95b87b353cf8fd8c91ec62b3e45d628a067fac166f192030f6a241af4a`.
Earlier source namespaces, partial attempts and immutable artifacts remain
unchanged.

## Production and remaining work

Both original dirty checkout status/index fingerprints match their retained
baselines. The frozen parser and selected production source remain clean at
their original revisions. At 07:53:03 UTC a separate read-only observation sees
natural root `a5ad31fe3597045384d0efbb9db1788fbcc1c360be1f71b25c3628be86d31d85`,
published at 07:51:04 UTC with weather valid through 08:05:15 UTC, and successful
writer/capture last results. This is ordinary publication continuity, not
deployment of the audit source into production services.

Other lifetime contracts, complete current cross-domain/pending-source and
environment ownership, live sessions/exclusion, approved operational budgets
and reference retirement, actual collection/recovery/rollout and all remaining
revision-4 acceptance requirements remain open. No policy or service is selected,
original/database row deleted, label acquired or equipment command issued.
