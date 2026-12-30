# HOME shared-state ownership review, December 20, 2026

The [dated inventory](household-state-consumers-20261220.json) carries forward
eight legacy surfaces and their consumer, replacement and reversal records.
The November [retirement registry](household-state-retirement.json) preserves
the original rollout observations. The disabled flags in the December
inventory describe the legacy branches at the recorded baseline. They do
not prove that a service, Item, endpoint or external client is inactive.

## Selection checked December 30 at 14:46 UTC

HOME had moved from publisher `a3b81413` through `e0e8d5f8` to `ad471025`
with controller `ee8c68e5`. At 07:46:47 MST the selected family deployment
was `d0420f5c`. The forecast issuer still used deployment `ef9d4f81`.
The [runtime reconciliation](home-solar-evidence.md) records the distinct
roles of those selections. The authority check matched 658 sources, 22 unit
roles, eleven active triggers and the shared store. Standalone household
observation capture and delivery remained parked. Restarting them would be
an invalid reversal. The selected UI release was `e9442b9c`.

The independent generation 30353 read covered the 07:45:15 issue. The
earlier learner's activation and the sampled read are separate evidence.
The exact interval immediately after its scheduled run was unobserved.
Keep the prior observations below intact.

The MainUI check covered 13 pages, four widgets and 196 expressions with
all referenced widgets resolved. None bound the 36 tracked Item names
directly or via widget parameters. Two pages referenced a forecast bridge
and one referenced a weather bridge. Rule and HTTP consumers still matter.
Keep all eight legacy records and the historical score readers. Recheck the
consumer map after the next selection, before any writer reversal and before
retiring any interface. This review changed no routes, equipment or Items.

## Selection checked December 29 at 12:35 UTC

HOME used publisher `a3b81413` with controller `cc4e4d40`. Both deployment
hashes began with `2812b5fc`. The authority check matched all 658 source
files and the shared store across 22 unit roles. Scheduled training can
advance the selected deployment independently of the forecast issuer.

At generation 29738 the confirmed root, openHAB projection and nine
presentation views agreed on their shared identities. The views carried
17 product references and the two weather views carried six weather
parents each. All ten Denver daily PV totals matched the portions of
500 selected intervals falling inside each day. This checks consistency
for that issue. It does not measure forecast accuracy.

The legacy advice response was expired. Use the shared household-advice
presentation for current advice. In the seven-day reader review, 183
counter samples across 11 invocations showed four loopback GETs to
the legacy advice report between samples and three in initial totals.
Each fell in a different interval with a recorded release check.
No other origin appeared for that report. The GET counters cannot
identify clients behind proxies, cover every restart gap or establish
that a client acted on advice. Preserve the compatibility route.

The active Shades view reported 26 preview slots, zero mappings and
zero manual targets. Revision `831a9f8f` changes movement qualification
and estimate labels in source. Neither the selected publisher nor the
UI release `43d1bb3f` includes that revision. Recheck both independently
before commissioning. No hardware authority follows from this review.

## Selection checked December 26 at 06:03 UTC

HOME selected writer `a7452cf5` and controller `6177c277`. The issuer
and selected deployment both began with `eb16706f`. All 658 source
files and routes across 22 units verified. The inventory pins are dated.
The next scheduled fit can advance the selected deployment independently.

### Publication recovery

Change `1501691b` reserves one private scratch file for the current
pointer. The publisher writes the immutable object first. Only the
publication lock holder can reuse the scratch file. Readers retry once
if the file identity changed during a failed private read. Malformed
content and in-place mutations still fail validation.

Run `openhab/scripts/test_household_state_publication_race.py` with
pytest using the household test environment. A disposable child exits
immediately before or after rename. The parent checks the old or new
pointer, retained objects, lock contention, restart and rejection of
a late candidate. This tests process death on a running host. Sudden
loss of power was outside this experiment.

### Managed release and verification

The switch finished at 23:03 MST on December 25 with eight triggers
restored. Six consecutive five-minute issues from 22:45 through 23:10
had 11 confirmed states with contiguous generations 27896 through
27906. One writer transition occurred. Observation and issue clocks
never regressed and repeated issues retained identical forecast bodies.
Generation 27904 matched five presentation endpoints and all 2,188
bytes of the openHAB Item. Original advice replay crossed the switch.
The provisional model, thermal settings and actuation gates stayed
unchanged.

If recovery is needed, use the managed recovery for an interrupted
operation. After a completed operation, prepare a fresh managed
successor against the then-selected deployment. Revert only the
publication delta to the previous writer `eb1a0af7` behavior, retain
the compatible advice reader and update the PV runtime digest. Check
the selected model, history, trigger ownership and selector preimages.
Repeat cold verification, recovery rehearsal and preflight before
switching. Verify the next ordinary issue and exact Item readback.
Do not rewind the state pointer, remove originals or reuse a completed
operation. The recovery exercises used disposable replicas.

## Selection checked December 26 at 02:01 UTC

The [forecast snapshot check](forecast-snapshot-binding.md) covers the
writer change to `eb1a0af7` and the subsequent evening learner. At the
time of the check the provisional deployment began with `1efc466b`
and its issuer deployment with `dcff7489`. Repeat the route checks
against the current selection before using these historical pins.
The old writer cannot read new advice receipts on its own.

## Selection checked December 25 at 16:28 UTC

The [worker measurements](household-worker-accounting.md) separate parent
service dispatches, worker CPU and per-issue numerical evaluations.

HOME selected writer `bc7222d8` with the provisional thermal fit from the
06:52 MST learner. The selected deployment starts with `20d4cc4a` and the
issuer deployment with `8c1dc8d5`. The two source manifests agreed.
The effective command and trigger check covered 22 units, 11 active links
and two parked links. The [inventory](household-state-consumers-20261220.json)
now records the later pins and previous writer identities. Repeat the ownership
check after every learner handoff because the selected deployment can change.

**Advice recovery requires a compatible reader.** The earlier reader at
`10f731f6` rejected all six new advice records in the retained test.
Keep it for historical replay only. Before a managed recovery, use a fresh
stage against the then-current selection. Replay both generations of
advice, check the controller, probe without switching and verify exclusive
writer selection with the triggers drained. After switching, verify the
restored triggers, ordinary publication, the five views and the openHAB
Item against one confirmed state. Preserve deadlines and existing gates.
The tested alternative that withdraws thermal explanations while keeping
load protection is offline only. It cannot address a problem shared by
both readers.

The UI invocation in the earlier review continued through 15:58 UTC on
December 25. Across 36 hourly snapshots spanning 35 hours it received
69,704 loopback and 77 other presentation GET attempts. All 26 remaining
tracked counters were zero. The first 25 records matched the previously
retained day. Older invocations had compatibility requests, and these
counters cannot identify all clients. Keep all compatibility routes.

## Selection checked December 25 at 02:03 UTC

The December 24 evening check on HOME found writer 10f731f6. The issuer
kept deployment c27e1679 after the scheduled learner selected c117df97.
The inventory now records both deployment hashes. The earlier writer
99b8d5c5 remains available for replay. The controller and rollback checks
covered both sides of the switch. Generation 27192 matched the 2,187-byte
openHAB projection. After training, generation 27230 matched the 2,184-byte
projection and all five forecast views. The thermal model remains provisional.

The active UI invocation recorded 41,924 presentation attempts between 22
snapshots over 21 hours. All other counters stayed constant. The seven-day
query included 120 snapshots across 13 invocations and covered 98.792
process hours between snapshots. It still included 64 state, six daily PV
and two PV performance requests from loopback. Initial totals and unobserved
tails are outside those differences. See the [reader review procedure](household-reader-counts.md).
These counters cannot identify forwarded clients. Keep the compatibility
routes until the consumer, parity and rollback checks are complete.

## Reader review through December 23 at 21:08 UTC

One UI invocation reported 69 consecutive hourly samples from December 21
01:08 UTC through December 23 21:08 UTC. All 28 previously retained records
matched. The additional 41 hourly intervals contained 82,012 loopback and
132 other presentation GET attempts. The other 24 counters stayed constant.

