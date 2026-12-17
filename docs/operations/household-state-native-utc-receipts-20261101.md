# Native publication receipt verification across the DST fold

The first forecast failures after normal retraining began at 07:00 UTC, Denver's
first 1 AM hour on November 1. Geometry preparation succeeded and the configured
Python 3.12 interpreter was correct. Looking across the managed child journal,
rather than only the parent service unit, found publication and withdrawal
refusals at the exact-persisted-receipt check. Original numeric captures existed;
their actual JDBC rows matched the retained outputs exactly. No mathematical
model regression is established by these failures.

Read-only REST checks returned no rows for fixed narrow windows even long after
commit. A broader window beginning before the ambiguous hour returned the exact
original rows. Equivalent UTC-Z and explicit early-fold offsets did not fix the
narrow REST query. The actual tables item0665 and item0610 use timestamp with time
zone, and direct UTC queries returned the correct original instants. In a
read-only transaction with a session-local Denver timezone, offset-free local
bounds returned zero while exact UTC bounds returned one original row. No stored
time, global timezone, database schema or persistence setting was changed.

Upstream JDBC source formats filters as local SQL literals without offsets:
https://raw.githubusercontent.com/openhab/openhab-addons/main/bundles/org.openhab.persistence.jdbc/src/main/java/org/openhab/persistence/jdbc/internal/db/JdbcBaseDAO.java
This corroborates the observed fold predicate behavior; the upstream main source
is not asserted to be a byte-pinned copy of the installed addon. REST paging was
also checked read-only: it returns ascending history, not a bounded latest-row
alternative. No broad/paginated fallback was deployed.

The final repair belongs to the existing cycle adapter, not a fitted-model
runtime. LazyForecastBackend routes receipt verification to a fixed two-Item
reader in household_cycle_sources.py. It reuses the existing private restricted
weather_temperature_reader connection, with read-only repeatable-read
transactions, explicit UTC-aware SQL parameters, fixed Item/table mapping,
32-row and original byte/request/deadline bounds. The two-minute qualification
window and native two-attempt retry remain unchanged. It returns the actual
stored state and original millisecond timestamp; duplicates, naive/wrong-fold
timestamps, missing/oversized rows and mapping mismatch cannot establish delivery.
No PUT acceptance or current Item value substitutes for a persisted receipt.

Only SELECT(time,value) on the two fixed publication tables was granted to that
existing reader. All four column grants were previously absent; readback confirms
no INSERT/UPDATE/DELETE rights. No credential, role, schema or writer permission
was added. Exact permission reversal is REVOKE SELECT(time,value) ON
public.item0665,public.item0610 FROM weather_temperature_reader, after reverting
the receipt reader through the guarded source lifecycle if needed.

The first prototype changed model-bound transport sources. It was retained
privately and not deployed. The final cycle-only implementation leaves all 81
protected and 19 native fitted-runtime sources byte-identical. Eighty-seven
affected integration checks passed, plus 33 isolated native checks. The relocated
routing fixture was repaired to load its genuine verified helpers/decoder with
explicit non-writable modes; source-path and source-drift guards remained enabled.
Initial disposable fixture/signing failures remain distinct from passing checks.
The actual restricted-role read reproduced the original first-fold receipt
byte-for-byte; no old failed delivery was retroactively marked successful.

Isolated source c4636ad3e33e8ec2a213f1c74ede61f985e054fb staged 480 sources under
the existing 480 bound. It preserves the exact selected fitted candidate,
mathematical runtime, forecast configuration and model-verification receipt,
retaining all 35 historical stages. Guarded source-only family activation completed
with deployment 4e14ef196609d8fcd015285512f73573877219b8740a9b1b4450119b8e8f81b2.
The existing timers were preserved and no forecast service manually restarted.
Natural forecast execution succeeded at 07:40:42 UTC for original issue
07:40:15 UTC. Both persisted thermal Items match the retained original capture
and delivery, including actual database timestamps. The calibrated energy run
finished at 07:41:15 and native scoring at 07:41:25, both successfully. The
committed nine-product shared state, served state and daily API agree on bundle
and state identity. One calendar date has complete declared coverage. This is
first-fold runtime evidence; sustained continuity remained open at that check.
A successful score service does not establish a newly matured score or skill.

The natural 08:00:15 UTC issue subsequently passed in the second 1 AM hour
(MST), with native service exit 08:00:42, shared publisher exit 08:01:15 and
native scorer exit 08:01:25. Both actual persisted thermal Items again match the
original capture/delivery. The nine-product state, served API and daily reader
agree on bundle and root identity. Both DST folds now have actual runtime proof;
longer-term continuity and matured scientific score qualification remain open.
The first second-fold verifier launch used the focused native worktree, which
deliberately lacks shared-state source modules; it failed import before checking.
Running with the actual integration verifier dependencies succeeded, with no
service restart or new forecast. The original failed launch is not a runtime
forecast failure.

Automatic review initially rejected the managed handoff's resource envelope.
Installed evidence established that normal native maintenance already uses
512–2048 MiB/48 tasks/1800 seconds; the source-only handoff used the same memory
and tasks with 600 seconds. Review then allowed the identical command with that
evidence. Operational forecast bounds remain 256–512 MiB/24 tasks/90 seconds.
The earlier unscoped invocation failed its resource preflight before activation;
no guard, resource policy or activation retry budget was loosened.

Private evidence is artifacts/shared-native-post-training-20261101.local/:
PERSISTENCE_CAPTURE.json, original Item/history bodies, NATURAL_RECEIPT_TIMING.json,
prototype-model-bound-transport/, CYCLE_UTC_READER_LIVE_VERIFICATION.json,
UTC_READER_PERMISSION.json, INSTALLED_RESOURCE_PROFILES.json,
source-only-staging/STAGING_REPORT.json, SOURCE_ACTIVATION_READBACK.json,
MODEL_PRESERVATION.json and NATURAL_RECOVERY_VERIFICATION.json, with retained
NATURAL_DELIVERY.json, NATURAL_SHARED_STATE.json and NATURAL_DAILY_VIEW.json.
The separate second-fold originals and verification have SECOND_FOLD_ prefixes.
Full-plan inventory, extended products, action effects, learning and retirement
acceptance remain open.


## Follow-up user time-change check, 14:57 UTC

The host is still America/Denver with NTP synchronized and the correct -07:00
MST offset. Current live shared/daily API timestamps and the next local-midnight
boundary agree (November 2 at 07:00 UTC). The live UI's displayed 7:57 AM matched
the browser's Denver clock. A separate read-only browser clock fixture on the
actual selected UI moved 07:59:59.602 UTC / 1:59 AM MDT to 08:00:01.614 UTC /
1:00 AM MST while preserving Sun, Nov 1. No server time, forecast issue or Item
was changed; zero mutating HTTP requests occurred. Evidence is
artifacts/shared-dst-ui-check-20261101.local/BROWSER.json. This is a browser
fixture plus current readback, distinct from the genuine historical fold receipts
above and the separate all-six-page/two-tablet live audits. The transition was
not seamless originally: the documented receipt and scorer query defects were
repaired before those accepted historical runtime proofs.
