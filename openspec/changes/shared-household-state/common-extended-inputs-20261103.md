# Common extended-PV original-input capture

The active completed-native writer reads ten original local calendar dates for
extended PV. The common preissue input contract previously allowed only three
near-term calendar packets. Its numerical branch therefore cannot preserve the
active extended capability merely by forwarding a flag or adapting a legacy
component receipt. The common owner has no such legacy receipt.

## Implemented capture dependency

`earthship-frozen-forecast-intake/v3` adds `extended_geometry` to the v2 shape,
retaining its optional original thermal reference. The existing v1/v2 shapes and
three-packet near-term bound remain unchanged. The new geometry is either absent
or consists of ten consecutive local calendar dates starting on the issue date.
It retains literal packet bytes and original hashes, preparation/request clocks,
selected native authority and native runtime. Shared dates must contain exactly
the same original bytes as the near-term calendar; an equal JSON value with
different literal bytes is not silently substituted.

The existing capture owner forwards the explicit extended selection through
preselection and input freezing. It reads the already prepared calendar cache;
it neither recalculates geometry nor selects a new weather/model source. Missing
extended calendars or a disappearing extended file produce an absent extended
input while retaining the original near-term inputs. The common source/clock
guard still runs on that failure path, so expiry or a changed shared source
cannot become a local optional miss.

Capture reuse and restoration require the original extended selection. A
different selection in the same issue is refused without reacquisition across
captured, preparing and prepared phases. The archive catalog understands the
new intake while retaining its original weather/thermal capsule dependency
edges. Existing v2 numerical preparation can read the v3 input and preserve its
near-term products; this does not claim an extended public PV product.

## Verification scope

Private logs and original failures are retained at
`artifacts/shared-extended-capture-20261103.local/`.

`capture-final.log` passed 56 original-input/extended/capture-phase checks in
28.70 s. The new integration case runs the actual near-term PV/load/storage
kernels, retains and independently replays the numerical original and checks
the archive dependency graph from a v3 capture. Source/native admission in the
fixture remains synthetic. It does not establish whole-worker operational
publication, future PV numerical parity or physical accuracy.

Initial tests exposed an old synthetic forcing cutoff preceding the newly
prepared calendar and an absent-geometry JSON-object decoding error. The fixture
now uses its explicit original preissue cutoff, and absent geometry is retained
as `None`. No production clock/byte gate was relaxed. A later checkpoint mock
lacked its schema; it now declares the original contract and tests both matching
and changed extended selections across all three phases.

`final-routing-catalog-v2.log` passed 125 capture, worker, checkpoint and catalog
checks in 18.43 s. `common-v3-v3.log` passed the actual combined weather/thermal
v3-capture case in 39.51 s, including original numerical replay and confirmed
advice. The calendar fixture now accepts the actual synthetic forecast's site
and original availability cutoff; its earlier generic test coordinates failed
the unchanged site check. Earlier failures are retained. No numerical/admission
or resource source was changed for those tests.

## Signed cold qualification

Signed source `bc519ad79d7eb96b68daeedb098bbaedc7810004` was checked from a
separate clean checkout. All 3,123 tracked source hashes were retained in
`reports/shared-household-state/COMMON_EXTENDED_CAPTURE_QUALIFICATION.json`.
The capture/old-reader/worker/catalog/native-calendar group passed 163 checks in
30.02 s. The old and v3 combined weather/thermal/advice cases passed two checks
in 66.47 s, including v3 independent numerical replay. Both jobs used the
unchanged 256-768 MiB, 24-task, 90-second profile. Strict OpenSpec validation
passed in the cold checkout. The prior numerical, advice, extended-PV,
multiday, model-admission and resource source bytes remain unchanged, as does
the original dirty main index. This source is not installed; no extended public
PV product, independent multiday integration or whole-worker service acceptance
is claimed by this capture qualification.

## Required remaining implementation

Next, add a separately versioned independent extended-PV result over the v3
capture, the actual common energy result, selected weather composite and existing
future-backbone numerical kernels. Retain/replay the literal suffix and all
consumed dependencies; preserve exact near-term intervals and original clocks.
Do not manufacture a legacy component receipt or fetch a replacement weather or
geometry source. Bind the resulting suffix into the same original bundle, then
adapt existing prospective multiday retention to that bundle's original load
and storage configuration. Qualify all active capabilities, whole-worker
operation, source-family/retraining/triggers and paired rollback before cutover.
The full S00-S22 / Q01-Q34 / G0-G7 / H01-H06 plan remains open.
