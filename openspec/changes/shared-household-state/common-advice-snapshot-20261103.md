# Thermal advice over retained forecast inputs and current facts

The common capture freezes the original public input snapshot before issue.
Physical publication can have a newer as-of or configured-bank context without
changing those forecast inputs. The legacy retained-thermal adapter correctly
withholds when its only supplied snapshot ID differs, but that rule silently
removed baseline thermal advice in the common path. This change supplies the
literal retained input instead of replacing either snapshot's identity.

## Explicit input and replay contract

The existing coordinator accepts an optional original forecast snapshot. Its
thermal adapter restores both snapshot contracts and requires the original ID
to equal the selected bundle input ID, original knowledge before issue, ordered
current/original clocks, matching code/configuration lineage and unchanged known
thermal/outdoor sensor identities. Unknown or expired products, preferences and
unapproved action effects retain their existing abstention behavior. Actual
fresh critical battery readings still precede the retained thermal comparison.
No current measurement value is substituted into the forecast or presented as a
new forecast, and the original product availability and expiry are unchanged.

Without this explicit input the v1 adapter behavior remains unchanged. With it,
the transient comparison is v2 and identifies the current snapshot separately.
The public advisory report remains its existing v1 shape. Original human policy
and reference snapshot are retained in `earthship-household-advice-original/v3`;
v2 originals still use their original closed input shape. Pure replay consumes
those exact original bytes, clocks and preferences without a latest-data read.

The publication owner accepts the reference only for an independent common
forecast with original advice context. Under the existing publication lock it
loads that forecast's actual retained input capsule and requires literal equality
with the supplied snapshot before retaining/confirming the advice. The capsule
and confirmation use the existing archive budget. A foreign reference cannot
advance the root. The archive catalog recognizes the new advice original while
preserving the original state-to-forecast-to-input dependency path.

The existing writer passes the reference for newly prepared common forecasts
and physical updates carrying a still-valid prior common bundle. Prepared-state
recovery restores the original reference and policy from the advice capsule;
it does not renew the old evaluation, model or policy clocks. Missing policy
context retains the prior unapproved-policy behavior and does not grant an
original-reference publication path. Forecast/model/source and equipment owners
remain unchanged; no predictor, model fit, provider fetch or device action is
introduced.

## Verification before source freeze

Private originals: `artifacts/shared-advice-snapshot-20261103.local/`.

- `advice-final.log`: 49 original/reference/legacy advice checks passed in 1.18 s,
  including foreign snapshot, current configuration/sensor identity, expiry,
  preferences, original policy replay and fresh measured critical priority.
- `recovery-archive.log`: 93 original-state recovery/archive/worker cases passed
  in 19.18 s; the separate real-process case is excluded, so this is not new
  whole-worker/service interruption qualification.
- `common-advice-final.log`: an actual common weather/thermal case passed in
  41.27 s. It publishes a distinct current snapshot, refuses a foreign advice
  reference before pointer advancement, retains/confirms original thermal advice,
  verifies numerical originals and archive closure, and records no additional
  weather evaluation or thermal rollout. Source/native admission is synthetic.

The first synthetic sensor fixture did not update its remaining-day PV parent
after resealing its snapshot; the existing bundle validator refused it. That
fixture now has complete parent identities. A foreign-context case initially
supplied the same empty context as the original and now supplies a distinct
identity. One existing fault-test tail was misplaced while adding the integration
case; its assertions are restored to the original test. All earlier logs remain;
no production identity, clock or remaining-day validation was weakened.

## Signed cold qualification

Signed source `3a20161d332580b90573dd63041e6595ffb07503` passed 146 checks from
a separate clean checkout: 142 original/reference/legacy/recovery/archive/worker
checks in 19.96 s, the actual common publication case in 41.23 s, and three
weather/thermal failure cases in 67.44 s. Each job used the unchanged 256-768 MiB,
24-task, 90-second profile. Strict OpenSpec validation passed. The complete
3,131 tracked-file inventory, unchanged numerical/resource source hashes and
literal log hashes are retained in
`reports/shared-household-state/COMMON_ADVICE_SNAPSHOT_QUALIFICATION.json`.
The sealer also verifies that the coordinator's scenario/energy/critical blocks
and the thermal comparison's policy/trajectory/text/expiry logic are byte-identical
apart from forwarding the explicit reference. The original main index is intact.
Live service readback still selects the preceding `60cacc` writer and `d2d5ca4`
native stage; both latest observed runs exited 0. No source/model selection or
equipment command was performed. These observations do not establish a cutover
or genuine new whole-worker qualification.

## Remaining full scope

This source is not selected. Cold source qualification and genuine full-worker
timing/operation remain separate, including all active capabilities and original
source-family/retraining/trigger behavior. Complete actual refusal/interruption,
consumer/readback, sustained external-root retention, matured outcome and H01-H06
comparative learning, paired rollback and retirement evidence before closing any
remaining revision-4 S00-S22 / Q01-Q34 / G0-G7 / H01-H06 requirement.
