# Shared archive byte capacity recovery

At 2026-11-07 01:40 UTC the selected forecast cycle repeatedly refuses at
household/weather_originals.py:217 because retaining the next immutable weather
input would exceed the 4 GiB byte quota. The current state was published at
2026-11-06T15:56:06.055812Z and its selected forecast expired at 16:10:15Z.
Both the selected UI and a separately staged production presentation server
read the same state. No current forecast can be claimed from an HTTP 200 alone.

The filesystem has about 1.3 TiB available. A metadata inventory shows about
2.79 GB of retained weather blobs, 983 MB of state objects, 366 MB of weather
originals, 137 MB of weather emissions, plus bounded advice/emission metadata.
Original bytes are preserved. This is byte-capacity exhaustion, separate from
the previously repaired aggregate object limit and current RAM headroom.

The isolated source candidate starts from the exact selected native revision
c03a180e2af6d0843eb8859f013d60ae9844abb8. Only the MAX_ARCHIVE_BYTES constant in
household/state_storage.py changes in production: 4 GiB to 8 GiB. Existing
publication defaults remain 16 MiB. Aggregate object capacity stays 32768;
per-directory, graph and planner bounds stay 16384. No selected model, kernel,
receipt, source clock, history or equipment authority is changed. This source
capability alone does not change the installed operational quota.

Tests retain the old 4-GiB behavior and add explicit 4-GiB-plus-one and 8-GiB
acceptance, with greater-than-8-GiB, float and boolean refusal. Common-capture
configuration and energy-without-thermal preparation cover the enlarged explicit
budget. Existing publication/confirmation, archive, lineage, ownership and
retention regressions remain required. Initial collection failed because the
pinned analytics import path was absent; that attempt is retained. The corrected source run passes 178 cases in 105.32 seconds, including the
original 146-case archive regression scope and common-capture/forecast
preparation coverage. Evidence: SOURCE_TESTS_R2.log and SOURCE_TESTS_R2.xml.
Immutable-namespace qualification remains required before activation.

A same-model immutable native family, runtime-only component profile and common
capture quota update must be qualified before selection. Preserve native/writer
pairing, the original model/receipts/weather/conditioning selections, all resource
admission and activation exclusions, timer restoration and exact rollback.
Increasing a JSON quota beyond the current source ceiling is not a recovery.
No original is to be deleted merely to free space. Operational retention and
all remaining revision-4 tasks still require completion; an 8-GiB bound provides
finite capacity, not a substitute for the planned lifecycle.

No production change has been made by this source preparation. The original
source and installation, UI source, private configuration and immutable releases
remain intact. Recovery evidence is under
artifacts/shared-byte-capacity-recovery-20261106.local in this isolated worktree;
production-presentation staging evidence remains in shared-state-completion-
20261106. Actual installed/natural publication proof remains pending.
