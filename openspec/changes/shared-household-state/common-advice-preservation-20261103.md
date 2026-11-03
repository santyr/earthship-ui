# Preserve existing advice in the common worker

The independent preparation branch returned before the existing baseline-advice
selection was applied. Its complete forecast root always had `advisories=None`.
That loses a currently active production capability and cannot be the final
common-worker cutover.

The worker now forwards the explicit baseline selection. The common owner uses
the existing policy reader and advice coordinator over its selected forecast,
with no new forecast or action-effect model. Physical updates with a retained
forecast evaluate the same coordinator against current facts and the preceding
report, so the intermediate root does not gratuitously erase outlook history.
Missing/invalid policy follows the existing unapproved-policy behavior. Policy
originals, quota, publication lock, actual root readback and confirmation use the
existing advice-original storage, with unchanged human-only authority.

Prepared-before-pointer recovery now reuses the literal archived candidate root
and its original advice capsule rather than assembling a replacement at the
restart clock. Current policy original bytes must still match, and a changed
baseline selection is refused. Numerical recovery retains its existing source,
model, opportunity and expiry gates. A changed policy cannot rewrite the old
candidate. A post-pointer confirmation failure remains a separate delivery
status; it does not claim absence of an actual committed state.

## Verification before source freeze

Private logs: `artifacts/shared-common-advice-20261103.local/`.

- `advice-final.log`: 18 advice/original-custody checks passed, including enabled
  and disabled baseline behavior, original-clock recovery and policy-byte
  mutation before pointer replacement.
- `source-guard-tests.log`: 69 source-custody, advice and worker checks passed;
  the worker test asserts that the common preparation receives the live flag.
- `common-enabled.log`: one genuine-kernel common weather/thermal case passed
  in 28.45 s. Advice equals the existing coordinator, numerical originals remain
  identical, original advice is confirmed, and no extra weather/thermal model
  evaluation occurs. Native source admission is synthetic in this software test.
- `restart-tests-v2.log`: three fresh-owner recovery cases passed in 9.20 s;
  capture recovery, exact prepared-root recovery with original advice, and
  post-pointer coalescing. These are injected software interruptions, not a new
  operational SIGKILL/service qualification.

Initial advice assertions failed because the harness compared `Z` against the
actual `+00:00` evaluation spelling. Expected advice now uses the literal actual
evaluation clock. Initial restart fixtures failed because their invented
`fixture.py` source manifest predates the original source-custody binding. The
fixtures now explicitly use the existing synthetic decoder boundary already
used by related tests. Production namespace/byte/custody checks are unchanged;
the separate source-guard cases pass. Original failure logs are retained.

## Remaining release requirements

This source is not installed. Cold source qualification and normal whole-worker
publication remain separate. Extended-PV and multiday flags are still not
implemented by the common preparation branch. Full capability parity, expiry
and unavailable-forecast transitions, source-family/retraining/trigger migration,
actual resource/interruption behavior, sustained retention, original H01-H06
learning work, paired rollback and retirement remain required. The full
revision-4 S/Q/G/H plan stays open. No model promotion, resource change or device
action is authorized by these software results.
