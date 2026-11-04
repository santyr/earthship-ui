# Shared archive reader ownership

The selected UI transport and parser match the integration sources byte for byte.
`/api/household-state` reads one private, bounded `current.json`, checks its file
and directory identity, parses the embedded state and returns those same bytes.
It does not resolve archived parents. The pointer remains a protected control
object. At 00:36:55 UTC the live endpoint returned HTTP 200 with exact current
bytes for state `b3602f9b3398ddd5d18600c493b4019cb390c6f67c2860ca21f4a471ff7d30e0`.
This conclusion does not cover legacy weather endpoints that separately read
emission receipts. The optional server-test attempt did not establish a pass:
after command-path refusal and resource deferral, its bounded Node run exited
250 without test output. Source inspection and live readback are separate proof.

Both selected shared scorers already serialize acquisition through durable score
registration with their existing owner locks:

| Consumer | Existing exclusion |
| --- | --- |
| Calibrated shared energy scorer | `calibrated-energy/outcomes/worker.lock` spans origin selection, original reads, queries, immutable score and index/view writes |
| Calibrated producer/owner | `calibrated-energy/worker.lock` |
| Native shared thermal scorer | Configured `/home/sat/.local/state/thermal-intel/native-input-consumers.lock` spans the selected shared scoring call and its durable index writes |
| Analytics acquisition | Shared `shared-state/publication.lock` lease through database commit/close |
| Shared publisher | Exclusive `shared-state/publication.lock` |

Energy scoring starts at minute `00/5:50` plus up to ten seconds of jitter, and
the selected thermal timer includes minute `01/5:00`. Those operations overlap
normal forecast publication. Adding a long publication-lock reader lease to the
scorers could therefore delay forecasts. That unselected implementation was
withdrawn; its patch remains in the evidence directory. Neither scoring source,
timer nor budget changed. The deployed energy and thermal scheduler sources were
independently hashed and match the audited integration files.

The collector-side `archive_owner_exclusion()` instead acquires the declared
existing owner locks and publication lock in sorted order, without waiting or
creating files. Contention releases every earlier acquisition. Lock identity
checks remain active through caller work, exceptions and normal exit. The
analytics collection-view context accepts these explicit additional owner locks;
omitting them continues to qualify only its original analytics scope.

All 26 owner-exclusion, analytics-view and reader-lease tests passed in 1.61
seconds. The first live attempt correctly refused while the calibrated publisher
held `calibrated-energy/worker.lock`. After that exact invocation terminated, a
read-only run acquired all four locks and captured 583 database references under
a 0.655-second lease. Probes confirmed exclusion at each declared owner lock and
refusal by the exact deployed analytics dry-run reader. No query values, source
epochs, model selections, database rows or archive files were changed.

Evidence: `artifacts/shared-score-reader-audit-20261104.local/` contains selected
source hashes, live UI readback, the withdrawn patch and owner-exclusion log.
The census and exclusion proof are under
`artifacts/shared-analytics-census-20261104.local/capture-20261104T003625Z/`.

The next integration step must let scorer-root inventories use an already-held
owner lease: their current capture functions acquire the same locks themselves.
They must not silently bypass locks or deadlock by reacquiring them. Complete
consumer coverage, lifetimes and collection/recovery remain open; this explicit
lock set does not by itself authorize deletion.
