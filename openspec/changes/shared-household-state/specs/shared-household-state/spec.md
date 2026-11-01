## ADDED Requirements

### Requirement: Identified shared state
The system SHALL extend HouseholdSnapshot with typed entity evidence and retain one bounded immutable state, centrally selected forecast and compatible human advice. No new equipment authority is granted.

#### Scenario: New current observations
- **WHEN** observations change after forecast issue
- **THEN** the current snapshot advances while the forecast retains its original inputs and clocks; dependent advice is explicitly assessed.

### Requirement: Honest qualification
The system SHALL retain point-in-time evidence, matched chronological evaluation and separate source, deployment, physical, prediction and action-effect status.

#### Scenario: Missing shade history
- **WHEN** no confirmed positions exist
- **THEN** action effects remain unsupported and independent energy products remain usable.

### Requirement: Complete revision-4 acceptance
The implementation SHALL satisfy all S00–S22 exit criteria, Q01–Q34 invariants,
named tests, artifacts and applicable gates in the retained revision-4 package
at `docs/earthship-shared-state-plan-2026-10-26-v4`. Missing physical or scientific
support SHALL remain explicit where the plan permits it; such a status SHALL NOT
substitute for required software, comparative experiments, consumer migration,
observational history, monitoring or retirement.

#### Scenario: Completion audit
- **WHEN** the shared-state implementation is presented as complete
- **THEN** each required task, invariant, named test and deliverable has current
  authoritative execution evidence matching its scope
- **AND** the implementation is a working common computation and learning
  architecture rather than permanently independent producers behind a wrapper.

### Requirement: Retained baseline thermal comparison
Coordinated advice SHALL consume the selected baseline thermal product and original
human preferences for a baseline comfort comparison without invoking another
forecast. This comparison SHALL NOT qualify a physical action effect, approve an
energy reserve/task, renew expiry or override a fresh measured critical alarm.

#### Scenario: Thermal opt-in without energy approval
- **WHEN** the existing thermal comparison is enabled and the selected baseline has a complete available hallway trajectory
- **THEN** advice may describe that original forecast's comfort crossings with explicit scope and timezone while energy approval remains unchanged.

#### Scenario: Unknown intervention effect
- **WHEN** no qualified shade or ventilation action effect is available
- **THEN** the retained baseline has an empty action schedule and no claimed intervention benefit; coupled alternatives remain unavailable until their own evidence and constraints pass.

#### Scenario: Inactive shared comfort policy
- **WHEN** a configured shared comfort policy is pending or expired
- **THEN** this adapter does not silently restore superseded provisional comfort limits.

### Requirement: Original coordinated-advice custody
New retained-baseline advice SHALL have exact bounded private policy/input custody
before the shared pointer is exposed, under the existing archive lock and quota.
Prepared evidence SHALL NOT prove delivery; actual readback SHALL have a separate
confirmation. Replay SHALL use original bytes, runtime and evaluation time.

#### Scenario: Configuration changes after publication
- **WHEN** current preferences differ from the original source
- **THEN** original advice replays from its retained bytes without consuming the changed preferences or renewing expiry.

#### Scenario: Crash before readback confirmation
- **WHEN** a prepared capsule exists but the pointer or confirmation was not completed
- **THEN** it remains unissued; post-publication confirmation loss is reported separately from actual publication.

#### Scenario: Archive admission fails
- **WHEN** combined state, weather and advice custody exceeds the existing budget
- **THEN** publication refuses before advancing the pointer and does not discard originals or increase the quota.
