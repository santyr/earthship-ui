## ADDED Requirements

### Requirement: Fair bounded outcome allocation
The existing outcome owner SHALL reserve up to eight of its current attempts when mature shared targets are due, without increasing aggregate attempts, service limits or database capacity. It SHALL recover no more than 32 original receipts per pass and SHALL preserve original validation.

#### Scenario: Legacy queue remains saturated
- **WHEN** both legacy and shared mature work are due
- **THEN** shared work receives a bounded reservation and total attempts remain within the original allowance

#### Scenario: No shared targets are due
- **WHEN** shared work is absent, immature or deferred
- **THEN** legacy work retains the full existing allowance
