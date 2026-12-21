# Battery evidence after a polling interruption

A timer can publish a valid heartbeat from an older pair. If that pair
has at most 60 seconds of validity left, the next ordinary heartbeat may
arrive after expiry even when both polls have already resumed.

The observer now publishes early when the last valid receipt was in that
condition and a qualified pair advances the deadline beyond a full
heartbeat from now. The deadline remains the earlier input clock plus
120 seconds. A single returning stream cannot extend an expired pair.
The ordinary heartbeat, change notifications, health checks and alarm
thresholds remain unchanged. True interruptions can still produce gaps.

## Verification and rollout

Run the atomic observer suite in tests/openhab/bms-soc-evidence.test.js.
It exercises both input orders and one-sided recovery using synthetic
events in a VM. Never inject those events into openHAB.

Coordinate activation with a planned observer cache reset. Replacing
the script can start a new stream epoch. Battery comparisons that span
the boundary lose eligibility for horizons up to 72 hours. Preserve
their exclusion and the original data.

1. Save the live hex_bms_soc_evidence rule definition and verify its
   enabled state, triggers, sole action and prior script against source.
   Stop on drift. Check independent equipment owners are idle.
2. In the maintenance window replace only the observer action script
   with openhab/rules/bms-soc-evidence.js. Preserve all other fields.
3. Read the definition back and verify natural raw and scale updates,
   fresh valid evidence, correct deadline and subsequent heartbeat.
   Follow the cache restart qualification from September 20. Check
   the downstream alarm and next projection without commanding devices.
4. To roll back, verify the installed definition still matches the
   candidate, restore the saved definition and repeat the natural checks.
   A rollback may start another epoch. Do not reuse a previous epoch.
