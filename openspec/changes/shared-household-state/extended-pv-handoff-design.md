# Extended selected PV handoff constraints

The selected native calendar input now has one producer and an explicit daily
reader. Full producer retirement still requires one selected extended PV product
inside the existing shared graph, not selecting the daily result beside the
near-term product. This document records the next implementation constraints; it
is not an implemented or qualified extended forecast.

Preserve the existing selected product's first 24 hours and all load/storage
outputs literally. Any extended suffix must use the same component owner,
physical model/context and original issue. Compile component forcing from the
original source packet at its original availability cutoff. Do not reread a
newer weather source or treat a later daily publication as known at that issue.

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
archive accounting, retention and rollback. The calibrated replay registry is
already at its existing 32-root bound; a new selected publisher needs a verified
authority lifecycle, not arbitrary root removal or a larger bound.

Missing/expired extended support must preserve the qualified near-term product
and explicitly withhold unsupported days. PV/weather horizon is independent of
load, storage and thermal support. Test first-24-hour parity, exact suffix join,
23-/25-hour and midnight sums, original-time/source replay, missing sources,
expiry and unchanged scoring populations before operational selection.
