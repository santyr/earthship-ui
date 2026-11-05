# Registered rule-source custody, November 4

## Current capture

GET-only observations completed at `2026-11-05T00:55:29.887053+00:00`
(November 4 in America/Denver). The private evidence directory is
`artifacts/shared-rule-source-current-20261104.local/` in the original checkout.
`CAPTURE.json` binds the before/after raw REST records, actual observation clocks,
the installed file namespace, file bytes and filesystem signatures. All 44 rule
records and 467 reduced Item metadata records have identical before/after bytes.
The 11 literal JavaScript files total 42,811 bytes; their signatures and namespace
remained stable around these reads. Current native selection also remained stable.
This is a dated optimistic observation, not a continuing lease.

Raw rule and Item capture hashes equal the original inventory's retained bytes.
All 11 file paths and hashes also equal its V2 installed-file capture. Thus the
earlier 39-source analysis has not encountered a changed source epoch in these
observations. Its 113/164 original operation resolutions and 51 unresolved
operations remain source-analysis results, without new runtime qualification.

The capture used existing measured job admission (512–1024 MiB request, 24 tasks,
90-second scope), preserving the 3-GiB host reserve, 6-GiB pool and no-swap rule.
Admission initially deferred and then admitted the single capture. No services,
rules, Items, production source files or equipment were changed. The existing
scoped privileged read was used only for the protected sensor-supervision file.
Item metadata does not include state, physical timestamps or unit qualification.

## Exact function associations

Ten rule records report `configuration.type = application/javascript` and
`configuration.source`, although their actions expose only private handler IDs.
Every reported source includes a comment header. Whole metadata strings therefore
have zero exact function-span matches. The qualified matcher parses the reported
source and requires exactly one function declaration or function expression
statement, permitting comments but refusing additional statements. It preserves
both the full metadata hash and that function's original UTF-16 offsets/hash.
It compares the function text byte-for-byte with Acorn function spans from all
captured files, without evaluating code or rewriting whitespace. Every match is
retained; duplicate text is ambiguous, never resolved by UID or filename guesses.

| Rule UID | Captured file | Function line |
| --- | --- | --- |
| sky-condition-calculator | sky-condition-calculator.js | 15 |
| hex_shade_recommendation_policy | shade-recommendation-policy.js | 96 |
| hex_astro_forecast_context | astro-forecast-context.js | 65 |
| earthship_sensor_supervision | earthship-sensor-supervision.js | 6 |
| hex_south_planter_fan | south-planter-fan.js | 68 |
| temp-highlow-24h | temperature-highlow-24h.js | 9 |
| update_days_until_season | update_days_until_season.js | 10 |
| UpdateBatteryIcon | battery-icon.js | 9 |
| hex_btc_24h_change | bitcoin-24h-change.js | 9 |
| hex_bedroom_temperature | bedroom-temperature.js | 51 |

All ten have one exact function span. The other 34 rule configurations do not
expose supported source metadata through this field; that says nothing about
their separately captured action scripts. All 11 files parsed successfully.
`ASSOCIATIONS.json` retains the initial whole-string result;
`ASSOCIATIONS_V2.json` contains the qualified function extraction and source pins.

## Method qualification and remaining acceptance

`scripts/test-household-rule-sources.mjs` passes 11 checks under normal admission.
Checks cover duplicate spans within/across files, comments and string literals,
whitespace differences, UTF-16 offsets, metadata headers, extra statements,
parse failures, unsupported sources, duplicate/oversized inputs and a target-code
nonexecution sentinel. Input limits are 4,096 rules, 128 files, 512 KiB per source,
4 MiB aggregate file text and 8 MiB registered text. AST traversal is capped at
200,000 nodes and retained matches at 4,096; exhaustion refuses the report.
Parse failures explicitly prevent a complete source inventory.

Exact text identifies an association in this captured source set, not the source
module that created a loaded function, compiled bytecode, captured constant or
helper values, execution of an event, consumer migration or retirement safety.
Reports explicitly leave callback execution, module closures and retirement
eligibility false. Loaded namespace/closure custody and actual event-to-consumer
qualification remain required. This evidence does not authorize the separately
pending live controller rehearsal or close any broad S00–S22 gate.
