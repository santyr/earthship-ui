# Original weather measurement custody

## Implementation and scope

Revision `5d2c00744469ed99afd92c488af993e1c140866d` binds retained shared-weather
scores to the existing observer's original measurement files. It first checks
the original dated database/forecast consumer binding, derives each observation
key from the recorded kind, point/window and policy, then reads that exact
private immutable file. The existing observation loader replays its original
measurement arithmetic. Headers, units, source identity and availability clocks
must equal the retained score's original observation and forecast target.
No current measurement is substituted and no acquisition is performed.

Physical files have path-and-byte identities, exact signatures and unknown
lifetimes. Explicit score groups depend on their original measurement node;
repeated claims share one physical file. The artifact composes through the
existing bounded custody/retention engine. Revalidation checks original bytes,
measurement bindings, roots and dependency edges; new unrelated observations
do not invalidate this referenced-file inventory. Altered or missing referenced
files and resealed wrong metadata refuse.

This artifact closes the supplied scores' measurement dependencies only. It
does not establish the complete observer namespace, pending/other-domain roots,
database-source filesystem ownership, numerical forecast/score replay, causal
benefit, original binary/environment equivalence, live reader leases, lifecycle
selection or collection authority. Those qualifications remain false/separate.

## Source and cold checks

The red run reproduces the missing custody interface. The first eleven focused
checks pass. The affected custody, weather-consumer and partition scope passes
52 checks in 119.71 seconds. The frozen 622-source namespace passes the same
52 cases in 118.99 seconds, peaks at 219,783,168 bytes under its admitted 1-GiB
cap and records zero memory/task limit events. All source and relative JSON
fixture hashes are rechecked; production imports cannot fall through to the
mutable checkout.

Test-only revision `c792cae` additionally checks original hourly-mean wind data,
unit/window identity and preservation of unsupported measurement-health status.
It passes once from source (4.27 seconds) and once from the unchanged frozen
namespace (3.82 seconds). This is a separate case, not a claim that the original
52-case scope included it or that measured wind is physically calibrated.
No production bytes change for that additional fixture.

## Actual original inputs and graph

The exact prior census `c97eacbda09b65d4ffe65b38bccd7bcfadc5043a1d6be0a938629cd9bce44d70`
and its actual 06:55:29 UTC clock remain unchanged. At 07:18:07 UTC every one of
its 55 retained score claims resolves to fourteen original measurement files:
thirteen temperature originals and one wind original, totaling 21,152 bytes.
The consumer proof ID is identical to the earlier forecast/database binding.
Fifty-five score groups plus fourteen physical originals form a complete
69-node measurement graph; protected planning retains all nodes and has zero
candidates. Custody ID:
`fe5f10c0a97226813054dd4b81d896699585ba81445a41fdaa11e2ca87cb5b79`.

The actual capture/copy/graph check takes 26.181 seconds and peaks at
271,794,176 bytes under an admitted 768-MiB cap, with zero memory/task limit
events. Original path/signature/byte checks precede and follow private copies.
Copies have separate identities recorded alongside original identities; copying
does not renew measurement clocks or replace a production original.

An independently admitted copy-only run at 07:19:16 UTC opens no production
inputs. Every copied original replays to identical measurement headers, values,
source IDs and clocks, and the retention plan is byte-for-byte identical.
It takes 0.160 seconds, peaks at 58,236,928 bytes under its 512-MiB cap and
records zero limit events. Both runs recheck all 622 source hashes. This is
measurement-data replay under the frozen reader, not full forecast/score or
historical binary replay.

Evidence is retained under
`artifacts/shared-weather-observation-custody-20261106.local/`. The closure is
sealed in `QUALIFICATION.private.json`, SHA-256
`2788e0d2847f944a2fe17d1f1654d13083298daf1cb37ab2c0842b613101bdfc`.
The original source namespaces and earlier evidence remain unchanged.

## Production and remaining gates

All original dirty checkout status/index fingerprints match their retained
baselines; the frozen parser and selected production source remain clean at
their original revisions. A separate read-only observation at 07:23:03 UTC sees
natural root `943ce1aa1afee69c99dbca2d6b694db150c6012f36d777ca785b2658b80029d9`,
published at 07:21:03 UTC with weather valid through 07:35:15 UTC, and successful
writer/capture last results. This is publication continuity, not deployment of
the new custody source. No source/service/policy is selected, original or
database row deleted, label acquired or equipment command issued.

The existing compound root/lifecycle tasks remain open. Complete current
cross-domain/pending-source ownership, original environments, other lifetimes,
operational policy/reference retirement, live sessions, collection/recovery and
every remaining revision-4 acceptance gate still require their own evidence.