Over all 68 intervals, presentation attempts rose by 136,727 on loopback
and 197 elsewhere. Nine shared-state and two daily PV performance attempts
on loopback occurred within the earlier window. The first snapshot already
included a daily PV potential attempt. The server reducer and an independent
first-to-last count agreed. The observations exclude the first minute of
the process and activity after the last snapshot. They cannot establish
response success, client identity or migration of occasional readers.
Preserve compatibility routes and review the separate Item dependencies
before disabling any writer.

## Selection checked December 24 at 00:28 UTC

On December 23 at 17:23 MST, HOME restored all eight managed triggers
with writer 87847401 and deployment b70c85f7. The old writer finished
before the switch. All eight triggers were paused together for 87.76
seconds. Generation 26620 carried forward the exact forecast from 26619,
including its original expiry. Generation 26621 delivered the next issue
to all five checked presentation routes. The 2,186-byte openHAB Item
matched the server projection exactly. Scheduled scoring succeeded.

The publisher can now record the pressure category, average and limit
at refusal. The switch preserved the model, 37 historical scoring routes
and resource guard. A natural refusal remains to be observed. Preserve
the earlier serving and controller pair for a fresh managed rollback.
The external reader inventory remains incomplete.

### Previous learner diagnostics release, December 22 at 16:03 UTC

HOME selected writer 687b2150 and deployment 86c30de7 at 16:03:05 UTC.
The installer restored eight triggers. The 16:05:15 UTC forecast reached
all five presentation routes. At generation 25851 the 2,142-byte openHAB
Item matched the server projection exactly. The state and advice checks
reached the previous release at generation 25849.

The learner now records a bounded admission_code on ordinary exit 75
deferrals. For owner memory refusals, host_budget, pool_budget and
host_and_pool_budget describe the limits crossed at the original check.
A collection_deferred result identifies the worker stage only. Preserve
the original reason and retry behavior. A later memory reading cannot
establish which limit stopped an earlier run.

The shared budget source belongs to the weather runtime fingerprint.
Keep it pinned for this release. Rollback requires a fresh managed
transition using the earlier serving and controller pair, the then-current
model and full scoring history. Check both controller paths, exact live
definitions, recovery rehearsal and the weather and PV bindings before
switching. Recheck delivery and the frozen scorer afterward.

### Previous geometry release

The geometry admission release selected writer b9185eb4 and deployment
af1ee7d3 at 10:18:02 UTC. The managed installer restored eight triggers.
The next issue at 10:20:15 UTC reached all five checked presentation
routes. At generation 25714 the 2,141-byte openHAB Item matched the
server projection exactly. Both the state and advice replay checks
reached generation 25712 from the prior release.

### Checking the selected release

The dated inventory records the full release pins. Use the literal writer
identifier from the installed manifest, even across a Git history rewrite.

    inventory=docs/operations/household-state-consumers-20261220.json
    python3 -IB scripts/check_household_authority.py \
      --check-routes-at-revision "$(jq -er .selected_writer_revision "$inventory")" \
      --check-deployment-sha256 "$(jq -er .selected_deployment_sha256 "$inventory")" \
      --check-issuer-deployment-sha256 "$(jq -er .issuer_deployment_sha256 "$inventory")"

The December 25 UTC check found one configured issuer in 22 named
services. Eleven active and two parked trigger links matched. Capture and
issuer agreed on the store and the same 658 source files verified.
This checks configuration and file identity. Delivery still requires an
independent comparison of the confirmed archive and the openHAB projection.

### After scheduled training

A scheduled fit can advance the model stage while the issuer remains on
its original deployment. If the activation receipt independently confirms
that split, set MODEL_SHA256 from that verified receipt and check both
pins. This example applies while the issuer still uses the recorded release.

    inventory=docs/operations/household-state-consumers-20261220.json
    python3 -IB scripts/check_household_authority.py \
      --check-routes-at-revision "$(jq -er .selected_writer_revision "$inventory")" \
      --check-deployment-sha256 "$MODEL_SHA256" \
      --check-issuer-deployment-sha256 "$(jq -er .issuer_deployment_sha256 "$inventory")"

The two source trees must match. Stop on any mismatch and review the
paired release and activation evidence before changing the inventory.
Keep the issuer and observation triggers in their reviewed roles.

### Prior selection checked December 22 at 05:38 UTC

The receipt repair selected writer 77e237b5 and deployment 3399da3e.
The 08:30:15 UTC issue subsequently used thermal deployment 33bbbeb3
while the issuer remained on 3399da3e. The two releases shared the
same 658 source hashes.

### Reconciled consumer review, December 22 at 09:51 UTC

After thermal activation, the read-only HOME review matched the earlier
rule bodies and the same 36 forecast Item names. The model deployment
was 33bbbeb3 and the issuer remained 3399da3e.

The 28 positions in the 05:37 review include findings from the separate
handler review below. Their source digests and UTF-16 positions form
three disjoint sets.

| Positions | Current finding |
| ---: | --- |
| 8 | Exact handler copies in seven rules. Matching the owner UID, source body and file offset identifies one mirrored Astro context write. Count the underlying writer once. |
| 2 | The standalone table accesses at offsets 3782 and 4277 each select 30 distinct literal names. Neither field overlaps the forecast inventory. |
| 18 | Eleven standalone helper positions and seven night-load and pump positions have local caller evidence only. External callers remain unverified across eight programs. |

This accounts for all 28 positions under ordinary lexical execution.
The 18 open positions are possible entry points, not observed forecast
consumers. Keep the compatibility routes. Rule metadata cannot identify
unseen HTTP clients or prove the absence of externally injected arguments.
Repeat the review on any change to the names, bindings or program digests.

### Consumer review at 05:37 UTC

The registered Item and rule metadata matched the earlier December 21
evening inventory on HOME. The installed night-load owner matches
`openhab/rules/night-load-owner.js`. Its two command loops use fixed
appliance matrices. Its device command selects an own property of a
three-entry appliance table. All three sites are outside the 36 forecast
names. The two installed pump and night-load programs also have seven
helper lookups whose local callers use unrelated Items. Those seven remain
among the 28 unresolved positions because external callers have not been
excluded. Keep the compatibility routes and existing equipment ownership.

## Prior selection checked December 21 at 18:23 UTC

The archive capacity release used writer 49448278593825ccd2f782aa2d2550d85ece1641
and deployment f59793e0c560fd092fea08d2fc72d58e4ba5bee4b5560a8e0a5a218a2073f9cc.

The live check found one issuer among 20 named services, nine active
trigger links and two parked links. Both parked commands, the active
issuer and capture cycle pointed at the same source directory. All 658
manifest files matched. The check compares the trigger inventory and
publisher commands again after reading the files. A discrepancy warrants
checking the paired release and activation evidence. Obtain the expected
digest from that evidence before changing the inventory. Never copy the
effective command into the expected selection to clear a mismatch.

The current UI process supplied 18 cumulative snapshots from December 21
01:08 to 18:08 UTC. Presentation GET attempts increased by 34,356 on
loopback and 40 elsewhere. Shared state received nine loopback attempts.
Two loopback daily PV performance attempts fell in the same hourly
interval as both recorded operator checks. The counters cannot identify
the clients. The other 22 keys showed no increases. One daily PV potential
attempt was already present in the first sample. Keep compatibility routes
available pending consumer and rollback verification.

## Prior selection checked December 21 at 10:02 UTC

The storage projection release selected writer 03402750 with deployment
digest 568b07af.

The production UI supplied nine consecutive v2 counter snapshots for
the same invocation from 01:08 through 09:08 UTC. Across the eight
hours, presentation GET attempts increased by 16,022 on loopback and nine
elsewhere. Shared-state GET attempts increased by nine on loopback.
The other 23 tracked keys had no increments. This window excludes the
first minute and the time after the last snapshot. It cannot establish
reader retirement, request success or activity outside the counted routes.

The same interval crossed 191 confirmed generations (24927–25117), three
producer revisions and 96 distinct bundles. Confirmation times and original
product deadlines showed continuous forecast, storage, household demand,
captured PV, potential PV and remaining-day PV coverage. The previously
observed 02:05:15 UTC issue left a 312.923 second gap for air, mass,
outdoor temperature and solar radiation. Generations 24949 and 24950
reported missing thermal inputs and forcing. The separate weather detail
remained available with its original 02:20:15 deadline. This measures
confirmed product availability. Browser delivery and the correctness of
the model outputs require separate checks.

