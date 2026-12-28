# Managed source recovery capacity

Use this helper only with the managed source transaction that launches a
512 MiB supervisor, a 768 MiB native worker, a 256 MiB activation owner, a
256 MiB family verification slice and a separate 256 MiB cold runtime scope.
The earlier inspection worker exits before the native worker starts. The
family verification slice remains reserved during cold qualification, even
when it has no child.

Pin the helper alongside the recovery journal in the operation binding.
Load the pinned shared resource domain before calling the helper.
Use its `WORKER_MIB` for the managed child reservation and for both the
minimum and preferred allocation of the temporary native worker. Keep
inspection at 512 MiB. Rehearse recovery with a fresh binding whenever
the helper changes. The previous 640 MiB worker reached its limit during
source verification on December 28. Routine forecast budgets are unchanged.

1. Call `check_capacity(pool)` immediately before dispatching the managed
   start. The probe and recovery branches stay independent of this preflight.
2. After the ordinary writer drains, call
   `check_capacity(pool, parent=unit)` with the verified supervisor unit.
   Recheck selection, worker idleness and time remaining before writing the
   pause intent. A refusal here must take the existing score-only recovery
   path. Never condition recovery on a successful preflight.
3. Retain every real admission, pressure check, deadline and automatic
   recovery. A snapshot cannot reserve future capacity. Concurrent work,
   memory growth or pressure may still prevent activation. Never replay a
   completed transaction.

With a 3 GiB reserve, at least 5,120 MiB must be available at the instant
of cold qualification even if no unrelated work is running. Each additional
job counts at its full limit. The shared pool can independently refuse a job.
Retest if any participant or its cap changes.
