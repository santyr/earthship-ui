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

Full record coverage, complete actual assembly, any uncovered thermal originals,
durable replay/integration with explicit lifetime policy, complete consumer and
ownership coverage, portable custody and collection/recovery remain required.
No production source, timer, model or equipment selection is performed by this
verifier. The collector remains disabled.
