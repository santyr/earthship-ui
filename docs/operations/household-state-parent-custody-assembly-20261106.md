# Complete preparation custody verifier, November 6

Commits `f0ddda7` and `c5d2214` add
`household.state_original_parent_results.assemble_parent_custody`. The verifier
requires complete, nonoverlapping coverage of the identified preparation index.
It independently inspects all blob payloads in the dated catalog, so omitting a
preparation from both the index and worker results cannot produce an empty
complete assessment. Unsupported derived schemas refuse completion.

Every worker proof must match its original binding, complete source provenance,
record identity, exact parent closure and successful resource receipt. Rebind
capture/preparation clocks, preparation byte identities and bundle identities to
the retained originals. Bundle identity uses the existing wire composition over
original values; it does not repeat heavy worker validation or run a numerical
forecast. Rehash the referenced original parents and independent private copies
and close with source/file checks without mutating callbacks.

Worker and verifier source namespaces remain explicit and separate. Verify the
entire worker delivery package as well as its runtime Python signature map.
The actual worker package has 625 files: 607 runtime Python files and eighteen
additional policy, configuration, Java, service and fixture files. Package count
and runtime namespace count are different contracts. Preserve original worker
bindings and proof identities when verifying them with newer source.

Deduplicate verified thermal-result handoffs and report each result's original
completion clock and referring preparation IDs. Report thermal results lacking
preparation proofs explicitly. A complete preparation assessment cannot silently
claim complete thermal-result coverage. Live ownership, operational policy,
lifetime assignment, numerical/physical qualification and collection remain
separate, unqualified gates.

## Source and cold qualification

The initial affected source scope passes 30 cases. The first real incomplete
input check exposes the package/runtime-count mismatch and is retained as a
failed attempt. The package correction passes all seventeen verifier cases,
including a delivery with pinned files outside the runtime namespace. The final
frozen scope passes 31 verifier/custody cases in 104.38 seconds, peaking at
196,734,976 bytes under a 512-MiB cap with zero memory/task limit events.

Cases refuse gaps, duplicate coverage, resealed clock/bundle/parent changes,
source mismatch, resource-limit events, missing counters, invented collection
authority and invented thermal results. Positive thermal assembly executes no
additional native kernel. An orphan thermal result remains explicitly uncovered.
Input mutations in callbacks cannot rewrite detached coverage.

Final frozen source is `c5d221433d0fef7c079708baa0aa71d408093d12` in
`artifacts/shared-parent-custody-assembly-20261106.local/attempt2/closed/sources`.
The earlier frozen 626-file namespace and failed actual attempt remain unchanged.

## Actual incomplete-coverage refusal

The corrected verifier reads the actual 625-file worker package and distinct
runtime binding, then rejects the first four proofs against the full 411-record
index with `complete original preparation coverage required`. The admitted
check takes 13.29 seconds, peaks at 230,993,920 bytes and records zero limit
events. This qualifies real source-package compatibility and refusal of partial
coverage; it does not qualify complete actual assembly or its payload scan.

`SOFTWARE_QUALIFICATION.private.json` seals source/cold results, actual refusal,
frozen source hashes and preservation of the original checkout/index pairs,
frozen scanner and deployed source checkout. It keeps complete actual
preparation/thermal assessment and full-plan flags false.

## Live recovery and remaining execution

The earlier two-job audit caused production admission failures. Record the
outage, drained dispatcher, natural recovery and measured budget correction in
[Audit admission interference and recovery](household-state-audit-production-headroom-20261106.md).
Source tests and worker memory checks did not establish producer continuity.
Background checks now leave 1,536 MiB of additional admission headroom.

The four-batch serialized pilot passes with fresh publication during its run.
All 304 completed preparation proofs remain qualified. The remaining 107
records have resumed through `run-batches-v2.py --label REMAINING`, one 512-MiB
job at a time with the production reserve and fresh-weather dispatch gate.

## Complete dated execution and resource refusals

The serialized coordinator exits zero at 11:38:29 UTC with all 411 preparations
covered by 103 successful batches. The highest batch peak is 318,013,440 bytes;
the longest batch takes 75.89 seconds. All batch memory/task event counters are
zero. These are complete worker results, separate from whole-corpus assessment.

The independent frozen verifier completes twice and produces identical logical
assessments except for assessment time and identity. Both independently classify
all retained blobs, rebind all 411 preparations and verify 370 of the 375 thermal
result records. Five thermal object IDs have no preparation proof:

