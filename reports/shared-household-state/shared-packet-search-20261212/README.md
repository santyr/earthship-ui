# Historical packet search, December 12

The 18:37:04 UTC coverage report identified 55 comparisons across 33
distinct clocks with both packet types missing from the selected shared
index. These targets span December 10 at 11:00:15 through December 11
at 21:00:15 UTC. This check asks if an earlier shared score revision
outside that index could supply either measurement.

Using the selected scorer tree and the sealed dated inventory, the
offline reader inspected 3,707 shared energy revisions in 29 batches
in 14.08 seconds. Each compressed payload matched its SHA-256 file
name and the inventory. The scorer's bounded reader decoded the
original issue times. None could reach any of the 33 targets by adding
one of the supported 1, 6, 12 or 24 hour leads. Consequently zero
reports reached full numerical validation and no packet was reused.

This is a dated negative result for this archive family. It does not
establish absence of the underlying meter history. A read through the
original approved measurement path must preserve the actual later
acquisition clock. No new measurements, historical writes, schedule
changes, equipment actions or synthetic timestamps were made.

Eight tests passed. Run test_packet_search.py and then run.py from
the private multiday-reader directory with the selected scorer on
the Python path, read-only original mount, sealed inventory and exact
coverage report. Use the existing resource launcher. A run can yield
between 128-report batches. Keep those private checkpoints together.
The program verifies each digest and its input and code binding before
reuse and refuses to overwrite the final result.
