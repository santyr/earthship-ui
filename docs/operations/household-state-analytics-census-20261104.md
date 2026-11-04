# Continuing analytics publication census

The selected `energy-current-forecast-snapshot.service` still uses the immutable
`analytics-bcdb010950e0` release and `--shared-state-store`. Its adapter appends
one `household_shared_state_projection_v1` / `household.shared_state.publication`
marker per captured publication. A historical six-row capsule therefore cannot
represent the continuing database consumer set.

`household/state_analytics_inventory.py` now provides a dedicated SELECT-only
reader. It verifies read-only repeatable-read settings, fetches 16 rows at a
time by increasing database key, validates original marker clocks and projection
wires, and returns a hash manifest only after exhausting that snapshot. Oversized
inventories, malformed markers, changed callback pages, callback failures and
deadline failures do not return a complete manifest. The bound is 16,384 rows;
no existing catalog, snapshot binder, resource or collection limit changed.
The combined inventory/original-binding suite initially passed 38 tests in 1.60 seconds. The final reader also refuses
nonpositive keys instead of omitting them; all 39 checks passed in 1.62 seconds.

Live evidence is under
`artifacts/shared-analytics-census-20261104.local/`. The first combined capture
and original-state verification reached its 80-second deadline. Its partial
pages remain under `capture-20261103T235832Z`, without a completeness manifest.
This is a failed bounded attempt, not complete evidence.

The separate database capture completed at 2026-11-04T00:00:08.439418Z in
0.165 seconds. It retained **575 references across 36 pages** under
`capture-20261104T000008Z`. Census identity:
`15aaff63b4f4cae04c7232d31728a3a346aa6b690b40f0f075d5b593d06ff77a`.
The exact manifest SHA-256 is
`12c334cf9063640d972325c314eaa72aae1202d31981061f79a8bf25d7c64968`.
Projection reproduction from original states is a separate bounded operation
against these frozen pages; the database capture does not claim it.

This is one source/metric at one database snapshot. It is not a continuing
reader lease, complete cross-system consumer inventory, lifecycle assignment,
collector activation, production source deployment, or physical qualification.
Collection remains unauthorized. Later publication references must be protected
by the eventual coordinated publication/retention policy.

The five independent parent verification jobs reproduced all 575 projections
from distinct immutable shared states. Each job remained within the original
90-second managed limit; measured work took 12.13–26.72 seconds per batch.
`capture-20261104T000008Z/PARENT_VERIFICATION.json` binds every page and batch.

The final reader was independently exercised at 00:03:19 UTC. That snapshot has
576 rows in 36 pages and took 0.159 seconds. Its census identity is
`bd7a3f4bbea1b742c6279f153ef20be37a7a8c9951daf4e9f1145d6c9ae84195`, under
`capture-20261104T000319Z`. The later `PARENT_VERIFICATION.json` verifies equality
of all 575 prior database rows, revalidates their original file signatures,
and reproduces the one added projection from its original bytes. Earlier
per-batch byte verification is retained, not relabelled as a simultaneous reread.
The initial reader source is retained as `INVENTORY_CAPTURE_SOURCE.py`.

Complete census-to-catalog binding and protection of subsequent inserts remain
open. These observations do not authorize dropping any unknown consumer or
collecting any archive object.
