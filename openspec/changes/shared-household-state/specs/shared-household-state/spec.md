# ADDED Requirements

## Requirement: Identified shared state
The system SHALL extend HouseholdSnapshot with typed entity evidence and retain one bounded immutable state, centrally selected forecast and compatible human advice. No new equipment authority is granted.

### Scenario: New current observations
- **WHEN** observations change after forecast issue
- **THEN** the current snapshot advances while the forecast retains its original inputs and clocks; dependent advice is explicitly assessed.

## Requirement: Honest qualification
The system SHALL retain point-in-time evidence, matched chronological evaluation and separate source, deployment, physical, prediction and action-effect status.

### Scenario: Missing shade history
- **WHEN** no confirmed positions exist
- **THEN** action effects remain unsupported and independent energy products remain usable.
