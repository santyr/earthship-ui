# Shared archive capacity and source-root confirmation

At 2026-11-04T16:03:56.973129Z, a read-only observation under the shared
publication lock found 2,147,459,697 bytes in 11,274 quota-accounted objects.
Only 23,951 bytes remained under the installed 2,147,483,648-byte limit;
physical disk free space was about 1.37 TB. This is logical archive exhaustion,
not a full filesystem. The health field `within_quota` means only that the
current total is below the ceiling; it does not establish publication headroom.

The latest recorded numerical publication failed at `state_publication.py`'s
capacity check. The selected root still has the 15:25:15 UTC forecast, which
expired at 15:40:15 UTC. `/api/household-state` returned 200 for the retained
root; `/api/daily-pv-potential` correctly returned 503. The current root lacks
its general publication marker. An OpenHAB projection receipt is present but
does not substitute for whole-root confirmation or a new numerical issue.

Evidence: `artifacts/shared-archive-capacity-20261104.local/OBSERVATION.json`
and byte-pinned `LAST_RESULT.original.json`. The harness did not recover links,
modify archives, publish states, alter services or run models. Its first attempt
failed because the filename `inspect.py` shadowed Python's standard library;
the successful harness is `capture-incident.py`.

## Source correction

The source-only handoff publisher omitted the existing `confirm_publication`
option. It now requests confirmation with the actual owner clock, reserving
marker capacity before pointer replacement through the existing publisher.
Its result reports both whole-root and applicable advice retention status.
Recovery can confirm only the still-selected physical root using the actual
retry time. It never backfills an earlier clock or changes original state bytes.
Marker failure leaves the published root intact and reports
`FAILED_AFTER_PUBLICATION`; numerical failure cannot erase a successful marker.

The affected handoff, preparation, restart and root-confirmation suites passed
76 checks. A subsequently added recovery-clock test passed independently
(one check, eleven deselected). All ran under the existing resource admission
launcher, 256 MiB minimum / 512 MiB preferred, 24 tasks, 90 seconds. Initial
collection attempts lacked the existing Solar_PV and weather fixture import
paths; the final commands supplied both. These are synthetic source checks,
not a production rollout or a recovered forecast publication.

## Recovery boundary

No archive bytes were deleted, relocated or recompressed. No retention limit,
model, schedule, failure counter or runtime release was changed. The catalog's
protected planner assigns unknown lifetimes to all originals and therefore
retains them; filesystem collection/recovery is not implemented. Publication
expiry is not an evidence-retention deadline. The earlier zero-candidate owner
inventory cannot authorize removing current objects.

The standalone daily producer retirement remains pending. Its frozen missing-
cache handler qualification is useful source evidence but cannot establish
healthy current shared forecasts during this incident. S00–S22 and full-plan
completion remain open. Recovery must preserve replay originals and stay within
an explicitly approved storage budget; it must not silently bypass accounting.
