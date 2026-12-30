# October 31 audit repairs

## Why

Repair findings F01–F07 in the October31 audit while preserving current user
presentation, OpenHAB task ownership, immutable forecasts, resource limits and
unrelated dirty sources.

## What Changes

- Suppress expired/failed-read advice in the primary text-only header.
- Correct source modes without weakening lifecycle guards; verify real refresh.
- Profile and repair scoring under its original full workload/deadline.
- Honor existing OpenHAB task ownership; do not request a duplicate task profile.
- Align presentation tests and bound owned fixture startup/teardown and discovery.
- Reconcile deployed UI/advisory sources in this isolated branch and publish the
  qualified source, separately from immutable runtime deployment.

## Acceptance

See [advice freshness and scheduling ownership](acceptance-household-advice-freshness.md).

## Impact

UI/advice/scoring code, tests, source publication and qualified deployments.
No equipment actuation, resource-limit increases or fabricated task approvals.