## Prior selection checked December 21 at 01:38 UTC

The evening check found one configured shared issuer among 20 concrete
services in the named families. Nine shared trigger links were active.
The two optional observation triggers remained parked. To reproduce the
prior revision check use the historical argument below. It should fail
after the projection switch.

    python3 -IB scripts/check_household_authority.py --check-routes-at-revision 9a9b1869394ad5de19e4237c0ec0987fe3c7c875

The check must agree with the approved release. On a mismatch, inspect
the paired deployment before updating this record. The [advice transition](household-recovery-drill-20261220.md)
selected writer 9a9b1869. A separate read checked all 658 files in the
selected source manifest, the deployment digest on the capture command,
and both effective script paths. The route check matched before and after
that read. This evidence covers the configured selection. It does not
establish that every external reader has migrated.

The morning comparison collects evidence under a frozen protocol.
Schedule maintenance archives completed scoring references through the
existing owner. Both timers were active and both packages matched their
manifests. Neither adds a shared forecast issuer. The independently
selected UI and scoring runtimes retain their own rollback requirements.

### Distinguishing capture failures from missing forecast coverage

The dispatcher reported 59 successful publications in 60 five-minute
intervals from December 20 at 20:30 UTC to December 21 at 01:30 UTC
(end excluded). These are worker reports. Check the confirmed state
chain separately before claiming coverage.

For the 01:20 UTC interval, the thermal capture service exited with code
1 at 01:19:32. A transient worker scope recorded a cycle refusal at the
memory pressure check in that same second. No corresponding dispatch
followed. The timing and cycle diagnostic link the events. The scope and
service have separate invocation IDs. The cause of the pressure is unknown.

The original 01:15:15 issue expired at 01:30:15. The next physical state
retained that deadline. The 01:25:15 forecast was confirmed at 01:26:19,
leaving over 235 seconds. The check compared the linked generations,
original bytes against confirmation hashes, bundle IDs and readback flags.
It did not reproduce model execution or observe browser availability.

For another missed interval, inspect the capture service first. A worker
diagnostic can belong to a transient job scope and be absent from the
service journal. Match the scope and timestamp before attributing a
refusal. Compare original deadlines with replacement confirmation times.
Preserve missing issues and the original pressure guards.

## Earlier selection

At 17:24 UTC the effective commands of 19 concrete units in the named
service families showed one configured issuer, household-calibrated-energy.service.
The common capture route and compatibility weather reader were selected.
Nine expected trigger links were enabled. The separate observation capture
and delivery triggers were parked. The following command records the pre-switch check. It should reject the
new revision. Use the dated checks above for later releases.

    python3 -IB scripts/check_household_authority.py --check-routes-at-revision 6d7129a6a73879d04c1645138076cf2d6e9ea239

The revision is checked against the configured command argument. The review
does not rehash installed source bytes or attest every process on HOME.
Check the selected deployment, controller and runtime pair separately before
any switch. No publisher or compatibility path was stopped during the review.

## Item consumers

Two loopback metadata reviews at 17:21 and 17:22 UTC reproduced the December 16
set of 36 forecast Item names and 58 parsed JavaScript bodies. Of 109 indirect
lookups, the earlier review resolved 43 to finite alternatives and excluded
eight by name fragments. Nested functions with only local literal callers
or bounded forwarding accounted for another 12 positions. None of those 12
matched a forecast Item. That leaves 46 outside the automatic classification.

Review of the exact installed AC display, outlet, shade history, shade policy
and numbered sensor files accounted for eight more positions in their local
execution paths. At this stage 38 positions lacked a determination. File-specific
findings expire on source change. Different representations of a handler
can appear in both file and rule metadata. Counts describe positions in
distinct source texts, not independent readers or runtime invocations.

The first pass excluded one DSL segment, one restricted file and clients
outside this inventory. Keep compatibility readers and original archives.
These results do not qualify a retirement or establish rollback readiness.

## Source checks

The pre-delivery check now explicitly refuses a missing or replaced selection
before writing an Item. Withdrawal during readback returns superseded even
if the transport returned the original bytes. Projection tests also check
unchanged expiry and observe calls to the named numerical modules. These
fixtures exercise the source implementation. Production requires the normal
paired release, mutual exclusion and readback verification.

## After the paired switch

At 18:36 UTC the effective command check again found a single configured
forecast issuer among 19 units. Both optional observation triggers remained
parked. The following command records that intermediate revision.

    python3 -IB scripts/check_household_authority.py --check-routes-at-revision 3781994a7714740fd9a3fe9f03b3567d18fd3a3d

Loopback observations at 18:35, 18:36 and 18:37 UTC matched the earlier
36 names, 58 distinct parsed programs and 109 indirect lookup positions.
The observer checked the selection before and after each pass, read only
Item names/types and rule metadata, and parsed local files without executing
their contents. The deployment digest began with 3b64695c. The findings
below apply to direct Item references under the installed entry points.
They do not cover transitive data dependencies or external callers.

| Further review | Positions | Basis |
|---|---:|---|
| South outlet configuration | 5 | Own string fields of a local constant object |
| Original T-Echo reader | 1 | Last seen and four fixed per-field observation clocks |
| Planter fan | 1 | BMS evidence, voltage, communications, telemetry and two solar event times |
| Night load owner | 6 | Request and result constants, override, coupling, fixed load matrices and an own-key validated device map |
| South outlet helpers | 4 | Configuration fields and the two configured pumps selected by the local schedule |

The last four rows are bound to exact program digests, name inventory,
source groups and disjoint unresolved positions by
[the reviewed bindings](../../scripts/check_household_rule_bindings.py).
The five configuration accesses were verified separately in the private
observer. None of these seventeen positions selected a listed forecast Item.
This left 21 indirect JavaScript lookups for the next review. The counts exclude
the following separate checks.

* The DSL body matched a single state read, a 21-case literal string table
  and a direct update. Both identifiers existed in the live registry and
  neither belonged to the forecast set. The observer checked the exact
  body digest before applying the restricted grammar.
* The one file omitted by the unprivileged observer had the exact SHA-256
  of the 1,819-byte supervision rule generated with an empty device policy.
  Its two reachable reads use Earthship_Sensor_View_JSON and
  Earthship_Sensor_Service. No device iteration occurs under that policy.
  The comparison used a checksum only and left permissions unchanged.

Run the offline checks from the repository root with

    PYTHONPATH=. python3 -B scripts/test_check_household_rule_bindings.py

A passing fixture cannot establish current installation. Repeat the private
observer and separately compare the supervision checksum on any change.
The redacted December 20 rule recheck on HOME retains the observations and
verification procedure. Keep compatibility and rollback paths while the
external consumers remain unverified.

## Direct JavaScript lookups after matching handler copies

Read-only observations at 18:43:19 and 18:44:05 UTC reproduced the same
21 remaining positions. The full local accounting is 43 finite alternatives,
eight fragment exclusions, twelve nested helper calls, twenty individually
reviewed positions, five constant fields, eight handler copies and thirteen
standalone helper or table accesses. These are 109 positions across 58
parsed bodies. All now have a finding for their observed local callers.

The only forecast target identified was the existing **Astro context writer**.
The file binds OUTPUT to Astro_Forecast_Context_JSON and posts a new value.
The rule metadata exposes the same function again. Counting the metadata as
another publisher would overstate the number of owners. The early literal
reference counter alone missed this use of a constant.

### Eight positions in seven file handlers

Each registered UID matched the expected rule. Removing the 91 UTF-16 code
unit preamble left a function occurring exactly once at the reviewed offset
in the installed source. Translating each lookup back to its file position
identified the planter fan, shade policy session, mycology outlet, six-outlet
iteration, LoRaWAN view and service reads, Astro output and AC display.
The six-outlet iteration uses the previously reviewed fixed names. The other
seven positions resolved to local constants.

