# Fresh native selection queries without per-point process creation

The independent numerical run retained a genuine preissue capsule but exhausted
its original 90-second scope. A retained-input exact parity diagnostic counted
2,191 guard callbacks / 1,454 production-selection checks. Each source guard
launches `systemctl --user show ... ExecStart`; ten actual queries averaged
5.45 ms. Do not solve this by caching selected ownership, thinning checks,
raising limits or retrying an unknown preparing opportunity.

The correction uses one synchronous user-bus connection inside the existing
independent-preparation call. Every source guard still makes a fresh read of
`org.freedesktop.systemd1.Service.ExecStart` for the same fixed native unit.
The structured command parser requires one bounded command and one adjacent
stage/deployment pair. The reader latches failures, never reconnects silently,
and closes on normal exit or exception. All original guards/deadlines remain.
Completed-input mode and source-only mode retain their existing reader.

The actual sd-bus read implementation follows the primary systemd API contracts:
- https://www.freedesktop.org/software/systemd/man/latest/sd_bus_get_property.html
- https://www.freedesktop.org/software/systemd/man/latest/sd_bus_message_read_basic.html
- https://www.freedesktop.org/software/systemd/man/latest/sd_bus_message_enter_container.html

The native property type was read from the live manager as `a(sasbttttuii)`.
An actual bounded probe made 100 fresh property reads and compared all results
with the original systemctl query before and after. All matched; average latency
was 84.5 microseconds in that probe. No unit was changed or started. Evidence:
`artifacts/shared-native-selection-bus-20261102T1918.local/LIVE_READER_QUALIFICATION.json`.

The helper is added to the component coordinator runtime manifest. The original
released weather owner/runtime, native model, all release gates and production
selection stay unchanged. Tests of synthetic admission fixtures explicitly
supply a synthetic unit-selection reader; that is not live bus qualification.

- [x] Implement a fresh read-only query without caching ownership values.
- [x] Compare actual property reads against the original live command.
- [x] Verify changed ownership, bus failure, cleanup and affected worker tests.
- [x] Package cold source and reverify original model/runtime/profile custody.
- [x] Qualify a new genuine issue, exact numerical replay, deployed consumer
  acceptance and actual process-death recovery within the original limits.
- [ ] Finish every remaining original revision-4 task and gate.

Final source checks passed 84 reader/worker/intake cases and 19 restart/opportunity
cases. The actual bound reader then made 125 fresh reads over 26 connection
lifecycles with the original selection unchanged and file-descriptor count 4
before/after. A changed expected owner latches refusal even if a later query
would return to the original selection. Reply cleanup on malformed properties
and context cleanup on owner change/disconnection are covered.

The initial source run correctly rejected the newly created helper's 0664 mode.
The isolated source file was changed to 0644 and the complete affected groups
passed; immutable-source guards were not weakened. The failed log is retained.

New-issue execution/fresh-process reuse and explicit numerical audit will run
in separate existing bounded jobs. This keeps replay work outside the operational
forecast budget. Neither job increases the original resource/clock limits or
retries the interrupted 19:05 preparation.

The immutable focused package `91a5f13c3c0b` passed actual unchanged-release
construction, cold affected checks, genuine 19:25 publication/fresh-process reuse,
exact numerical replay and deployed consumer parsing. The 19:40 actual SIGKILL
case restored and published the retained forecast without ten monitored kernels
running, followed by exact replay/parser acceptance. This single harness used
89.593 of 90 seconds; sustained headroom remains open. Full evidence, failed
attempts and remaining full-plan work are recorded in
`weather-energy-private-qualification-2026-11-02.md`.
