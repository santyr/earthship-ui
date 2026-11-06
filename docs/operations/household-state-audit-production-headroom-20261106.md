# Audit admission interference and recovery, November 6

The preparation-custody audit reserved two approximately 1-GiB jobs without
leaving explicit room for production. Recorded audit peaks were much smaller:
the maximum across the first 72 completed batches was 318,013,440 bytes. Shared
pool charges plus those reservations repeatedly denied normal publisher
admission. Passing audit resource checks did not prove production continuity.

The publisher last advanced at 09:31:04 UTC, with weather expiring at 09:45:15.
A live check at 10:13:34 found HTTP 200 with the expired forecast. Approximate
archive usage was 3,887,149,200 bytes, leaving 407,818,096 bytes under the
unchanged 4-GiB quota. The incident was not archive-capacity exhaustion.

`household-calibrated-energy.service` logs show repeated status-75 admission
deferrals with two audit reservations present. Native preparation also deferred
on some issues. Recovery therefore addressed the competing audit work before
continuing unrelated plan implementation.

## Recovery and preserved work

At 10:15:19, stop new dispatch from the owned audit coordinator with SIGSTOP.
Running child jobs were not signalled. They finished normally, preserving 72
qualified batches / 288 preparation proofs. After confirming both child
launchers were terminal, terminate the drained dispatcher. Its exit 143 is
intentional; it is not a successful complete-run report. The full 411-record
index and every completed batch remain unchanged.

No production service, timer, configuration, source selection or resource
limit was changed for recovery. The native timer ran normally at 10:19:18.
The publisher then produced a 10:20:58 root with weather valid through 10:35:15.
Subsequent natural publication at 10:26:04 was verified through the live API,
including canonical state identity and fresh weather through 10:40:15.

## Measured background budget

The resumed controller runs one audit job at a time with a fixed 512-MiB cap,
24 tasks, the original 150-second internal/180-second scope deadlines, and
`--child-minimum-mib 1536` on every admission. This leaves additional room for
the normal preparation and publisher requests. It is not an exclusive lease;
normal pool, host-reserve, pressure, current-commitment and deadline checks
remain authoritative. Apply the same 1,536-MiB headroom requirement to other
background checks during this live work. Defer background work when it cannot
fit; preserve production limits and do not reset counters.

Before each batch, the controller verifies the live state identity and requires
unexpired weather. It stops dispatch if weather becomes stale. It verifies each
completed worker receipt and never repeats a completed range. SIGTERM/SIGUSR1
request a drain after the current job rather than signalling the child.

The bounded resume pilot covers ranges 288–304. All four batches pass with zero
limit events. Natural publication at 10:36:04 advances the weather validity to
10:50:15 while the pilot is running. Publication at 10:41:04 is also fresh,
valid through 10:55:15. This verifies recovery and one production publication
under the revised audit budget; continue monitoring during the remaining run.

## Evidence and remaining requirements

Private incident observations, dispatcher-stop/drain records and the recovery
receipt are under `artifacts/shared-parent-custody-assembly-20261106.local/`.
The resume script and pilot report are under
`artifacts/shared-derived-parent-validator-20261106.local/attempt2/` as
`run-batches-v2.py` and `COORDINATOR_V2_SAFE_PILOT.private.json`.

The full index still contains 411 preparations. At this checkpoint 304 pass;
complete preparation/thermal-result coverage and full assessment remain open.
The collector is disabled. This incident does not qualify general fair
scheduling, complete monitoring, deployment or the full shared-state plan.
