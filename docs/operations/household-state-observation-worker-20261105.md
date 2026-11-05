# Observation consumption through the existing publisher

## Source implementation

`household.observation_worker.consume` accepts an already retained observation
capsule within the caller's existing writer exclusion and source/resource
opportunity. It checks the supplied decoder selection and producer against the
original, verifies original custody, and requires the exact current predecessor
before history ingestion. These checks do not establish the caller's authority:
the scheduling/owner integration must supply and maintain that authority.

The helper records original snapshot facts with the actual interpretation clock
through the existing history store. A failed or disabled ingestion preserves
preceding history references and reports `failed` or `not_requested` separately
from reference availability. Partial retained facts cannot prove root publication.
Known source events retain their first history interpretation on retry.

Advice uses the existing effective policy reader and rechecks its source guard
at publication. A retained independent forecast supplies its original input
snapshot to advice, even when the current physical frame differs. Publication
retains the original policy/advice replay evidence through the existing publisher.
The forecast body, original input identity, numerical trajectories and original
deadline remain unchanged. An expired forecast remains explicitly expired; a
fresh critical measured SoC can take precedence without recomputing that forecast.

The common publisher retains the observation marker before pointer exposure and
performs its existing predecessor CAS and quota/disk checks. An already-selected
matching original returns the selected root without history/advice reevaluation,
including a subsequent forecast continuation using the same physical frame.
Readback confirmation is reported separately from pointer publication. Recovery
can repair the root confirmation; a missing advice confirmation remains explicit.

## Qualification

The bounded admitted job passed **82 checks**, including **22 new cases** and
60 existing observation preparation/publication/advice cases. Existing 512-MiB
minimum/1-GiB preferred admission, 24-task and 90-second audit bounds were kept;
the host reserve and shared pool were unchanged. The final run completed in
10.83 seconds. Logs and source hashes are retained privately under
`artifacts/shared-observation-worker-20261105.local` in the main workspace.
Earlier 15- and 19-check runs overlap this result and are not added to the total.

The new checks exercise actual disposable archive/history/policy transactions:

- Empty archive and existing-root publication, exact original snapshot and
  forecast preservation, original policy/advice replay and root confirmation.
- Distinct current 10% SoC and retained forecast input: a genuine initial PV/load
  computation is followed by observation-only critical advice, with no additional
  PV/load inference. This fixture uses established synthetic native clocks and
  file-signature admission; it is not live physical or executing-runtime proof.
- Committed retry and same-frame continuation without duplicate history/advice.
- Actual child-process exit before pointer replacement (73), and immediately
  after replacement (74), followed by recovery and unchanged history bytes.
  The latter exits before the caller's directory fsync: this proves process
  interruption handling, not power-loss durability.
- Changed predecessor, wrong decoder/producer, missing originals, source/resource
  refusal, source or policy mutation during advice, quota exhaustion, history
  failure and missing publication confirmation.
- Failed or disabled history collection preserves preceding references while
  reporting ingestion separately from availability.

## Remaining integration and operational gates

This is a callable worker step, not an installed fast-observation route. The
existing component worker/launcher has not been switched to invoke it. Original
acquisition, selected/executing decoder qualification, configuration custody,
durable readiness/claiming/recovery, admission scheduling and bounded cadence
still require integration with the existing owner. Preserving a forecast capture
before computation is qualified separately; rebinding a forecast whose
publication predecessor changes during computation remains refused.

Forward/rollback packages must both understand observation storage and preserve
its dependencies. Immutable packaging, actual-input qualification, current-source
selection, live consumer continuity, natural operation and the remaining full
S00-S22/Q01-Q34/H01-H06/G0-G7 acceptance remain open. No production source, state,
history, release selection, service, timer, memory limit or equipment changed.

Subsequent source integration adds an explicit mode of the same component worker;
see `household-state-observation-acquisition-20261105.md`. That later software
qualification does not install or schedule the mode in production.
