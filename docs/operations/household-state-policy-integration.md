# Existing thermal preferences in shared policy

Source implementation only; the selected worker remains immutable d863b83.
This does not complete scenario/advice integration or the full shared-state plan.

The existing `advice-provisional-preferences.json` is the operator's current
thermal-comparison opt-in. The live readback has it enabled with a 70–76°F band
and America/Denver timezone. There is no current shared energy-reserve policy;
existing energy schedules belong to OpenHAB. The two domains must not inherit
each other's approval, and absent standalone flexible tasks are not missing
permission to invent a new load.

`read_effective_advice_policy` retains the existing shared policy and reads that
original thermal preference through its existing validator. It binds exact source
bytes, original schema, actual read availability, domain-limited authority and
source guards. Availability is an acquisition clock, not an invented operator
approval/change time. Preference source identity stays stable across rereads.
Missing, disabled, invalid or unreadable thermal preferences grant no thermal
permission; unavailable thermal preferences preserve an independently valid energy
policy. No reserve, task, approval timestamp or preference expiry is invented.

The component worker source now uses this adapter. Its public advisory policy
identity binds the selected original preference; the private path/bytes are not
exposed. No configuration file is created or changed. The existing coordinator
still needs actual matching shared scenario/thermal evaluation integration; this
adapter alone emits no new suggestion, forecasts no action effect and grants no
equipment permission.

All 34 affected policy/worker/advice checks passed in 0.98 seconds under the
original 256–768 MiB, 24-task, 90-second wrapper. Tests cover enabled/disabled,
missing/appearance, invalid/source-change guards, independent energy availability
and stable identity with distinct read clocks. A read-only check of actual
configuration confirmed enabled thermal context and unapproved shared energy,
without any configuration change. Private evidence is in
`artifacts/shared-thermal-policy-20261101.local/EXISTING_POLICY_READBACK.json`.

Deployment awaits scenario/consumer integration and a reviewed runtime-only
worker profile/source selection. Existing human-only advice sources, original
freshness and OpenHAB scheduling remain authoritative until their explicit
migration/retirement gates pass.
