# Household forecast schedule maintenance

The HOME scorer indexes up to 512 active hourly issues. Completed issues can move to immutable archive pages while the original reports and dependencies stay in place. The timer checks every 3 hours and 7 minutes after the previous run exits. This interval varies the start relative to five-minute forecast jobs. At 448 entries the schedule still has 64 slots for incoming and rediscovered issues. The owner accepts one batch of 64 fully assessed issues per run. The owner requires the final 72-hour target, its five-minute maturity delay and all required source packets.

## Installed dependencies

This wrapper requires the separately verified HOME v2 archive owner and its private deployment binding. Do not install it on a v1 reader. The package path is in the service file. Its checksum list covers the wrapper, selected scorer path and interpreter, binding, package verifier, archive planner, read-only reservation rehearsal, readiness checks, forward operation and post-write replay verifier. Keep the original HOME package and all previous attempts private. A change to the installed scorer or command requires fresh qualification before applying another batch.

The systemd user service runs in earthship-work.slice with one CPU, low scheduling priority, idle I/O, 512 MiB RAM, zero worker swap and at most 24 tasks. It defers for host pressure and learner windows. The planning, rehearsal and verification processes have read-only access to the archive. The transaction uses the existing owner locks, original checks, capacity reservation and quiet deadline. It writes only archive pages, schedule state and local evidence. It does not train, acquire observations, promote a model or control equipment.

## Operation and recovery

Check the installed definitions and recent transaction outcome with

    systemctl --user status household-schedule-maintenance.timer
    journalctl --user -u household-schedule-maintenance.service -n 30
    ls -lt ~/.local/state/household-schedule-maintenance

For a read-only rehearsal use the installed service command without --apply under the same resource limits. It still writes private rehearsal evidence. Verify the current scorer selection and the two boundary report IDs before treating any archive operation as complete. Check the next ordinary scoring result and confirm the openHAB and Earthship projections share a fresh bundle.

The pending marker stays in place until the wrapper matches the two replayed
origins and report IDs, in order, to the first and last entries of the
committed forward intent. The initial rehearsal can have a different active
count if another forecast arrives while the owner waits. Compare the replay
with `plan-attempt-1/forward-intent.json` in the attempt directory and verify
the expected owner, membership, zero replay writes and zero observation
queries. A mismatch can occur after the archive transaction has committed.
Preserve the marker and investigate the existing transaction before retrying.

Disable future invocations with

    systemctl --user disable --now household-schedule-maintenance.timer

Let any running transaction finish. The pending file identifies an unresolved attempt. Never clear it merely to retry. Compare the retained forward intent, index before and after, archive membership and terminal result. If committed, verify both retained reports and reconcile the pending marker before resuming. An inverse must use the original owner's return operation, verify the same scorer and all references, reserve capacity for 64 restored entries and retain intervening scores. Never copy a saved index over the current one.

New attempts live under `attempts-YYYY-MM-DD/batch-*` by UTC start date. Older
top-level `batch-*` directories remain valid. Keep both layouts in place because
the retained evidence records absolute paths. The lock and pending marker stay
at the state root across midnight and wrapper changes. Starting an attempt
requires at least 1 GiB of free disk. The number of retained directories no
longer affects admission. The scorer still limits active origins to 512.

## Reading and reproducing the schedule

The scheduler reads both the original v1 active index and v2 indexes with archived pages. Use `household.multiday_schedule.audit_schedule_capacity(owner_store)` for a read-only count of **active** issues. To count archived issues, also open each selected page by its shard and digest. A successful index read alone says nothing about the availability of individual reports or the original inputs.

When the original forecast receipts have been packed, pass both `--multiday-receipt-selection` and `--multiday-receipt-selection-sha256` to the shared scorer with `--shared-state-store` and `--multiday-candidates`. Use the pair bound to the selected writer and scorer. A missing loose receipt does not establish data loss. Verify the selected pack and the marker, then replay the original forecast with its own source package. Never regenerate the historical prediction with a newer model.

A busy shared scorer can reuse already observed packets for the exact target time. A missing packet leaves that target pending. Discovery considers the writer’s hourly offer and continues the cursor scan within the four-marker budget. A second retained score requires at least 28 seconds remaining and cannot issue source queries. Archive maintenance and scoring share the outcomes lock. A busy lock defers optional candidate scoring while preserving the primary result.