### Thirteen positions in standalone programs

The table uses source digest prefixes for lookup in LOCAL_CALLERS in
[the verification module](../../scripts/check_household_rule_bindings.py).
The review tracked direct calls within each body, including parameter
forwarding, without executing installed code.

| Body | Positions | Local argument sources |
|---|---:|---|
| 13f62105 | 2 | Literal names and the first parameter forwarded by a seven-argument helper |
| 45dcb223 | 3 | Direct literals and the unchanged first argument of the comparison helper |
| c36abcab | 1 | Literal arguments and both names supplied to a paired update |
| d9221c94 | 1 | Direct literals and a single-argument wrapper |
| e905a6fd | 2 | Literal names, constant record fields and iteration over four records populated from those fields |
| e9143220 | 2 | Literal names and fixed prefix plus literal suffix |
| f355f3e0 | 2 | Two own string fields across 30 rows, all 60 names registered |

No reviewed standalone alternative matched a forecast name. Of 20 constant
concatenations checked across the prefix program, 18 matched registered
names. No conclusion about successful operation of the other two follows
from this check.

The public verifier binds these manual findings to the exact forecast set,
source digests and call positions. It rejects absent or repeated segments.
The private HOME rule-flow observation separately verifies the mapped file
positions, registered names and anonymized call relationships. The method
assumes ordinary lexical execution without outside mutation or injected
callers. It does not enumerate external clients, other APIs, dynamic code or
transitive consumers. There is no authorization to retire a compatibility
path from this result.

## Solar_PV analytics consumer verification

At 18:58 UTC the three user timers below were enabled and active. Their
services had finished successfully. The legacy energy-forecast-snapshot
service and timer were absent under those exact names.

| Service | Selected path and role |
|---|---|
| energy-current-forecast-snapshot.service | The November 4 collector selects --shared-state-store. It preserves an identified projection in PostgreSQL. |
| energy-ui-publish.service | The November 1 reader selects --shared-forecasts. It attaches the shared projection to the v6 accounting report and publishes Energy_Analytics_JSON. |
| energy-data-quality.service | The November 1 reader selects --shared-forecasts for its quality assessment. |

The local Solar_PV checkout still contains a Forecast_10Day_JSON acquisition
path. These installed jobs explicitly selected shared mode. The two installed
shared_forecasts modules differ in the collector's database write barrier.
Their analytics projection source matched the current household publisher
byte for byte. Keep the collector barrier and both release identities for
replay. The analytics Item still supplies accounting data to Earthship.
The selected UI prepares the live forecast from shared state, even when the
accounting report is older.

The 18:55:03 UTC openHAB report matched the publisher reader's selected
PostgreSQL projection at that report's generation time. Its exact bytes
matched the analytics presentation's report digest. The presentation and
collector agreed on state, snapshot, forecast bundle, 18:50:15 origin and
19:05:15 expiry. This was one natural read. It does not imply these readers
must always select the same issue across a publication boundary.

### Full day of forecast origins

From December 19 at 18:50:15 UTC through December 20 at 18:50:15 UTC,
excluding the end, the retained chain covered 575 confirmed states including
the boundary observations. The read-only SQL sample included 288 records
with an end buffer. Each projection reproduced byte for byte from its
confirmed original and became unavailable at its original deadline.

Within the day, **all 285 distinct issued origins were captured**. There
were 287 distinct analytics states. Two additional states carried forward
the same bundle and expiry. None were stale at capture or captured before
confirmation. The 90th percentile lag from state publication to database
capture was 52.81 seconds. This measures the collector, not UI latency.

| Scheduled origin in UTC with no new bundle | Observed service outcome |
|---|---|
| December 19 19:20:15 | Thermal forecast service exited 1. |
| December 20 15:25:15 | The energy dispatcher finished successfully. The specific reason no new issue appeared remains unknown. |
| December 20 17:40:15 | The job deferred under host memory pressure and exited 75. |

The snapshot job completed in all three windows. The latter two windows
carried the preceding forecast forward without adding validity. These gaps
were already present upstream of the collector. No backfill was performed.

The private HOME analytics-lineage evidence retains the hashed row
comparison and source chain. The [offline review](../../scripts/review_analytics_lineage.py)
operates on independently verified inputs. It distinguishes missing issues
from missed captures and rejects broken provenance or extended expiry.
Run its fixtures with `python3 -B scripts/test_review_analytics_lineage.py`.
Other clients and independently configured access paths remain outside
this review. No legacy writer was reactivated or retired.

### Checking individual forecast attempts

The checkpoint chain overlaps the confirmed state sample for 284 scheduled
slots from December 19 at 19:10 through December 20 at 18:45 UTC inclusive.
One slot lacked a capture (the thermal service failure). Of 283 captures,
281 reached the prepared checkpoint. Each candidate state and bundle matched
a confirmed publication immediately following the associated physical state.
The check used the confirmed chain because preparation alone precedes commit.

The remaining two reached preparation at 15:25:35 and 17:40:34 UTC on
December 20. Neither has a prepared checkpoint. The preceding forecasts
kept their original deadlines of 15:35:15 and 17:50:15 UTC respectively.
The first worker could exit successfully after publishing physical state
even if it failed to issue a forecast. The overwritten result cannot tell
us which operation failed. Only the second attempt has evidence of pressure.

The source change adds `worker_outcome` to the existing common dispatcher
journal entry. Check the request digest and launcher exit first. For a zero
exit the dispatcher reads the existing 16 KiB result only if it carries
the current attempt identifier. The hourly offer takes priority over the
identifier. A missing, oversized, replaced or unrecognized result leaves
the outcome unknown. A null publication flag also leaves publication
uncertain. Check the confirmed chain before counting an issue. The log
includes only selected statuses, phases, exception types and reason codes.
No additional retry, longer validity, scheduling change or model change
is involved.

The dispatcher, worker, capture storage and monitoring suites passed 139
tests. A separate offline rehearsal passed all 29 dispatcher cases with
HOME's existing launcher arguments. The public fixture originally expected
an admission wait absent from HOME. Only the private test expectation was
adjusted for that difference. This diagnostic requires a paired worker
and dispatcher release. It was not active during the review. Roll back both
modules together through the previous verified release if needed.

## Measuring confirmed forecast coverage

Use `confirmed_coverage(chain, begin=..., end=...)` in
[scripts/review_analytics_lineage.py](../../scripts/review_analytics_lineage.py)
on independently verified state records, in ascending generation order.
Use the same record fields as the analytics lineage review. Include a
confirmation at or before the start and one at or after the end. A
window lasts at most 24 hours and includes at most 700 records.

The measurement uses the most recently confirmed generation. A valid
forecast contributes coverage only until its original deadline or the
next confirmation, whichever comes first. A new physical generation
can carry the same forecast but cannot extend its deadline. A generation
with no forecast or with unavailable status interrupts coverage. Adjacent
gaps are merged. Measure UI receipt and display behavior separately.

The December 17 trace shows why both metrics matter. Two dispatches
exited successfully for the 14:20 and 14:25 UTC slots. Confirmed states
still carried the 14:15:15 forecast. The next two capture jobs failed.
The previous issue expired at 14:30:15 and the replacement confirmation
arrived at 14:41:16.977478, a gap of 661.977478 seconds. The intervening
physical generation explicitly lacked a forecast. Six retained analytics
rows matched their state identities, publication times and forecast origins.
The earlier dispatcher did not retain enough information to diagnose
the first two missing publications from exit status.

In the later 24-hour trace starting December 19 at 18:50:15 UTC, all 575
confirmed states together gave continuous coverage despite three missed
issue slots. The December 21 interval from 01:15 to 01:35 UTC also had
continuous coverage. These are historical measurements across different
releases. They do not establish an improvement caused by a release.

### Partial coverage

For thermal coverage, use a second copy of each verified record. Require
both the forecast and its thermal component to be available. Check that
the two temperature products are present and share the original bundle
deadline before using that deadline. Keep every generation, including
physical updates and those with no thermal projection.

