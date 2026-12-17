# Shared archive object-capacity recovery source

At 2026-11-06 04:24 UTC the selected shared archive contained exactly 16,384
objects and 3,557,651,231 bytes. Its installed byte quota remained 4 GiB, with
737,316,065 bytes remaining and approximately 1.36 TB free on the filesystem.
The actual selected inventory refused reservation for one more object. The
last shared forecast expired at 01:20:15 UTC; repeated scheduled forecast
service failures and the unchanged current state were observed separately.

This recovery source starts from exact selected revision `4c16de3`. It introduces
a separate **32,768 aggregate archive-object ceiling** for serving inventory and
its health report. Existing per-directory, history, graph and retention-planner
bounds remain **16,384**. Default and installed byte quotas, disk reserve,
admission, model and equipment authority remain unchanged. No originals are
deleted or relabelled. Complete dependency-aware retention remains required.

The first prototype changed the shared bound and incorrectly widened the local
planner. Two existing partition tests caught that error. The final source keeps
the original shared bound and changes only aggregate inventory/monitoring imports.
An initial test collection failure lacked the existing weather fixture path;
the next run also exposed group-writable files created in this isolated checkout.
Those failures remain. Only this new checkout's group/other write bits were
removed; file bytes and executable bits were preserved.

The corrected affected scope passes **146 checks** in 48.23 seconds, including
real disposable publication and confirmation above the old aggregate ceiling,
refusal before pointer exposure at the new ceiling, original local-planner
refusals, catalog, ownership, retention, weather custody and monitoring.
The earlier 45-check prototype result is not qualification of the final source.

An actual candidate benchmark uses 32,768 disposable metadata entries spread
across two directories, preserving the original per-directory bound. It checks
aggregate reserve/overflow refusal and the original directory refusal. This
qualifies inventory metadata cost only, not arbitrary model or complete catalog
workloads. The earlier global-bound prototype benchmark remains distinct.

Evidence is retained under
`artifacts/shared-observation-capacity-20261105.local/`, including the dated
production read-only census/refusal, service observations, both benchmark
versions, original failures and terminal JUnit reports. Source qualification
does not install this recovery, restore weather, select a collector, authorize
new observation cadence or close the full shared-state plan. Immutable staging,
exact component profile binding, paired owner/native activation and genuine
subsequent forecast/browser verification remain required.
