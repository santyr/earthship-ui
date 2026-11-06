# Aggregate archive inventory

The serving recovery permits 32,768 aggregate retained objects, while the existing
segmented index and paged manifest still refused more than 16,384. This prevented
complete inventory of the recovered archive. The reader now distinguishes its
aggregate metadata ceiling from the unchanged local planner/directory limit.

The complete catalog includes charged archive objects plus uncharged root
controls and interrupted evidence. Its finite ceiling is the sum of the existing
32,768 aggregate and 16,384 root-directory bounds. This is an upper count guard,
not a latency guarantee for every possible input. Individual directories, flat
catalogs and local retention graphs retain 16,384; page size/count, lookup batch,
document/aggregate metadata, byte and edge limits remain unchanged.

The existing three-file aggregate serving repair is ported to this successor
source, preserving its newer observation control filenames and full source
behavior. The deployed `c03a180` worktree and every sealed package are unchanged.
No new producer, model, service, policy or collector is selected here.

## Verification

The new large fixture initially fails at the actual old segmented-index object
guard. After repair it passes segmented acquisition, complete pinned page
assembly, independent reopen and original-byte checks for 16,384 private
interrupted files plus the real fixture state/control files. Their unknown
semantics/lifetimes remain unknown. Flat capture and monolithic protected
planning still refuse. The scope reports ten passing checks, including nine
existing imported publication-fixture checks; it contains one new large test.

A separate scope passes 120 checks covering aggregate refusal, unchanged
directory/local-planner/page bounds, segmented races, paged custody, consumers
and the carried serving-capacity repair. Another scope passes 96 private
snapshot and native history-retirement/cache checks. These scopes overlap and
are not summed as a unique suite total. Tests retain 90-second job bounds and
normal adaptive admission; no per-job resource sample is inferred from logs.

Evidence: `artifacts/shared-aggregate-catalog-20261106.local/`.
The completed test scopes are `GREEN.xml`, `REGRESSION.xml`, and
`SNAPSHOT_HISTORY.xml`; `RED.log` retains the original failure.

## Remaining work

Acquire and validate a fresh dated archive copy/catalog beyond the old count,
then bind current consumer roots and bounded cross-partition planning. Complete
root/lifetime/collection authority and actual collection/recovery/rollout gates
before selecting a collector or claiming sustained retention. None follows from
a larger read-only inventory. Current forecast service checks remain separate.

## Private-copy cache boundary

The first new actual copy is stopped by the running resource-health guard after
9,621 files / 1,744,888,238 bytes. Its scope is terminal, has no completed
manifest, and remains retained. The journal records a 1.6-GiB peak over 12.06
seconds. The generic refusal does not identify the exact health subcondition.
Producer service results remain successful; no archive original changes.

Private snapshot writes now flush and synchronize each new audit file before
advising release of its clean cached pages. Private validation likewise releases
copied pages after complete byte checks and verifies descriptor identity first.
Production descriptors never receive cache advice. All source/private byte,
namespace, signature and clock checks remain, and host-pressure refusal remains
unchanged. All 21 snapshot checks pass, including a new descriptor-target test
that verifies synchronization/cache release touches only private audit files.
This is a separate correction from the aggregate-count reader change.