A runtime rollback after the first rollover requires a v2-capable scorer and the matching receipt selection. Switching back to a reader that only understands v1 would strand the archived references. Retain the previous qualified runtime until the replacement has passed replay against the selected archive.

## Read-only retention check

Use the selected scorer’s interpreter, companion imports and owner directory. Keep the output private because the report contains original paths. First run the capacity check and record its `index_sha256`. The second command must read the same checkpoint. Supply the receipt selection and its digest from the paired release. Omit both selection arguments only for a loose-only archive.

```sh
umask 077
"$python" -B openhab/scripts/household_state_audit.py \
    --candidate-schedule-store "$owner"
"$python" -B openhab/scripts/household_state_audit.py \
    --candidate-schedule-store "$owner" \
    --candidate-schedule-index-sha256 "$index_sha256" \
    --candidate-schedule-receipt-selection "$selection" \
    --candidate-schedule-receipt-selection-sha256 "$selection_sha256" \
    --retention-seconds 180
```

The pinned check defaults to 150 seconds. The example allows the maximum 180 seconds. The capacity check reads only the index.

The check includes the active index, selected archive pages, original markers, packed or loose receipts, retained reports and their source packages. Compare the resolved count with active plus archived membership. Every object must be retained and the collection candidate list must be empty. If the scorer changes the checkpoint during traversal, discard that attempt and start again with a new pin between runs. Never stop publication to hold the index still.

This inspection covers scheduled issues. The candidate namespace can also contain unsampled markers. The separate `bind_candidate_namespace` reader accepts the same selection as a dictionary with `path` and `sha256`. Neither result authorizes deletion, changes equipment, or measures numerical forecast quality.

## Inventory beyond the hourly sample

Use `--candidate-inventory-store "$owner"` instead of the schedule store, index pin and deadline options above. Keep both receipt selection arguments for a packed archive. Set `EARTHSHIP_CALIBRATED_ARCHIVE_POLICY` to the policy selected by the current scorer. Use a private, read-only run with a 20-minute deadline. The command does not lock or pause publication.

The inventory freezes the original marker names and file signatures during a stable directory scan. It verifies original bytes in small batches and passes the dependency graph to the partitioned retention planner. A page covers at most 1,024 markers. Shared source packages count once. A changed or missing original invalidates the result. The compact report separates later arrivals from the initial population. If `namespace_unchanged` is false, rely only on the frozen population. Later markers require their own inspection. This report covers forecast inputs, while the separate schedule check covers outcome reports and archived score references.

Run `"$python" -B openhab/scripts/household_state_audit.py --unmarked-receipt-store "$owner"` separately under the same archive policy. This bounded check inventories receipt files with no corresponding original marker and preserves the source packages under unknown lifecycle. It needs a stable directory during the check. A manifest match identifies possible replay inputs. It cannot establish when a forecast became available. Never infer a publication time from the receipt file, generate a missing marker retroactively or enroll an unmarked issue in scoring. Source packages also appear in other inventories, so do not add these byte totals together.

## Checking for missed hourly enrollment

A successful score or a count below 512 does not establish coverage of earlier
hours. Run the following private check between scoring passes with the selected
scorer’s scripts and companion modules on PYTHONPATH. Use the same archive
policy as that scorer, an offline read-only mount and the existing job launcher.
Supply offset timestamps for a closed historical interval.

```sh
umask 077
"$python" -B scripts/audit_multiday_coverage.py "$owner" "$start" "$end" \
  --selection "$selection" --selection-sha256 "$selection_sha256"
```

The window includes the start and excludes the end by original availability.
It covers at most 48 hours and 1,024 in-window markers. Split dense windows.
The scan checks its 120-second deadline between entries. The launcher provides
the hard stop. Discard failed runs and retry a changing checkpoint during a
quiet interval. Omit both selection arguments only for loose receipts.

Each eligible issue retains its original UTC origin and marker digest. Compare
those pairs on successive runs. An unscheduled issue passed the scorer's own
enrollment check in memory. Active and archived issues are already enrolled.
A report may cover only some horizons. Absence from the report can also mean
an original became available outside the interval or failed hourly eligibility.
Do not infer a household forecast outage from this check.

