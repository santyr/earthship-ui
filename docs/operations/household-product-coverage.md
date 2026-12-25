# Reviewing confirmed forecast coverage

A confirmed household state can carry an old forecast or omit one product.
Check each required target over the same interval as the overall forecast.
Use the retained confirmation time for each change of state. A product
can contribute only between its own availability and expiry, inside the
forecast lifetime and before the next confirmation. A repeated publication
does not reset the deadline.

## Offline review

Run with the supported backend interpreter, the repository scripts and
openhab/scripts on PYTHONPATH, the matching energy companion, a read-only
archive mount and the HOME job budget. Use a verified ending state ID whose
confirmation is at or after the end of the review. Choose a start and end
with explicit UTC offsets. Pass the existing worker guard.

```python
from review_analytics_lineage import review_confirmations

report = review_confirmations(
    store, ending_state_id, begin=begin, end=end, guard=guard,
    targets=['air_temperature', 'mass_temperature', 'reported_soc',
             'potential_pv', 'household_demand'])
```

The review uses the existing original-state and confirmation reader. It
checks up to 700 consecutive generations for at most one day and up to
64 requested targets. Split a longer review at a confirmed boundary.
Missing edges, broken links, changed originals or invalid confirmations
stop the review. Unknown, absent, ambiguous and inapplicable targets
contribute no coverage. Results contain the boundary state IDs, elapsed
unavailability and gap times. Keep exact results private on HOME. This
measures publication coverage only. Client delivery, radio performance
and numerical accuracy require independent evidence.

## Missed issues and expired forecasts

For a schedule with five minutes between issues, pass `cadence=True`.
Set `begin` to a scheduled origin and `end` to the exclusive boundary
after the final complete slot. Use the actual issue offset, including
seconds. A partial interval or an off-grid origin inside it fails review.
The default review still accepts arbitrary observation times.

The `cadence` section divides elapsed seconds into three categories.
Current-slot time starts when the first usable confirmation for that
origin arrives. Carried time uses an earlier origin that remains valid,
including the normal wait while a new forecast is prepared. Unavailable
time starts on expiry or explicit withdrawal. A physical update cannot
renew a forecast. The three durations sum to the review interval.

`no_timely_issue` lists origins without a usable confirmation before the
next slot. A late confirmation can still contribute carried time. The
maximum first-confirmation delay includes only timely slots. Check the
per-product gaps separately because an available bundle can lack a
specific product. These counts alone cannot explain a missed issue.

### Product cadence

With `cadence=True`, inspect `cadence.by_target` for every requested target.
For each confirmed generation the usable interval starts at the later of
confirmation and product availability. It ends at the earliest of the next
confirmation, product expiry, bundle expiry and review end. A missing or
inapplicable product leaves a gap even when the bundle is current.
For a product, `max_first_confirmation_seconds` includes any wait until
the product itself becomes usable. All timing is relative to the original
bundle issue. A carried product cannot fill a missed issue on this metric.

The December 24 HOME replay covered 43 consecutive five-minute slots
from 17:25:15 through 21:00:15 MST, exclusive of the end. Every slot had
a timely forecast. The 19:05:15 issue lacked thermal inputs. Air and mass
temperature, outdoor temperature and solar radiation each had 310.799392
seconds without coverage. The five selected power, demand and storage
products had continuous coverage. Weather detail remained available on
that issue. A successful dispatch alone cannot establish product coverage.
