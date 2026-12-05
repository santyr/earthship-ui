# Numbered T-Echo sensors on HOME

## T-Echo 1 input

`t-echo-1` identifies the device independently of where it is placed. Its
display label is **T-Echo 1** and its Item prefix is `TEcho_1_`.

The commissioned device in Earthship Observations sends LoRaWAN Class A
environment uplinks on FPort 10. Its ChirpStack profile specifies 900 s.
ChirpStack publishes the decoded event on the device-specific topic
`application/<applicationId>/device/<devEui>/event/up`. The commissioned
identifiers are configured in `/etc/openhab/things/earthship-techo.things`
and its transform on HOME.
The existing openHAB Generic MQTT channel
`mqtt:topic:959f210d5e:earthship_techo:environment` uses
`/etc/openhab/transform/earthship-techo-environment.js` to verify the application,
DevEUI, port, environment schema version and validity bits. It exposes only
scalar telemetry in `Earthship_Techo_Environment`. Raw JSON and survey
messages or coordinates are filtered before any openHAB Item update.

The legacy `earthship_techo_environment` rule still consumes this Item and
publishes the existing `Earthship_*` readings and per-field freshness. The
numbered rule consumes the same Item updates and uses the exact linked
channel's original openHAB `ItemStateEvent`. That event retains the channel
source and is available on every received update. The numbered rule shares
the existing MQTT subscription. Item updates from other sources, including
persistence restoration, do not create new receipts.
[openHAB 5.2.3 event factory](https://github.com/openhab/openhab-core/blob/5.2.3/bundles/org.openhab.core/src/main/java/org/openhab/core/items/events/ItemEventFactory.java#L129-L146)

This retained sample was matched to the authenticated ChirpStack event with
the same timestamp in the producer's `event.time`.

```text
TECHO_ENV|1796488857763|35.12|21.57|79202|3681
```

| Member of `gTEcho / gTEcho_1` | Type | Source or sample value |
| --- | --- | --- |
| `TEcho_1_Temperature` | Number:Temperature | First decimal, `temperatureC`, 35.12 °C |
| `TEcho_1_Humidity` | Number:Dimensionless | Second decimal, `relativeHumidityPct`, 21.57 % |
| `TEcho_1_Pressure` | Number:Pressure | `stationPressurePa` divided by 100, 792.02 hPa absolute |
| `TEcho_1_BatteryVoltage` | Number:ElectricPotential | `batteryMv` divided by 1000, 3.681 V |
| `TEcho_1_SampleTime` | DateTime | ChirpStack event time in Unix milliseconds, 2026-12-05T16:40:57.763Z |
| `TEcho_1_LastSeen` | DateTime | HOME receipt time of the most recent accepted new sample |
| `TEcho_1_Online` | Switch | ON until the sample deadline, then OFF |

ChirpStack's network event clock supplies SampleTime. The device payload
contains no wall clock. HOME and ChirpStack use the HOME host clock, so a
timestamp ahead of receipt time is rejected. The rule writes unambiguous UTC
instants and MainUI uses native DateTime display in the configured
`America/Denver` zone. The retained example was 09:40:57.763 MST.

The parser trims each of exactly six pipe-delimited fields and validates the
whole sample before posting updates. Explicitly blank sensor fields denote
absent readings and retain the last good values. At least one sensor field
must be present. Values outside the decoder's bounds, duplicate timestamps,
and older timestamps are ignored. Diagnostic messages omit payloads and are
limited to one per reason per minute.

The per-device deadline is sample time plus reporting interval times the
configured number of missed intervals. T-Echo 1 uses 900 s × 3 = 45 min.
Transit time counts against the deadline. A packet already past its deadline
cannot renew status. The rule schedules one expiry timer per device and
reassesses persisted SampleTime and LastSeen after openHAB startup. A retained
raw sample can establish the ordering watermark on load. It cannot create a
receipt or start freshness. Values remain visible after expiry, and the page
shows the device as Offline. Current JDBC `everyChange, restoreOnStartup`
covers these Items under its default wildcard. Readings report units natively
and humidity is stored and presented as percent, so 21.57% is 21.57 in that unit.

## Installation and readback

The new provider files are
`openhab/file-config/items/techo-numbered.items` and
`openhab/file-config/automation/js/techo-numbered.js`. Install to
`/etc/openhab/items/techo-numbered.items` and
`/etc/openhab/automation/js/techo-numbered.js`, Items first, using
`install -o openhab -g openhab -m 0644`. Allow the Items to load before
installing the rule. Confirm the group and both `techo_numbered_*` rules in
the existing provider before observing a real uplink. No service restart is
needed for the file install.

The card on openHAB **LoRaWAN → Project sensors** reads these numbered Items
and identifies the device independently of the legacy observation service's
inventory. The page fragment is
`openhab/file-config/managed-exceptions/lorawan.json`.
On HOME, `python3 openhab/scripts/lorawan_techo_page.py install` uses the
existing local authenticated path and changes only that card.
Run it with `verify` to check the stored card against the fragment.

Run `npx vitest run tests/openhab/techo-numbered-rule.test.js` for controlled
clock, conversions, partial readings, rejection, replay, silence, restart,
recovery and interleaved-source checks. These tests do not contact HOME or
publish synthetic telemetry to production history.

## Example for adding T-Echo 2

1. Commission the actual second device and verify its cadence, DevEUI and
   environment decode. Give it an identity-filtered channel and its own
   normalized String Item, for example `Earthship_Techo_2_Environment`.
   The normalized payload has no identity field. A shared feed needs verified
   sender metadata before routing or separate verified upstream feeds.
2. In `DEVICES` add `Earthship_Techo_2_Environment: {id: 't-echo-2',
   prefix: 'TEcho_2_', channel: '<actual channel UID>', intervalSeconds: 900,
   missedIntervals: 3}`, using the actual interval.
3. Declare `gTEcho_2 "T-Echo 2" (gTEcho)` and the seven corresponding
   `TEcho_2_*` members with the same native types and metadata. If needed, add
   a read-only LoRaWAN card for those Items. The trigger list, ordering and
   expiry are driven by the mapping and stay independent of T-Echo 1.
4. Verify a real packet updates only the intended numbered Items. Update the
   documented source mapping and display label if necessary. Moving either
   device needs no identity or Item changes.

## Rollback on HOME

Run `python3 openhab/scripts/lorawan_techo_page.py remove` to remove the exact
card while preserving the rest of the current page. If a later edit changed
the card, use the MainUI editor to remove only the T-Echo 1 card. Move the two
installed `techo-numbered` files to an owner-only folder outside the openHAB
watched paths, rule first, then Items. Confirm the numbered rules, groups and
Items are no longer registered, and verify the existing raw Item and
`Earthship_*` consumers still work. Leave existing JDBC history intact.
