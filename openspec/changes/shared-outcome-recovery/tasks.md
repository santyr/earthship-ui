# Tasks

- [x] Isolate only queue/monitor changes and regression tests on selected f69918b; preserve original selected scoring source bytes.
- [x] Pass 22 queue/monitor checks under unchanged 256–512 MiB, 24-task, 120-second admission.
- [x] Verify two bounded private production-snapshot recovery passes: 64 unknown originals, 44 declared and 20 undeclared, zero invalid, 27.94 seconds total; existing score bytes, exact original score replay and score scope preserved. No operational writes or label requests.
- [ ] Package and select the existing outcome owner through idle/timer/lock guards; preserve previous source for reversal and all resource/timer settings.
- [ ] Observe natural aggregate identity/completion clocks, unknown-original discovery, allocation and immutable score continuity; complete remaining full shared-state gates separately.

- [x] Observe natural 04:52:06–04:53:14 run: success; 32 unknown receipts recovered/validated, 37 total observations including three shared, four total shared scores, original score scope unchanged.
- [x] Detect outer summary compaction dropping completion metadata and preserving a nonmatching full-report hash. Retain the failing original rather than claiming full report acceptance.
- [x] Give compact production summary its own checksum and retain the source aggregate checksum separately; preserve completion/assessment clocks. Pass 37 monitor checks plus 20 subtests under unchanged outcome limits.
- [ ] Select the compact-summary fix and verify the next natural report; dependent retention and full shared-state completion remain open.
