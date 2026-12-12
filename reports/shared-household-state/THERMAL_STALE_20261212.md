# Partial forecast delivery on HOME, December 12

## Natural issue

The 20:25:15 UTC issue carried both thermal products from the selected
model. The 20:30:15 issue published fresh weather detail, PV, demand
and storage. Its thermal preparation failed during the first receipt
check in retain_thermal_result. The writer recorded
thermal_initial_receipt_expired for bundle 319b51b8e8aa.

The private check verified SHA-256 on the retained forecast inputs
and their thermal capsule, then compared each last grid receipt with
the frozen current reading. The air receipt from 20:28:44.497792 expired
at 20:30:44.497792, 29.497792 seconds after issue. The outdoor and mass
receipts were valid until 20:31:36.422117 and 20:31:39.550600, both
later than the writer's terminal record at 20:31:26.041982. Only air
could have triggered this check. The station observer later recorded a
new indoor receipt at 20:30:44.560028. That receipt postdates the
20:29:58.448816 input cutoff. It cannot replace the frozen receipt.

## Consumer observation

At 20:32:20 UTC the household state and openHAB projection agreed on
the current bundle, state and deadline. Daily, hourly, energy and
storage presentations were available until 20:45:15. Both current
thermal rows were unavailable with no points. The thermal detail
returned the prior bundle 215ef2c7b056 with status stale. Its origin
20:25:15 and deadline 20:40:15 matched an earlier independent live
readback. The underlying prior issue had time left, but the detail
already signaled the missing update. Automatic actuation was false.

The original observer expected an unavailable detail, so its capture
condition did not match. A separate read-only check explicitly required
a stale detail from a distinct earlier bundle, then bound its original
clocks and the failure to retained evidence. The original observer
continues unchanged. No chart outage is established by this observation.
The cause of the time spent before the receipt check is still unmeasured.

## Scope

No service, limit, UI, input, freshness rule or model changed during
this check. Evidence stays private in partial-watch-20261212, including
the terminal writer result, stale.py, bind-stale.py and the delivery
record, with comparison to learner-memory-20261212/live. This is an API
and openHAB verification. No browser rendering claim follows.

## Natural recovery

The next issue at 20:35:15 UTC restored both thermal products from
artifact 6f351b337425. Two early checks at 20:36:15 and 20:36:22
did not verify end-to-end delivery. The second encountered a
presentation bundle mismatch. By 20:36:29 all five views, the root
and openHAB carried 7f775147843d. The full confirmation at 20:36:35
verified the retained source, model, household API, projection,
presentations and advice with the original 20:50:15 deadline.
The measurements do not identify the first instant of convergence.
