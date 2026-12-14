# Auditing shared thermal dependencies

Both the retention audit and the archive planner call the thermal retention reader. The existing owner selection, catalog checks, observation timestamps, original-byte checks and nonblocking owner lease still apply. Every retained score revision contributes dependencies, including revisions outside the active seven-day score index. No result from this reader alone authorizes collection, equipment actions or a model change.

## Reading proofs

Use `shared_thermal_retention.query_count(proof)` after validation. Small proofs through 256 distinct queries retain their original v1 shape. Older v1 proofs with larger inline sets remain readable. New larger sets use v2 and carry `external_query_pages`. Each descriptor records the SHA-256 digest, row count and canonical byte count for one ordered page. The records consist of the original absolute query filename, source digest and file signature. Treat all evidence and reports as private.

Capture reads the original references under the existing owner lease. An ephemeral SQLite table deduplicates exact matches, rejects conflicting references and orders filenames before hashing. Only one page of query records needs to be assembled for hashing. Every query still counts toward the aggregate archive byte budget once. On subsequent validation the reader uses the score files bound in the proof to reconstruct the query inventory, checks the files' contents and signatures, and compares the complete manifest. Discarding temporary files after capture is expected. Preserve the original compressed scores and every referenced query. A page digest cannot substitute for an original.

Pass an absolute, resolved `report` directory to `revalidate` when preparing reports. The audit command checks for overlap with every query's parent while streaming through the inventory. It separately checks the evidence owner, lock and configuration directories.

## Resource envelope and rollback

Provide a private writable scratch location outside the evidence tree. The transient database uses a 2 MiB page cache and at most 65,536 pages of 4 KiB, plus SQLite bookkeeping. The manifest admits 512 pages of up to 256 paths each, with a 2 MiB canonical limit per page. The aggregate archive byte limit, score directory limit, per-score limits and deadlines remain enforced. Failure to read a file, allocate scratch, finish a scan or prove exact agreement invalidates the audit. Never drop rows to obtain a smaller proof.

Run the focused tests with the household Python environment from `openhab/scripts`.

    python -m pytest -q test_household_paged_query_retention.py

This is an audit-only change. No live archive conversion is required. To roll back, restore the previous audit revision and retain the v2 reader alongside any v2 proofs. The previous reader can only recapture inventories that fit its legacy limits. A later audit uses a new assessment time and may report a different set.