Across 73 consecutive confirmations spanning December 20 at 23:15:15 UTC
through December 21 at 02:16 UTC, the overall forecast stayed covered.
Thermal coverage lapsed for 312.923 seconds. The 02:05:15 issue retained
no thermal inputs and did not run the thermal model. During the nominal
capture cutoff, independent openHAB history replay found no qualifying
north-wall reading. Hallway and outdoor readings qualified. The thermal
API retained the previous curve marked stale, withdrew advice and
recovered with the next issue. The historical replay cannot isolate a
radio, receiver or persistence failure.

The new capture result carries a small `thermal_capture` diagnostic
alongside the acquisition durations. Check `geometry_present`,
`missing_temperature_role` and `inputs_retained` together. The role
identifies the first missing current temperature encountered by the reader.
A null role does not guarantee all receipts remained valid through
retention. An already-captured response has no new acquisition diagnostic.
The worker does not include raw temperature readings in this diagnostic
or alter the intake, forecast, source validity or actuator policy.

This addition requires a paired worker release. The historical incident
predates the diagnostic. Roll back using the prior verified worker pair.

### Geometry admission and partial forecasts

On December 22 at 08:03:05 UTC geometry preparation deferred before
startup. The ten-second full memory pressure average reached 1.26%
against the 1% threshold. The 08:05:15 UTC forecast lacked thermal
products. Weather detail, load, storage and PV stayed available.
The next thermal confirmation arrived 312 seconds after the first partial
confirmation. Check the geometry service journal alongside capture results.
A flat temperature trace alone does not establish sensor failure.

New sealed preparers opt into seven seconds of pre-start admission checks
using the existing launcher. At the regular timer offset there are ten
seconds before the original lock cutoff. The launcher rechecks resource
conditions after each wait and cannot replay a started worker. Late starts
still face the original lock and issue deadlines. Sustained pressure can
therefore still leave a thermal gap.

Deploy with the verified writer and controller pair. Check that only the
geometry command acquires the new wait argument and compare the retained
family against its original bytes before activation. Roll back through
the previous paired selection. Keep the timer, memory thresholds and
equipment ownership unchanged.

### Common forecast capture under memory pressure

Check the service exit, the launcher record, the worker result and the
confirmed forecast separately. An exit of 75 with phase `admission` and
reason `memory_budget` means the launcher could not reserve the minimum
within the remaining host and pool budgets. A cycle refusal with
`memory_psi` comes from a worker that already started. Swap occupancy
alone does not identify either condition.

Two existing waits can absorb brief interruptions on an opted-in release.

* The timer starts 57 seconds before the original issue. Before spawning,
  the existing launcher can wait up to five seconds for admission, releasing
  its lock between attempts. It checks the original RAM reserve, sibling
  commitments and pressure every time. A started job cannot be relaunched.
* During the scheduled pause before temperature history collection, the
  admitted worker can recheck one verified over-limit full memory PSI
  sample at one-second intervals, up to six times. Successful recovery
  adds `standby_pressure_rechecks` to the capture result. It still needs
  the original headroom checks, unchanged OOM and limit counters, and
  verified ownership. Initial admission, missing metadata, other
  refusals, active queries, numerical work and writes get no such wait.

History remains due 25 seconds before issue. The late power phase,
source clocks and issue deadline are unchanged. Persistent pressure or
insufficient time can still cause a missed issue. Retain the failure and
use earlier forecasts only under their original validity rules.

Deploy through the verified publisher and controller pair. Compare the
effective common capture service with the staged family. Only its launcher
gets `--admission-wait-seconds 5`. The existing geometry option remains
seven seconds. Verify the unchanged timer and the confirmed projection.
Roll back through the prior verified pair and its original family, with
only one active writer. Never backfill the missed opportunity as live.

### Checking WeatherNext after a release

Check the ingestion and publication units separately. Record their exit
times and compare a confirmed forecast whose **origin** follows publication
with an earlier issue. A response fetched after publication can still carry
an earlier origin. Match the daily and hourly presentation bundle, weather
identity and original expiry to the confirmed state.

The provider snapshot identifier incorporates the local decision time.
Compare the retained weather detail's source snapshot digest, initialization
and ingestion times to determine whether the underlying input changed.
Use the original weather capsule for offline numerical replay.

On December 22, four issues from 10:20 through 10:50 UTC reproduced their
retained numerical weather results. The 10:47 publisher succeeded. All
four issues used the same upstream snapshot ingested at 08:41 UTC,
despite four distinct provider snapshot identifiers. This verifies those
sampled projections and leaves upstream update frequency unmeasured.

### Optional offline replay timing on HOME

On December 23 a replay overlapped the 08:44:18 forecast start by about
27 seconds. The forecast missed its deadline. The previous issue had
already failed resource verification before the replays began. The state
chain shows 64.44 seconds from expiry to the next confirmed forecast.
These observations establish neither causation nor browser downtime.

The original 08:39:49 MST cycle refusal retained resource_check
`memory_pressure` at household_cycle_resources.py line 139. Preserve
both `resource_check` and `resource_check_site` when reducing these journal
events. The outer `resource_admission` at line 145 alone omits that detail.
The inner check rejects nonfinite or out-of-range memory PSI avg10. It
did not record the value or whether the some or full check failed.
The 08:40:00 sysstat reading of 0.43% for both categories was later.
It cannot reconstruct the triggering measurement. The second refusal
at 08:45:15 identified the original capture deadline. Neither record
establishes exhaustion of a worker memory limit.

For subsequent disposable offline replays, use the project resource launcher
once. From the checkout, with absolute paths to the qualified interpreter,
replay and retained input outside /tmp and /run, use the reviewed budget
for that workload. For the retained weather projection the invocation is

```sh
/usr/bin/python3 -IB scripts/run-household-job.py \
  --minimum-mib 512 --preferred-mib 512 --seconds 60 --tasks 24 -- \
  /usr/bin/python3 -IB "$PWD/scripts/optional_replay_window.py" --seconds 45 -- \
  "$qualified_python" -BP "$replay_script" "$original"
```

After admission the helper checks the work scope and user manager. It
requires idle production workers, verified timer bindings and enough time
for the requested run plus ten seconds before geometry preparation. It
skips the interval from preparation through capture and reserves 15 minutes
before and 110 minutes after learner activation. Exit 75 means deferred.
Review current timers before another attempt. The inner limit is 75 seconds
maximum. Keep the outer scope longer to cover startup and termination.

The child has read-only host mounts, private /tmp and /run and no network.
Record stdout outside the child. This voluntary check cannot reserve time
against an unscheduled activation. Never use it for live jobs, deployments,
writable tasks or nested resource launchers.

### Two-release publication rehearsal, December 23

The previous HOME source b9185eb4 and current serving source 687b2150
passed a two-process store handoff in both directions. Their publication,
storage, projection delivery and projection reader files and the full
forecast fixture had identical hashes. Both used the retained fixture's
original October 31 12:15 UTC expiry.

Run the following child command through the optional replay procedure
above using the qualified interpreter, a private temporary filesystem,
read-only checkouts and no network. The observed run used 384 MiB,
24 tasks, a 45 second scope and 30 seconds inside the replay check.

    "$qualified_python" -IB "$PWD/scripts/rehearse_household_publishers.py" \
      "$previous_checkout" "$serving_checkout" "$analytics_src"

In each direction a second process tried to publish during the first
process's pre-pointer callback. The lock refused the attempt before a
pointer appeared. Once the first commit finished, a stale retry failed
the predecessor check without changing the pointer. The returning
publisher read generation one and committed generation two using the
correct predecessor and unchanged issue. Both implementations read both
generations through in-memory Item transport. Each accepted the projection
one second before expiry and reported it expired at and one second after
the deadline. No actuation permission was present.

The temporary store disappears on exit. The test covers the shared
publication protocol with a synthetic issue. It cannot establish systemd
trigger exclusion, migration of external consumers, compatibility with a
different schema, or deployment of a previous live release. Keep the
managed preflight, paired model verification, trigger checks and actual
OpenHAB readback in the rollback procedure.

### Production evidence for the December 22 forward handoff

