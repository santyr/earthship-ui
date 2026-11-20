# Overnight forecast continuity on November 20

The 00:50 MST learner needed two scheduled retries and completed at 01:32:23.
At 05:17 the geometry, forecast, outcome scorer and six-hour learner timers
were scheduled. A read-only replay followed the predecessor chain through
121 consecutive household state generations and verified their original root
confirmations. For the window from 23:45 MST November 19 through 05:15 MST
November 20, it applied the earlier of the original weather and forecast
bundle expiries to each successive state.

The confirmed weather forecast stayed fresh throughout the learner retries.
Two later gaps account for 425.113 seconds of the 5½-hour window, giving
97.853% confirmed freshness. The first gap began at 03:55:15 MST and ended
at 03:56:15.532. Two preceding publication attempts had refused a segmented
temperature read at its deadline. The second gap began at 04:35:15 and ended
at 04:41:19.581. Three consecutive preissue captures at 04:25, 04:30 and
04:35 reached the issue deadline. An intervening state explicitly withdrew
the forecast before the next successful issue. An earlier isolated preissue
refusal did not exhaust the previous forecast's freshness. The journal
identifies the checks that refused the data. It does not identify the specific
operation that consumed the available capture time.

Using root publication times instead of confirmed readback times gives
412.736 seconds of gaps. Neither measure is a browser uptime measurement.
The replay and six journal refusals are retained in
`artifacts/shared-state-handoff-20261120.local/r76/overnight-continuity/`.
The replay accepts its recorded starting state ID to reproduce the same
window as the live head advances.

### How far the refused captures progressed

All four preissue deadline refusals (04:10, 04:25, 04:30 and 04:35 MST)
left complete frozen forecast intake bytes in the shared archive. For each,
the input identity matched, the embedded handoff matched the separate original
file, and the weather and thermal receipts resolved to their recorded bytes
and file signatures. Each thermal capsule named the same forecast issue.

| MST issue | Weather retained, seconds before issue | Thermal retained, seconds before issue | Frozen intake file last modified, seconds before issue |
| --- | ---: | ---: | ---: |
| 04:10:15 | 7.924 | 3.042 | 0.625 |
| 04:25:15 | 7.808 | 3.353 | 1.581 |
| 04:30:15 | 8.083 | 3.261 | 0.895 |
| 04:35:15 | 7.890 | 3.073 | 0.695 |

These file modification clocks place all four failures after the frozen
input file was written. They do not establish terminal readback, checkpoint
commit or publication. For further timing work, measure the existing intake
verification and checkpoint stages against the remaining issue time.

The source diagnostic now classifies both observed deadline checks and
reports the calling line inside the capture operation alongside the guard
that raised the exception. The capture, score diagnostics and cycle driver
suites passed 83 tests in a private checkout with the pinned helper and
literal policy files. The initial mixed-source run refused the helper hash
and the first private package refused a symlinked policy directory. The
diagnostic has not been installed. Receipts and the read-only reproduction
are in `capture-steps.log` and `verify_capture_steps.py`.

### Archive scan qualification

The selected archive reader builds a Path object and evaluates a filename
pattern for each entry whenever it checks for interrupted writes. Thermal
input retention repeats this check under the publication lock. Source
`a598a35` on `repair/forecast-archive-scan-20261120` enumerates the same
bounded directory once per check and constructs paths only for pending
files and their potential hard-link peers. Every entry counts toward the
ceiling before recovery changes any file. The parent reader's SHA-256 was
identical to the deployed module.

The live blob directory contained 53,073 entries when sampled. Both
implementations ran on the same host, in the same CPU and memory envelope,
against private directories of that size with regular digest-shaped filenames.
The control and candidate alternated order after warm-up.

| Timed operation | Samples per implementation | Deployed source median | Candidate median |
| --- | ---: | ---: | ---: |
| One recovery scan without pending writes | 8 | 0.163 s | 0.031 s |
| Retain four thermal input blobs, including five recovery scans | 3 | 1.821 s | 0.615 s |

Each batch wrote the same four content identities and passed a separate full
readback after timing. The batch used a synthetic thermal capture and private
issue clocks. It measures time saved before the checkpoint; it does not
measure a complete forecast cycle or establish a household availability gain.
The 42-check private run included publication, thermal input custody, recovery
and the batch benchmark. The initial checkout needed its tracked runtime
source permissions restored before the byte-custody fixtures would run. A
subsequent test run was interrupted by the audit guard; the successful run
used disk-backed scratch. Benchmark and test logs are in the overnight
continuity evidence directory. No production release was selected.

A separate 26-check run covered archive byte budgets, recovery past the old
32,768-entry threshold, admission at 65,536 directory entries and refusal at
65,537. Together the two successful runs passed 68 checks.

### Staged publisher and reader qualification

Source `7feccd9` applies the scan repair to the installed publisher revision
`8ad685c`. Deployment `90073af35d058e2fb974f2d937d679b49ccea7307f44b2c3c0ccb3c7719bf454`
is staged and unselected. Exactly one of its 590 packaged files differs from the
installed publisher. The fitted model, runtime, receipt, forecast settings,
32 GiB archive limit and protected sources matched. The staged dispatch retains
all 62 historical selections and adds the current publisher as its 63rd.
The original history window will need revalidation across the next transition.

