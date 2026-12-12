# HOME thermal and PV capacity, December 12, 2026

Times are UTC. See also [source rollover](SOURCE_ROLLOVER_20261212.md).

## PV scorer

At 13:55 and 14:55 the scope reached 767.9 MiB against a 768 MiB
allocation. The scorer reported a publication memory counter refusal.
Only the PV scorer allocation changed to 1,024 MiB minimum and preferred.
Its original schedule, shared admission, 6 GiB pool and 3 GiB host
reserve remained in effect. No host OOM conclusion follows.

The natural 15:55 run published the 14:00 score with three eligible
bins. The SQLite selection, retained score and published result agreed.
Peak usage was 681.6 MiB with no maximum counter increment. The two
missing score hours remain unfilled. An original energy file exists
for 13:00, but none was found for 12:00. A historical assessment would
need its real assessment time separate from the historical target.
Replaying a historical clock into production would falsify that record.

The selected reader counted 28,861 combined confirmation markers
against 32,768 at 15:57. The previous day's 693 additions would leave
roughly 5.6 days at that rate. The paired expansion to 49,152 markers,
49,152 cache rows and 64 MiB for the derived database reserves space
for the corresponding journal within the existing 2 GiB owner budget.
This buys time for incremental discovery. It still has a finite horizon.

The accompanying patch is relative to the deployed packed reader.
It intentionally excludes unrelated changes from the development tree.
The candidate passed 49 tests. The private cache transition rehashed
6,697,318,478 original bytes across 19,722 records, checked the old
epoch and rebound the copy to the new validator. Selection took 13.061
seconds. A separate 24.329 second private replay of the real 14:00
score preserved all fields except the runtime manifest and its derived
score digest. No measurements were requested in replay.

## Thermal capture

The preceding 230 successful early captures took 9.246 seconds at
the median and 9.529 seconds at p95 against a ten-second deadline.
Five prior failures reached that deadline. Serving source
`d1414dd9e8ef` and controller `1fb7bfe95b24` isolate the temperature
scanner. The disk-backed suite passed 350 tests after an earlier
temporary filesystem quota failure. The new runtime reproduced the
unselected 13:00 fit exactly from retained inputs. The stage retains
the original weather selection and all 29 dispatch routes.

The first managed window began at 16:01:32 after the 16:00 forecast.
The daily process entered its wait with less than 195 seconds left.
The outer deadline cancelled it before handoff. Recovery verified
the original selection and restored eight triggers by 16:04:53.
The 16:05 run failed. The second design moves expensive model and
interpreter checks ahead of the pause. It verifies the selected
identity, family hashes, executable and inspection age again under
the learner lock. The daily child retains its original admission and
geometry deadlines. Every historical reservation must still be settled.
The outer verification uses its elapsed deadline instead of refusing
the 513th historical record just because of its ordinal position.

## Installed reader and rollback

After the 16:10 forecast reached all five views and openHAB, the
idle scorer selected release `ab9f3d3fefcb` and its warm derived
cache at 16:11:36. The timer definition was unchanged. Its next
trigger shifted six seconds within its standard 15-second jitter.
No score, archive, broker or device state changed in that handoff.

For reversal, locate the operator-only `rollover/pv-capacity`
directory from the December 12 source handoff evidence. Verify the
detached signature on the packed-reader release manifest and match
the restore script to its evidence digest. Run `python3 -B restore.py`
as the owner while idle, with over three minutes until the next score.
This retains the displaced cache, restores the paired prior cache and
removes only the capacity override. Verify the timer and working
directory. The separate 1,024 MiB allocation remains in effect.
Removing that allowance would reintroduce the observed risk.

The 16:11:32 archive accounting included packed and loose data.
It reported 224,480 of 344,064 objects and 79,373,864,198 of
120,259,084,288 bytes charged. No archive deletion was performed.

## Durable source baseline after the resource repair

The learner was already using the relocated serving tree
`7c08f61d93fb` and controller `d5051c9d00cf`. The idle activation
owner still named its temporary controller twice. After the scheduled
weather publisher finished, the existing guarded exchange replaced
only the working directory and Python import path. The owner retained
its 30 percent CPU quota and stayed inactive. The controller's
live pairing check returned the same serving revision both before
and after installation at 16:48 UTC. No new training or activation
was requested by this repair.

