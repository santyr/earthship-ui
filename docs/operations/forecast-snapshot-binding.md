# Forecast input and observation snapshots on HOME

## What to compare

A newer measurement can arrive while a forecast is still valid. Read
`forecast.input_snapshot_id` from the issued bundle and
`snapshot.snapshot_id` from the current observation. The publisher
records both IDs in `applicability` and derives `same_snapshot`
from equality. A missing reference, a mismatched parent or an integer
in place of the Boolean invalidates the state even with a new root digest.
A different observation by itself leaves the issue and its clocks intact.
Apply product availability separately.

For an audit, start with a confirmed state and its original issue.
Use `read_original_with_inputs` to check the handoff and frozen input,
compare the weather and product input IDs, then recover the observation
from its own retained source. Compare the original advice and its
confirmation with that state's advisory and frozen snapshot. Check the
issue, computation, availability, publication and expiry clocks. A current
Item value cannot reconstruct those inputs.

## Source and qualification

Commit `32675d7f` tightened the Python contract and retained the
previous advice reader and validator pairing for historical replay.
On HOME the publisher and paired controller for each of the forward
and recovery variants passed 154 focused tests, 140 resource tests and
34 cycle tests per tree. The compatibility check included six confirmed
states across four bundles. Preserve the original deployments for exact
historical evaluation.

## December 25, 2026 deployment and observations

Times below are Mountain standard time. The managed switch to writer
`eb1a0af7` and controller `39977a91` finished at 17:03. The check
covered 22 units, 11 active routes and two parked routes. Generation
27760 matched the five presentation views and all 2,187 bytes of the
openHAB projection. The next scheduled learner selected a provisional
thermal fit. Generation 27806 at 19:00 again matched all five views
and the entire Item. Equipment authority stayed unchanged.

Generations 27786 and 27787 had different observation IDs. Their
canonical forecast digests, five sets of presentation parents, 18:10:15
issue and 18:25:15 expiry were identical. Python and JavaScript accepted
both confirmed states and rejected five resealed variants with inconsistent
or missing applicability data. These were offline mutations.

The presentation endpoints saw the intermediate observation. Sampled
openHAB readbacks went from 27786 to the 18:15 issue. Delivery runs after
intake and may skip an intermediate state. Compare matching state IDs
before asserting cross-consumer agreement. See the
[delivery sequence](household-state-consumers-20261220.md#forecast-delivery-and-intermediate-snapshots-on-december-23).
This check does not establish simultaneous display or model accuracy.

## Recovery

The previous writer `bc7222d8` rejects newer advice receipts. For a
validator regression, prepare a fresh managed successor from the current
selection with the previous validator and the compatible receipt reader.
Review the source delta and PV dependency manifest. Preserve the selected
model, original clocks, history and issuer ownership. Recheck both receipt
formats in both directions. Verify effective routes and selector preimages,
run preflight and probe, then use the managed switch with triggers drained.
Verify restored triggers, exclusive ownership, the next ordinary forecast,
its five views and exact Item readback. Discard spent transaction plans.
Only the offline recovery variant was tested. A defect shared by both
readers requires a separate repair.

## Retained input verification

In read-only replay, 13 consecutive issues before the switch and 13
after it matched their original handoffs, weather and product parents,
separate observations, confirmed advice and original clock ordering.
Four more issues from 19:00 through 19:15 passed after retraining.
At 19:05 the thermal inputs were unavailable. The other four views
remained available and thermal returned at 19:10. Recheck these
relationships whenever the snapshot or receipt contract changes.