A December 23 review matched the original intent, score hold and completion
to one operation binding and the same systemd boot. The journal contained
a successful stop and start for each of the eight managed triggers. Their
common stopped interval ran from 16:01:35.248 to 16:03:05.078 UTC. No job
event for a bound target appeared while its trigger was stopped. The
thermal forecast and calibrated energy issuer each finished their preceding
job before intent and began their next job after completion. Maintenance
and activation jobs were outside this trigger set.

Three consecutive stored states matched the hashes on their root readback
receipts. Times are UTC on December 22.

| Generation | Writer | Confirmed | Forecast origin | Original deadline |
| --- | --- | --- | --- | --- |
| 25849 | b9185eb4 | 16:01:19 | 16:00:15 | 16:15:15 |
| 25850 | 687b2150 | 16:05:33 | 16:00:15 | 16:15:15 |
| 25851 | 687b2150 | 16:06:19 | 16:05:15 | 16:20:15 |

The first state under the new writer retained the entire prior forecast
unchanged. The next committed a distinct bundle. OpenHAB events for the
two forecast origins confirmed the same bundle identities. These receipts
cover the forward production change only. Reverse handoff evidence remains
limited to the isolated store test. This check made no production changes.

### Reading future publisher memory pressure diagnostics

After a writer release containing this change is selected, retain the
optional `memory_psi` object alongside `resource_check` for cycle refusals.
It identifies the first failed category (`some` or `full`), the ten-second
percentage (`avg10_pct`) and the applied threshold (`limit_pct`). A valid
over-limit sample comes from the exact loaded resource preflight at the
failure site. The handler reads only typed fields from that frame and
emits no raw pressure records. Missing context, an unfamiliar guard,
malformed data or a value outside the physical range omits the object.
A missing sample says nothing about pressure after the event.

The shared WeatherNext policy bytes, admission thresholds, refusal status
and retry rules remain unchanged. Requalify this check if the guard's
implementation changes. Installation requires the managed writer release
procedure. Do not edit installed source or change the frozen comparison
scorer to activate this diagnostic.

### Process interruption on both sides of publication

On December 23 at 22:07 MST the isolated publisher rehearsal exercised
both directions between revisions 687b2150 and 87847401. The publication,
storage, contract, delivery and projection reader files matched the selected
release, and both revisions supplied the same synthetic full forecast.
Use the earlier two-checkout rehearsal command with the updated script.
This run used 384 MiB, 24 tasks, a 61-second launcher deadline and a
48-second inner limit in a read-only, network-isolated scope.

The rehearsal copies a committed first generation into two disposable
stores. For the second generation it interrupts a child at each boundary.

- Before replacement the child exits from the publisher checkpoint.
  The other release must still read generation one and publish generation two.
- After replacement the child exits immediately after the real rename,
  before directory synchronization and readback. The other release must
  observe generation two already committed.

In all four cases retrying generation two failed the predecessor check
without changing the pointer. The returning writer committed generation
three. Both readers agreed on its identity and on the original October 31
12:15 UTC deadline. The in-memory openHAB projection remained available
one second before expiry and expired at and after it. No actuation was
authorized. The ordinary contention and stale-writer tests also passed.

This covers abrupt process termination on the tested filesystem. Power
loss before directory synchronization, live systemd reversal and physical
equipment behavior require separate evidence. The rehearsal leaves HOME
services, production stores and openHAB untouched.

### Alarm availability through forecast failure and recovery

The December 23 isolated HTTP rehearsal verified all 232 files of each
UI package against the forward selection record. Both selected 1dd82884
and previous 6fdf9149 passed the following sequence on their packaged Node
binaries. Inputs were two confirmed historical issues and a synthetic
openHAB server on private loopback.

| Forecast input | Six forecast responses | Simulated charge | Critical charge alert |
| --- | --- | ---: | --- |
| First confirmed state | Available | 80% | Absent |
| Malformed JSON | Stale or unavailable | 12% | Present |
| Next confirmed state | Available | 12% | Present |
| Same state after original expiry | Stale or unavailable | 13% | Absent |

The test matched both state and bundle IDs for available forecasts. Each
alert check required the exact fresh synthetic battery receipt digest and
disabled actuation. Both servers closed with zero upstream write attempts.
The test uses a 21-second check window to accommodate the independent
15-second telemetry poll. Earlier checks with an artificial 35-second
clock jump and a 12-second window could end before telemetry refreshed.

Use separate read-only optional replay jobs with private networking and
empty disposable /tmp for each command. Pass an absolute path for each
confirmed state and its issuance marker.

    "$release/bin/node" "$PWD/scripts/rehearse-ui-forecast-outage.mjs" \
      "$release" "$state" "$marker" "$next_state" "$next_marker"

These results cover the HTTP server and simulated telemetry. They do
not demonstrate physical protection, live systemd reversal, browser
behavior on failure, or operation with persisted fallback weather.

### Concurrent state requests

In shared mode one server reader owns the household pointer. Simultaneous
GET requests to `/api/household-state` and presentation consumers share
one in-flight acquisition. Direct responses return the validated original
JSON text so verification of the publisher's digest works even for
numbers with trailing decimal zeros. The next direct request performs a
new read, including file metadata and byte checks, even when the short
presentation cache has a prior result. Watcher notifications invalidate
that cache. Replacement during a read schedules one follow-up for later
callers. Each projection still evaluates the original source deadlines.

Exercise replacement, closure and failed reads using
`node --test tests/shared-state-original.test.mjs tests/shared-forecast-notify.test.mjs`.
These checks run against disposable files and injected clocks. On a release
compare the returned bytes with the confirmed state object and marker
and verify availability and lineage in the presentation scopes.

### Rendering during forecast outages

To rehearse silent publisher expiry, append `--publisher-stopped --check-advice`
to the same isolated command. Select a second confirmed issue after the
first forecast expires, leaving at least two minutes of simulated time
between expiry and recovery. This mode keeps the first file intact and
advances only the test clocks and synthetic telemetry. It checks the
critical alert at 13%, 12%, 10% and back at 13%, then restores a new
issue at 12% without reloading Home. The accuracy panel may still serve
independent history after expiry. In that case all six forecast rows
must be unavailable with no points or product references. Never send
these readings to live openHAB or pause the household publisher for this test.

For a cold start use `--publisher-absent --check-advice` in its own
isolated run with the same two originals. The first original supplies a
test clock only. No state file is installed at startup. The mock battery
starts at the 12% alarm threshold. Home must show no day cards, continue
to report the four measured charge transitions above, and recover on the
second issue without a navigation. Check that the alert remains active
when the second issue appears at 12%. These checks exercise the released
software with simulated readings. They cannot establish that a real BMS
alarm occurred or that an equipment protection operated.

The separate Chromium runs at revision 9b196f75 exercised the Home screen
on both packages with the same historical issues and synthetic battery.
Each displayed ten daily cards throughout. Malformed input and expiry
both showed the server's stale label. The next confirmed issue cleared
that label. The 12% critical battery alert appeared during the malformed
stage and remained through recovery. It cleared at 13%. Neither upstream
received a write attempt.

For browser coverage append `--browser` to the command above. Install
the project Playwright dependency and point PLAYWRIGHT_BROWSERS_PATH at
the existing Chromium cache before entering the private environment.
The rehearsal uses a disposable HOME. Keep the network private and run
one package at a time. The browser and server use a simulated issue clock.

A second run on each package interrupted the single presentation stream
after forecast recovery at 12% charge. On disconnect the Home screen
withdrew the cards and displayed both unavailable messages. Exactly one
replacement stream restored the ten cards and critical alert in the
same document. Each browser check matched all card dates and accessible
labels to the daily response. The expired issue again showed ten
stale cards with the critical alert cleared. No upstream writes occurred.
This simulates an abrupt connection close. A silent network stall and a
live service reversal remain separate cases.

### Silent presentation stream

Pass `--silent-stream` in place of `--browser` for a separate run.
Allow time for the real 45-second browser watchdog and five-second retry.
This mode withholds every subsequent write on one open event response
after the initial render. During that silence the isolated server advances
to the second confirmed forecast and a simulated critical battery reading.
The test requires visible withdrawal before any replacement request.

