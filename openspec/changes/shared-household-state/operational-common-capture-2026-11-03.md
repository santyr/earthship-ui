# Operational common capture integration

The full revision-4 scope remains S00–S22 / Q01–Q34 / G0–G7 / H01–H06.
Private complete graph, repeated acquisition headroom and real process recovery
are recorded in `full-writer-qualification-2026-11-02.md`. They do not migrate
the deployed component worker away from completed native predictions.

The first integration change replaces the qualification-only late physical
collector script with an entry point in the actual existing selected-stage
driver. `household_cycle.py --source-points PATH --source-issue TIMESTAMP`
requires the original config, forecast config, code revision, stage and external
deployment pin. It refuses mixed source-only and handoff-publication invocations
and does not enter `run_cycle`, forecast kernels, publication or Item commands.

The existing `household_cycle_sources.py` collector receives all three earlier
raw point packets under their original configured stream/policy/sensor epochs
and common assessment cutoff. Original packet replay remains mandatory. Every
role must be requested exactly once; altered requests, missing/duplicate roles,
wrong epochs/policies/cutoffs, future or over-skew sources and changed original
files refuse collection. The source point file is read privately and rebound
after the final callback. The actual original collector still acquires and
validates late power, owner context, weather and policy evidence; it never
requeries temperature history. It preserves measured versus latent mass.

The driver retains the original ten-second physical allowance, including its
dependency loading, stage admission and final checks. It verifies staged source
and model/configuration custody before and after collection, checks the current
aligned issue and original resource/headroom policy, bounds its reply to the
existing 1-MiB limit and preserves source clocks. The parent common coordinator
must additionally keep its original child-process timeout and opportunity.
This is an acquisition adapter, not permission to bypass common input/model
qualification or numerical publication gates.

Before implementation, 16 new collector-boundary tests failed because that
operation was absent. The first implementation exposed a UTC parsing error in
the actual collector case; it was corrected rather than weakening the fixture.
The combined new/existing collector/driver group passed 64 checks and the
separate existing cycle/deployment/resource/staged group passed 128. Additional
final checks cover consumed admission time and oversized replies. Keep these
source tests distinct from pending immutable staging, genuine CLI acquisition
and full operational integration.

Next, stage the same-model driver without selecting it, verify genuine source
acquisition/decoder replay, wire the original common raw preparation into the
existing coordinator, and qualify its actual execution/rollback before retiring
duplicate numerical producers. No permanent forecast service/timer or producer
registry entry is added by this source change. All original horizons, consumers,
learning, retention, monitoring and retirement gates remain required.
