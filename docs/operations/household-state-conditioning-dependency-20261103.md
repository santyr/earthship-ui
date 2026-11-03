# Common capture weather dependency

The retained 22:20 UTC forecast from deployed f78624f contains both a common
thermal-weather parent and an older compatibility conditioning context. The
pre-issue thermal capsule's context is v2, mode
`confirmed_production_temperature`; the published numerical thermal result is
v4 and uses the common weather owner instead. Its unused compatibility originals
still participate in input custody checks and therefore prevent retiring that
producer independently. Literal retained-byte evidence is
`artifacts/shared-backbone-cache-rollout-20261103.local/WEATHER_RETIREMENT_DEPENDENCY.json`.

Common capture now omits that extra acquisition when its already-selected
weather owner is present. The thermal kernel still receives the same owner's
prepared parent through `make_parent` and `build_capture`. If that preparation
fails, existing partial-domain failure handling remains in force; it does not
switch to another publication. If no common owner was selected, the original
optional conditioning path is preserved, even when a weather configuration was
supplied but unavailable. Geometry, measured input acquisition, model admission,
source guards and clocks are unchanged.

Existing historical capsules remain untouched and retain their original context
and verification dependencies. This change cannot authorize deleting their
originals or disabling the compatibility publisher. Other installed consumers,
fallback/learning paths and rollback still require qualification.

The combined regression invocation reached its original 90-second scope limit
without an assertion failure; its partial output is not a passing suite. Separate
bounded jobs passed 41 capture/owner checks in 3.89 seconds, the genuine common
parent numerical/replay check in 43.11 seconds, and the common-prefix failure
check in 19.35 seconds. Those checks cover single inference, exact parent/replay
identity and preserved independent-domain output. Limits were not increased.
Source pins, all logs and terminal outcomes are retained under
`artifacts/shared-conditioning-dependency-20261103.local/`.

This is tested source implementation, not a selected release or producer
retirement. Production remains on the separately qualified f78624f family while
its paired rollback/return rehearsal proceeds.
