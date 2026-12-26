# WH31E receipt diagnostics

The HOME north-wall sensor (193) had a gap across 19:00–19:07 MST on December 21–24, 2026. The second WH31E (223) also went quiet while indoor and outdoor packets continued. Identify which stage lost readings before changing any thresholds.

Use `journalctl -u rtl_weather.service -g 'WH31E window_start='`. Each line covers a five-minute UTC bucket starting at the Unix second shown. The first decoded object in a later bucket flushes the prior summary, including zeros. A missing line is inconclusive. Startup and shutdown buckets may be partial. The clock is local host processing time before forwarding. It does not replace any observation clock.

Each sensor has four counts in order.

1. Decoded JSON objects with matching model and exact integer ID before measurement filtering.
2. Those with an admitted temperature.
3. HTTP attempts after throttling, including packets with only other fields.
4. Attempts returning final HTTP 2xx.

Compare with distinct accepted OpenHAB receipt timestamps for the same interval and adjacent buckets. Retransmissions, transport latency and partial measurements can affect counts. Zero decoded frames cannot distinguish radio interference from transmitter or decoder behavior. Never use counts to extend freshness.

When installing on HOME, preserve the local rtl_433 pulse gate and other host changes. Apply only the diagnostic diff to a copy of the installed script. Run test_rtl_weather_identity.py and test_weather_relay_fields.py against it before replacing the relay. Restart only rtl_weather.service and verify the decoder process and fresh OpenHAB receipts. To roll back, restore the saved pre-change script and restart the same unit.

## Hallway receiver

The same five-minute window also emits a separate WH32B line for the
indoor sensor (Fineoffset-WH32B, integer ID 235). The four fields have
the same meanings. Compare adjacent windows with distinct indoor receipt
times, especially when other sensors still report. The first window after
a restart may be partial. The relay writes a completed window only when
another decoder object arrives. An absent line cannot establish zero frames.
The counter does not change forwarding, timestamps or freshness.

## Distinguishing clock messages from temperature failures

On December 25 from 19:00 through 19:05 MST the relay decoded six frames
from the north wall and eight from Mushrooms. Neither yielded a usable
temperature or an HTTP attempt. In that window the hallway relay had five
successful sends and openHAB retained five distinct hallway receipts and
18 outdoor receipts. The thermal view was stale for the 19:05 issue and
available again at 19:10. Four other forecast views remained available.

The installed rtl_433 25.02 decoder emits the same model name for WH31E
weather and radio clock frames. An offline check of protocol 113 using its
two example packet types verified that only the weather example supplied
temperature. The old counts do not identify the missing frames' type.

A completed window with missing WH31E temperatures now emits one extra
`WH31E_missing` line. For each of the two IDs, the three counts are

* `clock_only` for a nonempty radio clock string with neither temperature nor humidity
* `temp_rejected` for a temperature field that supplied no accepted temperature
* `other` for remaining frames without usable temperature

Their sum should equal decoded minus usable temperature for each ID.
No raw data or clock values are logged by this counter. A clock frame
does not refresh a reading. Keep the original weather and advice deadlines.
Compare the next complete gap against the relay and openHAB receipt counts.