Add `--cursor-progress` for the v2 report. Each unscheduled issue includes
a one-based `cursor_distance` in sorted marker names from the next ordinary
scan, including ineligible names and wrapping around the directory. A
distance of one is the next name. The report also counts active slots free.
A marker arriving or disappearing can change distances. The cursor can
pause during a full index or busy scoring period, and a fresh offer or
priority hint can be discovered out of order. Distances are not ETAs.
Omit this flag to retain the original v1 output.

When the index is full, verify the maintenance timer and its latest result.
After capacity returns, the existing scorer can rediscover retained markers in
cursor order. The audit never advances that cursor, queues work, changes a
frozen comparison or supplies a missing observation.

### Prioritize verified missed hourly issues

A full pass through 10,766 marker names takes at least 2,692 successful
discovery calls at four names each. At five-minute intervals that is over
nine days. Writer offers can use one of those slots. This matters when a
previously full index can accept work again.

An optional selection can prioritize one missing hourly issue on each call.
Run the same read-only coverage audit above with `--discovery-priority`.
Keep its single-line output private. It contains a digest of the selected
archive and at most 64 pairs of receipt IDs and marker digests, ordered by
origin. An empty line means there are no omissions in the interval. Split
a larger window and reassess between selections. Record the original audit
and report separately from later enrollment.

Only use this with a qualified scorer release that supports
`EARTHSHIP_MULTIDAY_PRIORITY`. Supply that line as the value in the
private scorer environment through the paired release procedure. Verify
that the actual worker receives it. Never set the value on the writer.
The audit does not install it. Omit it for ordinary discovery.

The fresh offer goes first, then one priority check, then the ordinary
cursor. They share four marker checks and the original active capacity.
The priority slot does not jump the cursor. The candidate must pass the
same original receipt, pack, freshness-at-issue and hourly eligibility
checks. A different marker digest cannot qualify through the hint.
Malformed selections and changed archive digests disable priority.
The priority choice rotates among remaining hints every four positions
of the ordinary cursor. This allows another hint to qualify when an earlier
digest no longer matches. No second cursor is persisted. Ordinary discovery
still applies its own checks independently. Reaudit if progress stops. Check report maturity and
measurement availability separately after enrollment.

Clear the private setting through the same release procedure after the
omissions are resolved, on archive rotation or to withdraw the selection.
Keep all subsequent index advances and original reports. Never restore an
old schedule or retrofit the late discoveries into a frozen evaluation.

Before a scorer rotation, check consumers pinned to the current command
as well as the maintenance package. The HOME winter comparison scheduled
through January 22, 2027 verifies the exact scorer argument vector. A new
release path changes that vector. Preserve the pinned scorer during the
trial. Once the trial has finished, repeat the coverage audit before
considering any priority selection. Ordinary discovery may already have
resolved the gap.

### HOME discovery rehearsal on December 20, 2026

For the 33 hours beginning December 19 at 06:00 UTC, the late evening
audit found 30 eligible originals, two enrolled with reports and 28
unscheduled. The index had 108 free places. The pending markers were
571 to 9,846 names ahead among 10,827 names. This measures discovery
of secondary 72-hour candidates only.

Independent in-memory copies of the same 404-origin index gave these
results with the candidate code and original receipt checks. The rehearsal
sorted hints by receipt ID to exercise a different order from the audit,
which sorts by origin.

| Discovery mode | Calls | Marker checks | Pending originals reached |
| --- | ---: | ---: | ---: |
| Ordinary | 36 | 144 | 0 |
| Priority | 28 | 112 | 28 |
| First priority digest deliberately incorrect | 34 | 136 | 27 |

The mismatched hint never enrolled its candidate in this rehearsal.
Each call used at most four checks. No score was computed, no live index
was updated and no priority setting was installed. Keep the prospective
winter trial on its pinned scorer. Recheck the original cohort, archive
digest and available capacity before considering a future selection.

## Managed trigger pauses

A user manager reload can fire the archive timer while the eight forecast
triggers are paused. Install the optional 50-managed-window.conf.in drop-in
with @RELEASE@ replaced by the durable release directory containing an
unchanged scripts/maintenance_window.py. Verify that path before reloading.
The condition runs before both the schedule owner and history post command.
With the learner timer active, both retain their normal checks and budgets.

