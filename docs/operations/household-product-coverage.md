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