```
4434a86ea17332e9d5ba720da9ac782354d6d70e663edf2e8416347b02df192d
534e22d9248b5f5e35e746f9fa660609ba8e4c0152fdb7660ed063b06d9a4168
7ecbc1ca910032017deb0d0dc5409347bdcead4798b9b0de05a53196a37ffed3
85fc60460160f161b506382438206ebca2bc2e2f21b4afc6edf2bd40f93caab1
ad2cfa90e46f7f7371844d863362a339c3b04f97696fcbaea4a772c9a58fd60c
```

Neither whole-corpus run is resource-qualified. The first takes 177.13 seconds,
reaches its 797,966,336-byte admitted cap and records 4,918 `memory.events max`
events. The repeat takes 176.59 seconds, reaches its 759,169,024-byte cap and
records 3,719 max events. Neither reports OOM, killed processes or task events.
Anonymous memory is approximately 200 MB at closing, while file-cache charges
are approximately 530–569 MB. Logical success does not override these counters.
The full qualification scripts remain unexecuted because they require zero
events and a peak below the cap.

A reviewed helper releases only clean pages for the 16,525 private snapshot
copies after checking their unchanged signatures. It does not materially reduce
shared-pool usage and does not touch live originals. The host has approximately
10 GB available and zero reported memory-pressure averages; the pool retains its 6-GiB cap and
5-GiB high threshold. The 3-GiB host reserve and 1,536-MiB additional production
headroom remain unchanged.

Automatic approval review rejects a proposed 3-GiB preferred job allowance,
citing scarce shared-pool memory and the earlier production-admission incident.
That command does not run. The safer repeat requests a 1-GiB preference, but
admission selects the smaller actual cap recorded above. No larger pool or
production allowance is installed. Retain the rejection and both assessment
attempts rather than treating the repeat as qualified.

Live weather is fresh before both attempts: the latest pre-repeat observation
at 11:46:27 UTC has a state published at 11:46:04 UTC and weather valid through
12:00:15 UTC. This is independent natural publication evidence, not an archive
qualification result.
After both attempts, the 11:54:01 UTC readback is also fresh: state published at
11:51:05 UTC, weather valid through 12:05:15 UTC. Pool max/high remain
6,442,450,944 / 5,368,709,120 bytes. Original checkout status/index fingerprints
still match the retained baseline. Strict OpenSpec validation passes.

Artifacts are in `attempt2/`: `ACTUAL_RESULT.private.json`,
`ACTUAL_ASSESSMENT.private.json`, their `_V2` counterparts, batch receipt pins,
`PRIVATE_COPY_CACHE_RELEASE_V2.private.json`, `PREFERRED_ALLOWANCE_REVIEW.private.json`
and the live observations. `COMPLETE_LOGICAL_FINDINGS.private.json` records the
complete worker coverage, matching logical results and failed resource gate.

These findings prompted investigation of the original-byte reader's cache behavior under the existing
pool and production reserves. The current kernel is 7.0 and its installed
`linux/fs.h` defines `RWF_DONTCACHE`; compatibility, semantics and a bounded reader
required implementation and tests at that checkpoint. These observations alone
did not qualify such a reader, and no live-original cache eviction was authorized.
Separately validate the five unmatched thermal records without manufacturing
missing handoff/delivery evidence or running numerical inference.

## Subsequent resource-qualified completion

The explicit bounded reader at `6821749` passes 52 source and 52 closed-namespace
cases plus a real same-filesystem kernel probe. Its complete actual assessment
qualifies all 411 preparations and 4,540 original/copy parent objects in 176.47
seconds, peaking at 251,465,728 bytes under a fixed 512-MiB cap with zero events.
Custody data matches the buffered result; the newer version explicitly records
read mechanics and verifier provenance. The five unmatched thermal records
remain unchanged. This resolves the complete preparation assessment's resource
gate while retaining both failed attempts and the larger-preference rejection.
See [Bounded original hash reader](household-state-original-hash-reader-20261106.md)
for frozen source, qualification pins and fresh natural publication evidence.

The five unmatched thermal originals subsequently receive independent
source-bound custody proofs without synthesizing handoff or availability.
See [Independent thermal-result custody](household-state-independent-thermal-custody-20261106.md).
Complete thermal coverage assembly and closing checks,
durable replay/integration with explicit lifetime policy, complete consumer and
ownership coverage, portable custody and collection/recovery remain required.
No production source, timer, model or equipment selection is performed by this
verifier. The collector remains disabled.