A clean skip requires all eight triggers loaded and inactive, a live HOME
job with the managed recovery command, and an existing evidence directory
without a pending transaction. Inspect a missing or failed learner timer,
a partial hold with the learner down, a pending transaction or a manager
query error as a failure. The condition never starts or stops timers.
It only samples admission. A later change to the clock is still checked
by the owners. After resumption check the next maintenance result and
the timer deadline. A skip does not prove rollover.

To withdraw, verify the installed drop-in matches the rendered release,
move only that file outside the unit directory during an idle window,
reload the user manager and check the next run. Retain both maintenance
packages, all archive evidence and the existing timer.

## Check shared outcome coverage after an interruption

Use the audit from a qualified checkout with the existing analytics import
path and Python environment. Run in a read-only scope with a private output
directory. The window starts at the first **issuance** hour. Include the
preceding 24 hours to find long-lead targets due during an outage. For example,
this selects 30 elapsed hours starting at noon in Denver on December 25.

```sh
umask 077
"$python" -BP openhab/scripts/household_state_audit.py \
  --shared-score-owner "$owner" --score-continuity-store "$shared" \
  --score-hour-start 2026-12-25T12:00:00-07:00 --score-hours 30
```

The shared store must match the selected score index. Choose 1 to 48 hours
within the retained week. The audit validates the immutable score digest,
origin, cohort and outcome arithmetic with the schedule reader. It checks the
index again before returning. Discard a failed attempt and retry between
writes. The 30-second deadline and 64 KiB output bound apply to one check.

Compare each target's `due_at` with the interruption interval. A target
matures five minutes after its endpoint. `not_indexed` means there is no
selected sample in that UTC hour. `awaiting_assessment` means an assessment
covering a mature target is still missing. Load and battery coverage can
differ. The assessment clock belongs to the retained score version and can
change as later horizons mature. It cannot prove when a particular target
was first scored. The audit neither acquires readings nor changes retries.

On December 26 the ordinary scorer failed 37 times between the successful
12:02 and 15:11 MST runs. At 17:16 MST, all 16 shared targets due in that
interval had both load and battery scores. There were four at each of 1, 6,
12 and 24 hours. This check concerns retained coverage. It cannot establish
the predictive accuracy of those forecasts.

### Keep reader releases coordinated

The December 26 change exposed two additional dependencies on the scorer's
exact argument vector. Preserve both signed trees and the original protocol.
Verify the owner, policy, receipt selection, archive implementation and
command before each change. Check the effective selection in both the
scheduled maintenance package and the prospective comparison controller.
A successful scoring run alone leaves those dependencies untested.

The reviewed collector requires the exact replacement command, resolves
both changed path arguments back to the frozen command and checks its
original digest too. Trial jobs still import the original scorer. For
native-grid receipts, the offline adapter verifies the full trajectory and
the native summaries against the recorded PV, storage and load inputs before
using the original hourly checks. It leaves the hourly levels, acquisition
rules, trial dates, formula and selected issues unchanged. A rehearsal
matched all six pre-existing issue bindings. No prospective result was
calculated. The scheduled maintenance package changes only the selected
scorer path, command digest and associated manifest. Keep the optional
discovery priority unset throughout the comparison.

### Check the history worker on every publisher change

The same timer also runs a separate history worker. A below-threshold
schedule result can coexist with a failed history check. Inspect the child
scope and the parent service. On December 26 the history worker rejected
the predecessor publisher binding when the active ledger reached its
rollover threshold. Updating just the code revision, source directory and
manifest still failed the paired writer check. Resolve the common capture
reference from the selected family's manifest and verify the profile bytes
and digest too. Compare all settings with the previous binding. In this
case only the profile path and digest changed.

Rehearse the versioned package without `--apply` through its existing
isolated launcher. Require the selected publisher, fresh confirmed
checkpoint, spare ledger, membership proof and predecessor to agree.
Check the response for a decision even on exit zero, since a busy window
can defer the worker. Preserve the journal and prior ledgers. After a
switch, verify the selected head, resolution of the previous checkpoint
and a new confirmed publication. Prepare a separate capacity review before
the last segment fills. Reusing a consumed spare or reverting the catalog
head can lose observations.
