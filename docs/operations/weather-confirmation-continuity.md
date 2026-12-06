# Weather forecast continuity monitoring

The existing OpenHAB sanity timer can run a local-only archive audit before
its regular checks. The audit follows retained forecast opportunity
checkpoints and verifies the original readback confirmations and forecast
validity deadlines. Its journal message describes coverage among the
confirmed candidates in the sampled window. A gap is an interval between
confirmed forecast leases. The audit cannot measure browser availability
or detect a gap outside the enclosed intervals. Fewer than two usable
roots reports insufficient evidence.

Stage these files in a new owner-only release directory.

- Copy `openhab/scripts/weather_continuity_monitor.py` as `check.py`.
- Copy `openhab/scripts/household_state_audit.py` and
  `openhab/scripts/household/weather_confirmation_continuity.py` into the
  release directory with their original names. Use the health audit
  command from the intended release if it contains additional audit
  modes.
- Create private `selection.json` from the currently selected
  `household-calibrated-score.service` configuration. Set `source` to the
  script directory beneath its working directory. Set `owner`,
  `archive_journal`, and `archive_intent` to its exact shared state store,
  archive journal, and archive intent digest. Set `reader_digests` to a
  mapping from the four source-relative reader paths to their SHA-256
  digests. Bind `household/state_confirmation.py`,
  `household/state_contracts.py`, `household/forecast_opportunity.py`, and
  `household/packed_archive_rollover.py`.

Test the release with the current immutable reader before selecting it.
Use the existing sanity service's drop-in directory and leave its
timer and main command in place.

```ini
[Service]
ExecStartPre=-/usr/bin/timeout --kill-after=1 12 /usr/bin/python3 -B /absolute/release/check.py
```

After a user daemon reload, verify that the original sanity command and
timer are still selected. Read the next scheduled invocation in the
existing service journal. A successful sample starts with
`Weather continuity`. The normal sanity result follows separately.
The pre-step only logs locally. It does not send a notification.

Before and after each sample, the monitor checks the effective scorer
reader, store, and archive selection against the pinned manifest. A
changed selection reports unavailable until a replacement release has
been qualified. The pre-step failure flag lets the original sanity
check run after an unavailable sample or timeout.

To roll back, remove the added drop-in or restore its saved prior
contents. Reload the user manager and verify that the original sanity
timer remains active and the prior command or pre-step is effective.