On December 23 at 22:57 MST, selected package 1dd82884 withheld 99 writes.
Chromium displayed both unavailable messages after 44,994 ms. One new
stream in the same document restored ten cards matching the second
response and the 12% critical alert. All six HTTP scopes matched the new
issue. No upstream writes occurred. This result covers the selected
package under simulated silence on loopback.

### Forecast delivery and intermediate snapshots on December 23

In writer 87847401, source_handoff_worker finishes processing the intake
before attempting openHAB delivery. A newer physical snapshot can retain
the previous issue while the owner prepares the next forecast. The
delivery step reads the selected state, checks it again before updating
the observational Item, verifies exact readback and checks for supersession.
A single intake can therefore commit more than one state before delivery.

Between 17:30 and 23:07 MST, 68 forecast publication records each had
a distinct bundle and a confirmed openHAB readback for the corresponding
state. Matching the emission marker's confirmed_at to the delivery
checked_at yielded 5.312 to 5.454 seconds, with a median of 5.364 seconds.
This includes projection work and verification. It does not measure
network latency or the time to deliver every intermediate snapshot.

During five consecutive sweeps starting at 23:06:18.935 MST, seven UI
views exposed generation 26756 and the Item still carried 26755. Both
referenced the same unexpired forecast. Offline reconstruction from the
confirmed objects matched the retained Item on charge minimum and time,
product, scenario, original deadlines and advice content. The advisory
identity and evaluation time differed. All eight reads agreed on generation
26757 in the next two sweeps beginning at 23:06:24.003 MST.

Use one complete validated projection for a decision. If comparing surfaces,
check state identity as well as bundle identity and repeat the entire read
on disagreement. Do not combine fields from different generations or extend
the original expiry. The sanity check reads the single projection. These
sequential observations cannot establish simultaneous visibility, exclude
unknown consumers, or explain an earlier uninstrumented route mismatch.

## December 24 at 00:17 MST

The installed ownership check again found a single configured issuer in
20 units, nine active and two parked trigger links. All 658 files matched
across the model stage (860ac902) and issuer deployment (b70c85f7).
These digest prefixes describe deployments. Writer source remained 87847401.

For 18 indirect Item lookups in eight unchanged registered actions, two
parsers agreed on the read positions of every named function binding
followed through direct callers. A prior name-only inspection flagged
the owner at 13f62105 offset 2566. Its same-name method argument resolved
to another binding. No lookup owner was directly passed as a value.

Three paths involved named upstream functions passed as arguments.
In e905a6fd at lookup 1220, four such arguments went to local function
declarations. In fb41b431 at 8018 and 8942, two argument positions
occurred at each of three local calls. This identifies seven receiving
calls for further parameter review. Eight paths also passed through
anonymous functions. Counts overlap.

The observer parsed registered source without executing it. Ordinary
script scope does not establish host isolation. All 18 paths included
program-scope bindings. This cannot exclude external invocation or
justify removing a compatibility Item. Equipment ownership is unchanged.

## December 24 at 00:22 MST

The read-only authority check now includes the current forecast snapshot
collector and data-quality service alongside the UI publisher. Reuse the
after-training command above with the activation receipt for the current
model. Expect all three Solar_PV command roles exactly once in their
respective units, the shared store path for the collector and the
shared-forecasts flag for the other two. A missing or conflicting role,
different store or unexpected trigger requires review.

HOME matched 22 named services, 11 active trigger links and two parked
links. The two additional links were existing timers newly included in
the check. Every prior link and both deployment pins matched the 00:17
observation. The audit checks effective command tokens in the listed
user service families. It cannot detect arbitrary wrappers or establish
that a given job produced correct output.

A separate read-only check traced the ten arguments at the seven local
calls above. In e905a6fd the receiving function invokes its third
parameter without arguments at offset 3784. In fb41b431 the timer
callback invokes the probe without arguments and the failure handler
with one reason. The retry passes both parameters back in the same
positions at offset 7037. The repository night-load rule matched the
registered body by SHA-256. The two parsers agreed on the named
parameter references. None of these references supplied another Item
selector. This closes the local parameter question only. The analysis
cannot exclude indirect access through the host or unknown clients.
Retain the compatibility interfaces.

## Independent battery advice on December 26, 2026

At 03:37 MST HOME selected UI release `403261d1` in shared safe-compat
mode. The scheduled 00:52 learner had already selected a provisional fit
under writer `a7452cf5`. The selected deployment at the learner check
began with `1e1750c8`, with issuer `eb16706f`. Recheck these pins
after a subsequent handoff.

### Component ownership

The server prepares the advice once per projection from the current
shared state. The header, advice details and Energy outlook use that
projection independently of the thermal chart. `energy-outlook` carries
the outlook and original parent references without sending the chart.
The browser can use the legacy thermal scope if an older server explicitly
rejects the new scope. No advice is restored from a stored curve.

The startup registry allows 96 names. Adding the outlook had exceeded
the previous 78-name ceiling. The internal snapshot limit increased by
one for the separate projection. Stream, client and payload limits are
unchanged.

### Evidence

- Replaying confirmed states 27806, 27808, 27810 and 27812 on both
  packages reproduced loss of the current battery outlook on the previous
  package at 27808. With thermal inputs unavailable, the new package kept
  the stale curve and the current on-track battery outlook with separate
  parents. Repeated delivery after expiry withheld the advice.
- The production switch verified six forecast responses, the measured
  battery receipt, analytics and inherited configuration. Generation
  28014 matched the five primary forecasts, all three advice views and
  all 2,187 bytes of the openHAB projection. Chromium at 1280 and 1340
  pixels verified the live outlook and the absence of a thermal chart
  subscription on Energy. Neither browser issued writes.
- In an isolated replay of that Item the original bytes and a new
  wrapper were available one millisecond before the original deadline.
  Both became unavailable at the deadline and stayed unavailable one
  millisecond and 90 seconds later. Repeating the original delivery did
  not restore availability.
- For packages with the independent outlook, append `--check-advice`
  after `--browser` or `--silent-stream` in the isolated rehearsal above.
  Use two confirmed issues with available energy advice. The browser run
  also replaces the state ID with an incorrect digest before the malformed
  JSON case. Both failures retained ten stale daily cards while a simulated
  12% alarm stayed visible. A silent connection withdrew the display after
  44.9 seconds and recovered in one reconnect. These were private loopback
  tests with no upstream writes. No physical alarm was induced.

### Recovery

Use the private selection plan and its matching selector in
`artifacts/advice-isolation-20261226/candidate` only while this exact
release is selected. Verify the selection and both manifests. From the
parent evidence directory the rollback command is

    candidate/release/bin/node candidate/select.mjs "$PWD/source" "$PWD/candidate" rollback

Verify the previous package at `ui-after-reader-20261223/candidate/release`,
the served index, measured alerts, Item, advice and expiry. That version
couples the Energy outlook to the thermal card. No live reversal was
performed.

## Energy Analytics and reserve provenance on December 26, 2026

The shared UI previously polled the state again after fetching
`Energy_Analytics_JSON`. That read could straddle a change in the
household pointer. A baseline GET showed matching state IDs at the time
of sampling and no product references on the analytics projection.
It did not establish how often a mismatch occurred.

Server revision `d7f60d20` now publishes the forecast section of
`energy-analytics` in the same batch as Energy, storage, thermal and
weather. The accounting report is an independent openHAB input with a
single bounded read every 15 seconds after completion. A late result
uses the latest accepted core. Each input retains its own acquisition
lease and source deadlines. A failed core read removes the forecast
without deleting the accounting report. Neither accounting nor advice
uses the historical forecast cache. Legacy mode retains its separate
report path.

The forecast lineage identifies the actual array potential, reported
SoC and air temperature products used by the selected summary. Compare
their input snapshot, selection, scenario and parent IDs to the issued
bundle. The observation snapshot can legitimately be newer. The Energy
outlook also carries the selected battery reference when its reserve
basis is available. A lack of source coverage can still degrade daily
accounting while the forecast remains current.

The December 26 production package changed four server modules and
preserved all browser assets. A replay of generation 28030 matched the
prior analytics labels and report provenance. On HOME the first checked
new issue after activation, generation 28038 at 04:40:15 MST, matched
the original openHAB projection byte for byte. Five forecast scopes,
three advice views and the analytics report agreed on the selected
issue. No equipment command or policy change was involved.

