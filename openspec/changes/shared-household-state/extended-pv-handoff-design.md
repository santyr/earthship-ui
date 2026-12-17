# Extended selected PV handoff constraints

The selected native calendar input now has one producer and an explicit daily
reader. Full producer retirement still requires one selected extended PV product
inside the existing shared graph, not selecting the daily result beside the
near-term product. The source implementation and private qualification are now recorded in
`docs/operations/household-state-extended-pv-20261101.md`; it is not yet selected
for operational publication.

Preserve the existing selected product's first 24 hours and all load/storage
outputs literally. Any extended suffix must use the same component owner,
physical model/context and original issue. Compile the suffix from the already selected composite weather extended
segment at the original numerical availability cutoff. Preserve the original
near-term segment and retain distinct source lineage. Do not reread a newer
weather source or treat a later daily publication as known at that issue.

The actual 11:35/11:40 native near-term source contains 48 hours, not the full
ten-day packet assumed by the first draft. It cannot cover a complete next
calendar day beyond its rolling 24-hour prefix. FULL_PLAN section 7 explicitly
allows an older extended run and newer short run under one central composite.
The existing CycleWeather already selects and retains both before PV execution;
the extension consumes that existing selection and its literal source original,
with no extra archive selection. This corrects the original draft assumption.

Original native household geometry uses a second-15 grid; the calendar packets
use whole five-minute endpoints. Their reconstruction inputs differ. Do not
silently replace the original near-term grid, mix overlapping native bins or
assert numerical equality between those different inputs. An explicit suffix
can begin exactly at the retained near-term product's end, using original
calendar geometry thereafter. Record that boundary and original sources.

Keep native five-minute intervals for the near-term score population. A bounded
hourly extended suffix may aggregate retained native interval energy exactly;
local-midnight and DST totals must reconcile, without distributing partial-day
energy into unsupported future periods. Retain the original component windows
and source packets outside the bounded public state, with literal references
and full independent replay. Do not raise the existing 576-interval public
product or 512-KiB state limits merely to fit uncompressed ten-day data.

The original component receipt has a 2-MiB bound; a ten-day daily receipt is
about 2.7 MiB. An extended original therefore needs declared bounded custody,
not inline duplication in the short receipt. Integrate its dependencies into
archive accounting, retention and rollback. The replay registry equivalence lifecycle has now qualified and selected 27
canonical authorities plus five exact old-path interpreter aliases. A new
selected publisher must preserve those v3 rows and all historical references;
five slots are available under the unchanged 32-authority bound.

Missing/expired extended support must preserve the qualified near-term product
and explicitly withhold unsupported days. PV/weather horizon is independent of
load, storage and thermal support. Test first-24-hour parity, exact suffix join,
23-/25-hour and midnight sums, original-time/source replay, missing sources,
expiry and unchanged scoring populations before operational selection.
