# Daily PV publication and cache dependencies

A read-only source trace verified the actual selected roots for daily-pv-potential,
daily-pv-score and the UI against the current service definitions. Thirteen
selected source files and the current daily view were retained privately. The
view is component daily schema v4, ten dates, generated 05:46:05.909313 UTC and
original expiry 07:16:05.909313 UTC. Reading it did not renew expiry or qualify
its forecasts. Its original body digest is
ce116b1c99202e13f8645b3f8d14754e1460936cf49e5648b4e26f5e0f94097b.

The daily publisher retains native five-minute per-local-day geometry, evaluates
extended component PV windows, writes original receipts, publishes a separate
public daily cache and then records confirmed emissions. The daily scorer reads
those actual published receipts/emissions and original constituent power; its
historical scores are not replaceable with current shared-state values. It also
publishes a separate historical performance view. No scoring or provider job was
invoked for this trace, and these sources were not executed.

The selected shared UI does not request the independent daily-PV endpoints in
its ordinary browser audits. Home suppresses separate daily PV values in shared
mode and Weather sets showPv false. Existing dailyPvState/DailyForecast and
PvPotentialAccuracy source remains conditional or unmounted legacy capability;
source presence alone is not an operational invocation. The existing daily PV
and performance HTTP routes still exist. Unknown external callers cannot be
inferred absent from a six-page audit.

A second concrete dependency is GET /api/terrain-daylight. Its fixed bounded
subprocess reads original full-local-day geometry from the daily PV geometry
cache and the selected horizon; it does not acquire native positions or invoke
the PV forecast kernel. The service explicitly selects a separate daylight
source through EARTHSHIP_UI_SOLAR_ROOT. The executing reader's source digest is
1b15fc6b964a5639459155f4230794cca99e0682109c7ca993af8715d0fc5ee2,
and selected horizon digest is
07facf1033dacb27aac1daf4c864d645ef4b6c0a0ffdc257b3f39d25ae4dee5e.
The packaged reader was retained as source evidence but is not treated as the
executing authority. Shared mode was verified from the explicit service flag.

The existing shared remaining-day potential product already clips declared
constant-power native steps at the exact local boundary and withholds a whole
remaining-day result when coverage ends too early (including a 25-hour fallback
day). It must not be relabeled as a qualified ten-day forecast or substituted for
the daily scorer's different confirmed publication population. Consolidation
requires actual same-bundle daily coverage/scorer handoff plus an explicit
geometry cache owner and reader qualification, preserving original clocks,
source/model/horizon pins, independent historical scores and source reversal.

The retirement registry now names these concrete consumers and removal gates.
No daily service was disabled, no new owner introduced, no output rewritten and
no archive/source deleted. This trace covers this path; full imported, dynamic,
API/artifact and backend consumer inventory remains incomplete. Evidence is
artifacts/shared-daily-pv-consumers-20261101.local/: TRACE.json,
RESOLVED_TRACE.json, retained originals and ORIGINAL_DAILY_VIEW.json.
