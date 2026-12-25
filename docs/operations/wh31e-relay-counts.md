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
