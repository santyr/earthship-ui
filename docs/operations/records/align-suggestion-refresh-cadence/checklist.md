# Suggestion refresh cadence checklist

- [x] 1. Verify live generation, UI transport and real expiry behavior; retain existing five-minute generation and source clocks.
- [x] 2. Implement shared five-minute refresh with immediate publication, opening/reconnect and human-record updates, with cleanup and bounded reads.
- [x] 3. Retain and display original issue age and stale status on expiry or update failure without offering expired actions.
- [x] 4. Verify affected behavior with meaningful client/server/UI regressions, build and resource-bounded checks.
- [x] 5. Deploy the exact qualified UI release, verify live stream/API/tablet behavior and record rollback/source identities.