The PV component profile was rebound to the changed runtime digest. Every
other field matched the installed profile, including the November 6 fit expiry.
This change confers no new component model validity. The weather and thermal
conditioning settings matched their originals.

The native service family was prepared. The handoff assembler and installation
verifier passed against the installed unit definitions and the original
scoring history in 79.84 seconds. The separate writer, learner and cleanup
owner each have a private planned unit file and exact reversible preimage.
The companion cleanup controller is `d8ba316`.

Three separate processes read the same real confirmed household state
(generation 9573) through the staged publisher, incumbent rollback reader and
installed calibrated scorer. All reproduced energy origin `7ca73303de48`
and complete serialized result hash `792a5991965f2fa6783f8dd84a79dd734d26683e0f6b40da5e91a519f787f1ff`.
A separate synthetic publication with over 32,768 archived weather blobs
passed all three readers. The synthetic case exercised candidate-produced
output. The real case exercised a retained incumbent publication.

The evidence is under `overnight-continuity/scan-release/` in the private r76
handoff directory. Live unit selection, coordinated recovery on partial
installation, and timing of a natural forecast cycle still require verification.
Before any selection, recheck the installed stages, the three recorded unit
hashes and the paired writer revision since the learner can advance naturally.

## Interrupted installation and recovery

The private scan-release packet now contains a read-only selection check and a
restartable learner and cleanup-owner alignment command. Selection requires
agreement between all six native unit files and the effective publisher. The
check rereads their bytes, the three paired files, and the manager selection
before accepting a snapshot. Alignment requires the writer to match first.
It holds the daily lock, checks the next scheduled launch and the original
retry record, then reloads and verifies the effective definitions. A retry
also reloads when both files already match, covering loss of the process
between the last file replacement and manager reload.

In disposable directories, both publisher selections and all eight possible
writer, owner and learner file combinations converged across 24 individual
file replacements. The rehearsal refused 12 mixed native cases, 16 manager
mismatches and 48 unknown paired files. A separate suite passed 39 cases
covering writer and schedule coordination, inspection races and interrupted
owner or learner alignment, including interruptions after reload.

At 12:46 UTC the read-only command verified the incumbent publisher, writer,
learner and cleanup owner on the host. The 256 MiB audit job needed
single-threaded Git index inspection (core.preloadIndex=false and
index.threads=1). The check exited successfully without reloading systemd,
starting a job or installing any file. Candidate installation, natural cycle
timing and overnight continuity remain unverified.

At 12:48 UTC a separate 384 MiB audit verified both sealed deployments,
their common fitted model and forecast configuration, and the full historical
dispatch sequence while observing the incumbent publisher. All 590 source paths
matched and only household/state_storage.py differed in content. All 63
historical selections matched the expected ordered sequence.

## Activation path and rollback after an issue

The native installer builds and verifies a fresh handoff under its reservation.
The original staging rehearsal occupied its required output directory.
Before selection, an atomic no-replace rename under the daily lock preserved
the original directory under its full handoff digest. The installer can now
create its own directory. Six fixture cases exercised retention, repeat calls,
and refusal on changed or unexpected contents. A second independent handoff
preparation and installation verification took 80.07 seconds and reproduced
the original bytes under a separate output directory. The writer resume check
requires those same bytes when the candidate is selected.

After a candidate issue exists, reverting the publisher alone would leave its
new scoring reference outside the incumbent dispatch. A dedicated rollback
package under deployment digest
`f3510e5b866f7eeca28996db16e14c43f23e8440bffd54665747eb075868c665`
retains both the candidate and the incumbent. The 12:51 UTC dependency check
inspected 74 originals and found one eligible historical reference that could
be omitted while preserving both selections. The private rollback stage
revalidated that proof and filled all 63 slots. All archives were preserved.
The rollback service family was assembled with the original interpreter and
common capture configuration. The reverse writer readback verified 590 source
file hashes, the original code revision, and its exact component profile
against the rollback family.

For an interrupted forward switch, inspect all native and paired files with
`recovery_check.py` before resuming any writer. If the publisher and writer
agree, use `align_idle_units.py` to inspect idle learner and owner alignment.
For a reverse switch after publication, use the rollback family and the original
writer, learner and owner bytes in one coordinated maintenance window.
Revalidate the historical dependency proof under reservation and coordinate
the writer and independent scoring schedules. The rollback family requires
the scan candidate as its predecessor. A changed deployment requires refreshed
planning. No live reverse switch has been exercised.

The private maintenance entry point is `scan_maintenance.py --check-only`.
The full 53-case coordination suite passed. At the time of these rehearsals,
the production daily forecast presentation returned ten available days.

The coordinated read-only preflight passed at 12:57:09 UTC. It verified
both forward stages, the reverse writer, effective publisher, original idle
learner and cleanup owner on the host. Before a maintenance run, verify
`qualified-maintenance-files.sha256` against digest
`81a9245358dd6382029052b1c9f9657688025c3557cdd9cf5ddc62b213b3a8fa`
and check its entries from the scan-release directory. The preflight receipt
records `execute=false`.
