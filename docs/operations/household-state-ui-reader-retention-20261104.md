# Public-copy reader and archive retention

The selected UI's `/api/household-state` and shared-mode
`/api/daily-pv-potential` read `shared-state/current.json` and its parent metadata.
The first serves the validated original bytes; the second derives its projection
from the same validated envelope. Neither follows archive objects, source
capsules, confirmations, model files or database references. The projection does
not fall back to a legacy PV cache when shared mode is enabled.

This is a physical read boundary, not a declaration that the state's historical
dependencies or explanations can be discarded. Preserve the current envelope
and existing control files. Existing catalog dependencies, feedback/report
references, scoring/training originals and lifecycle rules remain independent
requirements. No collection authority follows from this qualification.

## Qualification

`tests/household-public-copy-retention.test.js` adds eight real-filesystem cases
across both endpoints:

- A complete forecast envelope works with historical archive files absent.
  Instrumented file opens/path checks touch only the current copy and its parent.
- Removing an unrelated archived file after opening the current copy preserves
  the exact response bytes, including all original clocks.
- A concurrent namespace change or atomic pointer replacement refuses the read
  with the fixed unavailable response. A later read recovers without renewing
  or altering the original response clocks.

The new cases plus existing state-server and selected-PV checks passed all 18
tests in 777 ms through the original managed 256–512 MiB/24-task/90-second
launcher. Peak memory was 223,055,872 bytes; memory/task-limit events were zero.
Only temporary fixture files were removed. Production data was untouched.

`SELECTED_READER_CUSTODY.json` in
`artifacts/shared-ui-copy-reader-20261104.local/` binds this test result to the
actual selected `ui-1226a3505f1e` source. All 126 JavaScript source files plus
Vite configuration and package metadata match the tested checkout. The actual
service has shared-state mode enabled. Both live endpoints returned HTTP 200;
the PV response is v5 with provider `selected_household_state`.

The existing deployed reader already implements this boundary. No UI source,
model, service definition, resource cap, timer or hardware setting was changed.

## Remaining coordination

This qualifies these two reads only. Human feedback and explanation identifiers
may need retained originals even though these GET handlers do not open them.
Other UI endpoints and Python/database consumers require their own inventories.
The catalog still retains unknown lifetimes and predecessor dependencies; this
work neither changes those edges nor authorizes pruning.

The selected analytics publisher holds the filesystem reader lock through its
commit/close path. Its process-exit test proves that the file lock releases, but
does not exercise a PostgreSQL COMMIT still executing after client process loss.
The collector view starts a fresh repeatable-read census after obtaining the
exclusive file lock. Qualify that server-side completion boundary before using
this primitive for collection; a released client file descriptor alone is not
evidence that a server-side commit has finished. No collection is enabled today.