Run `node tests/server-analytics-batch.test.mjs` for pending, late and
failed Item reads, expiry, teardown and selected product references.
Run `node tests/server-forecast-projection-boundary.test.mjs` to check
transitive imports and direct transport and model calls. This static
test covers the named projection modules. It cannot prove the behavior
of injected dependencies, arbitrary computed names, the separate terrain
projection, or external consumers. Keep compatibility routes available.

While the December 26 selection is current, verify the manifest and
service preimage under the private HOME evidence directory
`artifacts/analytics-batch-20261226`. From that directory the rollback
command is

    candidate/release/bin/node candidate/select.mjs "$PWD/source" "$PWD/candidate" rollback

Verify the restored `advice-isolation-20261226/candidate/release`
working directory, served index, live battery evidence and next issued
forecast. The former server resumes independent analytics polling.
Rollback does not change the scheduled publisher or daily aggregate.

### Storage lows between hourly targets

The battery model integrates selected PV intervals split at load-hour
boundaries. Net power is constant over each step. A low can occur at a
boundary between two hourly targets. The first qualifying endpoint is
the first modeled observation at or below 10%. The exact instant inside
the preceding step is unknown.

The 24-hour selected nominal storage product keeps the initial value and
all 24 hourly targets. Up to three additional point timestamps retain the
earliest minimum, earliest maximum and first cutoff. A shared timestamp
appears once. Match hourly scoring targets by elapsed time from the
original issue. Array position is unreliable when extra points precede
a target. An extra point must coincide with a selected PV boundary.
The original hourly load and captured-energy totals remain unchanged.

The conditional 72-hour candidate identifies summaries calculated over
the full integration grid with `extrema_grid=pv_and_load_boundaries/v1`.
Its retained trajectory stays hourly. Older summaries without this marker
have hourly resolution. Reproduce each receipt using its original runtime.
The separate 10% floor simulation reports unmet demand at inverter input.
Nominal charge below that floor conveys risk and cannot establish delivered
energy. The independent measured alarm still takes precedence at or below 12%.

For deployment, verify readers first with an old issue and an isolated
between-hour recovery. Include the scoring reader in the paired HOME
release. Verify a new confirmed issue against the openHAB projection,
advice, analytics, storage card and original scoring targets. For rollback,
restore the previous paired forecast owner first. Keep compatible readers
until the last new-format issue expires or is superseded. Preserve the
original clocks, receipts and scoring cohorts throughout.

The original solar fit pins the entire PV module, including the storage
kernel. Preserve those source bytes and verify the selected calibration
before staging. The profiled storage caller asks the same kernel for
interior boundary values in batches of at most 24. Each original interval
retains its duration and energy. A balanced remainder makes the kernel
emit its endpoint without adding or removing charge. Only the percentage
at the original timestamp is used. All energy totals and hourly targets
come from the unchanged original calculation. Test against unequal steps,
zero PV, the maximum grid, and the retained production calibration.

### HOME verification on December 26, 2026

The compatible production UI used `cfe93f22`. The publisher and controller
used the corrected storage calculation from `4f5bc23f`. The first attempt
to stage the backend stopped at the original PV fit check. Restoring the
calibrated module resolved all 27 fit checks. The selected model stayed
the same. No equipment settings changed.

The corrected source passed 75 tests. Each paired role passed 192 focused
tests plus 20 subtests, 140 resource tests and 34 cycle tests. Controlled
cases included a 9% low before recovery, a 10% crossing, and 0.095 kWh
of modeled unmet demand. The candidate and hourly computations agreed
at every original hourly endpoint in the retained examples.

The managed transaction finished at 11:03 MST and restored eight triggers.
Six consecutive forecast issues spanning the switch were confirmed. The
11:05 issue retained all 24 hourly targets and two additional points. Its
hourly low was 84.76%. The lower 84.32% point at 07:30 MST on December 27
matched the openHAB projection. Chromium showed 84.3% in both the battery
card and the outlook at widths of 1280 and 1340 pixels. This checks delivery.
Predictive accuracy requires later observations.

The 11:20 issue showed a 72-hour nominal low of 84.26%, a final 100%,
and zero conditional unmet demand at each horizon. Operational selection
remained limited to 24 hours. The separate 72-hour candidate archive missed
three saves at 11:00, 11:05 and 11:15 when the worker reached 80 seconds.
The primary forecast published in each case. Check the retention marker
and dispatch acknowledgement separately from the primary forecast.

The common dispatch launcher allows 90 seconds. The proposed worker budget
allows delivery, candidate retention and acknowledgement through second
84 from the original start. The six remaining seconds allow reporting and
exit. Numerical work retains its 80-second upper bound and all earlier
deadlines. There is no new attempt or extension of a forecast's validity.
Verify the installed revision before relying on the additional four seconds.

The scheduled outcome scorer uses an independent release directory. At
12:06 MST that reader could no longer reconstruct the original bundle for
the first new-format scoring cohort. Verify its effective working directory
and replay both sides of a format transition before enabling extra points.
A successful publisher change alone cannot establish scorer compatibility.
Keep the retained originals and require full bundle equality on replay.

### Independent reader repair and delivery rollout

The separate HOME scoring release now includes the point formatter,
bundle reconstruction and exact timestamp lookup. All other 596 files
match the preceding signed scorer. The previous reader rejected both
new-format samples. The new reader returned the same result for the
hourly-only sample and matched all four scoring targets for each of
the three samples. The isolated scorer rehearsal took 58.649 seconds
with no production writes or live measurement connections. Its 61
admission tests passed.

The first automatic score after selection completed at 15:11 MST and
retained shared and multiday outcomes. This confirms resumed scoring.
It does not establish that every earlier missed scoring opportunity was
recovered. For future format changes, replay a retained hourly issue and
a candidate issue in the standalone scorer before updating the writer.
Verify the timer's effective working directory and a newly retained
outcome after the switch.

HOME activated the delivery allowance from `92a36bed` at 17:03 MST.
The 17:05 and 17:10 issues both retained their multiday candidates and
acknowledged dispatch. The 17:05 openHAB Item matched the 2,183 expected
bytes. The 17:11 scheduled score retained both outcomes. These two
issues alone cannot establish a sustained reduction in timeouts.

To undo only the allowance, select the previous paired publisher and
controller through a new managed transaction against the current model.
Preserve the compatible readers. To undo the forecast format, restore
the hourly writer and wait for a confirmed hourly issue before reverting
the UI. Keep the updated scoring reader as long as any retained
subhourly issue remains eligible for replay. Its signed rollback removes
only the new scorer override. Do not rewrite past issues or score inputs.

### BMS alarms during publisher silence

Use the same offline setup as the stopped-publisher test. Run
`--bms-faults --check-advice` and `--bms-recovery --check-advice` in
separate quiet windows. Use confirmed issues with distinct bundles
and the full isolated browser setup described above. Never inject test
states into openHAB. Rerun `--publisher-stopped --check-advice` separately
to verify the gauge and forecast restart.

The fault cases keep the first issue on disk past its expiry. Check
all six forecast scopes, the stale label and daily cards, the complete
ordered list of critical battery alerts, and the visible header winner.
Home can forward a newer charge receipt before the alert reader polls
communication status and device presence again. Compare recovery only
after both health acquisitions reach the simulated change and the
charge receipt digest matches. Keep the 21-second limit per transition.
The two-second simulated step separates transitions from the shared
one-second Item cache. It does not shorten the real polling interval.

| Communications | Device present | Simulated charge | Expected critical alerts in order |
| --- | --- | ---: | --- |
| Error | No | 12% | Communication fault, device absent |
| OK | No | 12% | Device absent |
| Error | Yes | 12% | Communication fault |
| OK | Yes | 12% | Low charge |
| OK | Yes | 13% | None |

A healthy battery reading at 12% remains critical even after a new
forecast arrives. A projected minimum at 10% is a separate operational
cutoff risk. These tests leave all device settings and owner controls
untouched. They do not measure a physical inverter trip.
