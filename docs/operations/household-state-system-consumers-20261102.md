# System-manager consumer declarations

The read-only capture at 2026-11-02 00:33:58–00:34:00 UTC covers 350 installed
or loaded non-template system unit names, resolving to 333 canonical units.
Properties were read in two batches of at most 256 names under the existing
12 MiB capture and managed 256–768 MiB/24-task/90-second limits. Exact original
lists and property output retain aliases and multi-command ordering. This is a
system declaration census, not proof of every unit's transitive consumers.

Name/source matching plus declared trigger closure selected eight candidates.
Sixteen unit/drop-in/environment files and two explicit Python source candidates
were captured. A supplemental non-executing syntax review retained 21 literal
launcher/WSGI/local-import candidate files, 152,661 bytes, and five API route
literals. All requested names independently resolve through the saved property
partitions; every captured definition/source still matches both its live file
and retained original byte pin. Credentials and raw environment/source values
remain in private evidence only.

Evidence: `artifacts/shared-system-consumers-20261102.local/REVIEW.json` identifies
the exact capture, original bytes, collector, supplement and independent verifier
hashes. `VERIFICATION.json` records their final readback. Both earlier partial
captures remain: repeated ExecStart/Pre/Post properties first refused scalar
parsing; quoted/backslash-escaped Names then refused plain splitting. The final
parser preserves ordered command arrays and decodes the observed Names grammar.
No service, app, target import, provider, endpoint or equipment command was run.

## Named owner and compatibility boundaries

| Candidate | Captured role | Disposition and remaining boundary |
| --- | --- | --- |
| `openhab.service` | Active native runtime launched by Karaf. Original environment and optional missing files are recorded. | Preserve Item/rule/manual owners. Native module resolution and actual in-memory readers remain separate from filesystem/REST source captures. |
| `weather.service` | Active Gunicorn WSGI gateway, declared `weather_evidence_wsgi:app` in `/home/sat/bin`. | Retain native temperature/rain/radiation/station ingestion. The source includes generic Item read/write routes; identifying their external clients is still required. No route was invoked. |
| `rtl_weather.service` | Active radio decoder/receiver entrypoint with an explicit literal project-export hook. | Preserve the existing observation collector; no radio acquisition or restart was performed by this census. |
| `lightning-goats-weather.service` | Active loopback observation snapshot export from its separate SQLite database. | Retain that project export and its existing reader/writer boundary; no forecast or household-state replacement is inferred. |
| `mosquitto.service` | Active native MQTT broker. | Preserve transport ownership. Actual subscriptions/native clients were not enumerated by unit declarations. |
| `dooya-blinds.service` | Enabled, inactive at capture; a retained release's console script selects `dooya_openhab.cli`. | Preserve the command owner and original configuration. Inactive/enabled status proves neither commissioning nor absence of manual callers; no start or motor action is authorized by this review. |
| `thermald.service` | Active OS thermal daemon, matched by its name. | Incidental candidate, not an identified household forecast producer. Preserve OS cooling behavior. |
| `nostr-bunker@earthship-operator.service` | Active native signing launcher, matched by instance name. | Preserve identity/communications ownership. The launcher was captured but never executed; no forecast-consumer absence is claimed. |

The supplemental Python syntax contains no literal `Forecast_` or
`Household_State_` reference. This is not a negative consumer proof: the generic
Item API accepts dynamic names, and local source candidates do not establish
actual import resolution. The 108 import occurrences with no local candidate
include ordinary external/stdlib imports; they are not 108 missing packages.
Native launchers and the Dooya console-script import remain explicitly bounded
unresolved paths. No competing owner was retired based on these declarations.

## Remaining acceptance

System cron/ad-hoc/API callers, unmatched-unit transitive readers, native/loaded
objects, actual broker subscriptions, full source/module resolution and named
compatibility retirement gates remain open. The current private owner map adds
this dated system observation while preserving its previous bytes/metadata and
all historical observations. User-manager observations and their original source
identities were not overwritten. This advances S00/S19/S21 inventory; it does not
close those tasks or the full plan.
