# Calibrated archive reservations, December 12

## Source

The deployed publication path reserves four new entries in every
directory. With 9,997 outcomes it would reject a forecast even if
forecasts and the aggregate archive both have space. The scoring
path can also reject at 19,997 forecasts. These are boundary cases.
No attribution of earlier runtime failures follows from these tests.

The candidate writer uses the capacity implementation already selected
by the scorer. Each operation still counts every directory entry,
validates file ownership and type, and reserves four aggregate entries.
Every directory retains its reader ceiling. The existing byte caps,
disk reserve and guard callbacks remain in effect.

| Operation | Directories requiring free slots |
| --- | --- |
| Component forecast and standalone PV backbone | forecasts |
| Shared extension callback, also used for fallback multiday retention | forecasts, packages |
| Multiday forecast receipts and markers | forecasts, packages |
| Model scratch, score, sample, index and shared score | outcomes |
| Candidate score and dispatch source | outcomes, packages |

The scorer has a different source revision from the forecast writer.
Apply the separate scorer patch only to the corresponding selected base.
Changing source hashes requires renewed release qualification, including
the thermal writer pairing and original receipt checks. Existing immutable
sources must remain available.

## Verification

The first writer run passed 133 tests and failed one legacy fixture.
It expected a 2 GiB refusal with the 8 GiB policy selected. The fixture
now checks the 2, 4 and 8 GiB boundaries under their explicit policies.

* The second isolated writer run passed 137 tests. A synthetic directory
  stream repeats private metadata 10,000 times. The default admission
  rejects it and the worker confirms publication to a temporary view.
  Other cases reject 10,001 outcomes, insufficient forecast or package
  slots, and byte overflow.
* The scorer admission run passed 22 tests with the two changed modules
  ahead of the selected scorer tree and the review tree for test fixtures.
  The scorer patch applied to private copies of the selected files and
  reproduced the tested bytes. The writer diff passed an applicability
  check against the disk-backed serving source.
* The two tests ran serially under the existing project launcher with
  isolated networking, 768 MiB, 24 tasks and a 90 second deadline.

## Installation and observation

No release was installed. The selected version served the 19:15:15 UTC
forecast through openHAB and household presentation with a 19:30:15
deadline and ten daily entries. This verifies continuity of the prior
version only. Keep the current selections for rollback.

The change prevents an unrelated directory's reservation from stopping
a write. Each directory still needs its own lifecycle. In particular,
this does not admit a bulk replay or authorize movement of originals.