For every subsequent handoff, verify the loaded owner, learner and
writer together. Capture fresh preimages from the disk-backed pair.
The earlier temporary-path unit images are historical evidence only.
If the change needs reversal, use the same approved controller revision
in a verified durable directory. Keep the learner, recovery owner and
selected serving family paired through the protected transaction.
A queued thermal release must recheck the current model cutoff and
observation schedule and use a fresh reservation.

## Scheduled readback

At 16:55:45 the installed scorer published the 15:00 window with
eleven eligible bins. The published score digest `889887166b45`
matched SQLite and the retained score. Both changed runtime files
matched signed release `ab9f3d3fefcb`. The service finished successfully
and the timer stayed active. This covers one scheduled score.

The 16:47 weather publication service completed. The 16:50:15
household issue matched the five forecast presentations, advice and
openHAB, with ten daily entries and a 17:05:15 source deadline.

## Thermal deployment and readback

The 17:00 attempt stopped before launching the learner. The original
family and all eight triggers were restored at 17:02:14. The 17:10
forecast was refused for host memory pressure before the handoff.
The 17:15 issue recovered. The final managed transaction ran after
17:25 publication. It used the normal shared worker to reconstruct
both observation schedules before pausing, rechecked the pinned
schedules and units under lock, and preserved the daily worker's
own verification. The outer lead returned to 210 seconds. Launch
still required 200 seconds and learner qualification required 195.

The managed window ran from 17:26:33 to 17:28:51. The installer
verified the effective family, preserved the preparer timer and
reported no automatic actuation. Selection advanced the training
cutoff from 07:00 to 13:00. Deployment `10530dc455e5` selected
serving source `d1414dd9e8ef` with controller `1fb7bfe95b24`.
All eight triggers and startup readiness were active. The paired
controller check returned the installed source revision. The next
six-hour learner slot remained scheduled for 19:50 UTC.

The first normal 17:30:15 capture took 8.349 seconds early and
2.091 seconds late. The retained emission, openHAB projection,
household state, five views and advice agreed on the issue with
source expiry 17:45:15. The sample of 24 historical handoff objects
had all moved with hashes and inodes retained. This is an initial
operational result. Sustained capture timing, subsequent scheduled
training and predictive performance require separate evidence.

For thermal rollback, verify the current selection against the
December 12 private thermal-durable-r8 completion receipt. If the
selected model has advanced again, qualify a reverse package for
the actual selection first. Use a fresh managed reversal with the
retained native handoff originals, observation schedules, score
history proof, and disk-backed writer, controller and learner
preimages. The preceding deployment was `e36255dc3fd0`. Never
reuse an activation reservation or revert the learner alone.
Verify all triggers, the paired source check, startup readiness,
and a subsequent natural publication. Keep all retained scores.

## North-wall history

A 368-second north-wall outage was present in the station report
but the deployed thermal mass chart connected the surrounding
readings. Server revision `b90f343` adds the missing role to the
station history and chart projections. Four regression cases failed
before the change. All 147 Node checks passed afterward. Replaying
the same retained readings added one break without changing the
other series or the two-minute smoothing rule.

UI manifest `d7ac98da93fb` replaced `d567701f9b16` at 17:31:57.
The two changed server modules were modalHistory.js and
stationModel.js. Browser assets, runtime and inherited environment
matched. The selected 24-hour chart returned 51 readings before the
interruption, one null during it, and 128 readings afterward with
line connection across nulls disabled. The same 17:30:15 household
forecast and advice remained available. An independent live indoor
or outdoor receiver interruption remains unobserved.

To reverse the UI change during an approved window, enter the
private station-mass-20261212 directory. Verify that the active
manifest still matches the selected release and the original
drop-in matches the recorded plan. Run the following command.
Then confirm the prior manifest, forecast clocks and advice.

```sh
candidate/release/bin/node candidate/select-station.mjs "$PWD/checkout" "$PWD/candidate" rollback
```
