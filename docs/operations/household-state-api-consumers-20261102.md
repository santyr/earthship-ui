# Declared weather and Item API consumers

The bounded source trace at 2026-11-02 00:43:54 UTC distinguishes route definitions,
observation consumers and declared clients. Twelve exact source/configuration
files, 103,238 bytes, and four effective system-service declarations are retained
privately under `artifacts/shared-api-consumers-20261102.local/`. All twelve live
files and retained originals were independently rehashed after capture. The
collector's exact source hash and selected-writer source comparison are in
`REVIEW.json`; `LATEST.json` identifies the original capture and its byte hash.
No application, API route, notification, payment or equipment path was invoked.

## Actual declarations and migration decisions

| Surface | Evidence | Decision |
| --- | --- | --- |
| Legacy middleware | Installed `lightning_goats.service` selects `/home/sat/bin/middleware`, whose source contains a weather read for informational messages. Service is disabled/inactive, PID zero. | Preserve original source and disabled state. Editing it would not migrate a demonstrated live reader; do not invoke the message loop. |
| Project gateway and canaries | Three installed gateway/held-canary services are disabled/inactive, PID zero. Retained configuration and Rust source name the existing observation endpoint. | Preserve original configuration and holds. Source checkout does not prove installed native binary identity or active callers; no gateway was started or changed. |
| Native measurement readers | `household/measured_weather.py` and `weather_learning/rain_runtime.py` contain native rain/radiation evidence reads. Both candidate files match the selected writer's immutable source bytes. | Preserve actual measurement/evidence paths. Replacing them with predictions would conflate observations and forecasts. Byte presence in an owner root is not actual import-execution proof. |
| Weather receiver and project snapshot export | Previous system capture retains WSGI/radio/export source candidates and their observation-owner boundaries. | Preserve collector/export ownership; no new provider acquisition or second forecast producer was introduced. |
| Generic Item bridge | Captured weather source exposes parameterized Item read/write routes. No concrete forecast-client use was established by this trace. | Retain existing manual/measurement/control transport. Dynamic clients remain an explicit inventory gap; no Item compatibility reader or owner was retired from a negative literal search. |

The initial source search covered Earthship application/backend/scripts, host
receiver/middleware paths, Solar_PV analytics Python and project sources with
historical/dependency/test trees excluded. A subsequent explicit Rust/configuration
review retained the gateway declarations. These scopes do not include every
native binary, container, external browser, remote client or ad-hoc caller.
Absence of a matching literal is not an absence proof. Native gateway executables
were recognized as binaries; source-to-installed-binary mapping remains
unqualified rather than inferred from checkout contents.

## Remaining acceptance

No live competing forecast caller was identified inside this bounded trace;
that does not establish complete API consumer coverage. Remaining work includes
actual generic Item API clients, native/loaded-object and container consumers,
complete import/service attribution and named compatibility expiry/rollback
gates. Only identified forecast consumers should migrate to the shared forecast
object; current observations and manual/owner controls remain distinct. This
advances S00/S19/S21 evidence and changes the next action away from editing
disabled historical gateways. Full requirement acceptance remains open.
