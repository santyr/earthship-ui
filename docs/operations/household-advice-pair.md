# Checking household advice readers before a paired release

Use `scripts/check-household-advice-pair.py` before changing any issuer of
shared advice receipts. The script reads a fixed confirmed chain, checks
the previous report and advice confirmation, and calls the selected
reader's preparation and replay functions. It never publishes a state or
writes into the archive.

## Procedure

Choose one confirmed head and a count from 1 to 12. Record the head,
source revisions, interpreter, module hashes and launcher limits in the
private review folder. Use the same chain for all runs. Each invocation
must use the existing admitted read-only launcher with network isolation,
a read-only store, and the intended release's `openhab/scripts` first on
PYTHONPATH. Keep each summary in a separate owner-only file outside the
read-only mount via launcher stdout redirection. Run serially and yield
to scheduled work. On HOME the review used 512 MiB, 24 tasks, 35 seconds
per invocation and the original publication headroom checks.

Run this payload in the selected, forward and rollback environments.
Replace the variables with the same absolute verifier path, store, head
and count in each environment.

    "$py" -B -P "$verifier" --store "$store" --head "$head" --count "$count"

Verify that all original and prepared IDs match under the issuing
environment for a homogeneous chain. Confirm each manifest matches the
intended release. A repeated test of one installation cannot establish
compatibility with another. Keep the digest of each summary with its
release evidence. Check each peer by adding the following arguments in
the receiving environment.

    --peer "$writer_summary" --peer-sha256 "$writer_summary_sha256"

Require both new readers to replay the previous issuer's receipts, and
require the proposed forward and rollback readers to replay one another.
Each check reconstructs the other writer's unissued envelope from the
same original data and requires the exact prepared digest before replay.
Status 2 records a refusal by the runtime check. A different report,
missing confirmation, changed predecessor, changed inputs, or other
failure also prevents qualification. Discard incomplete output. Preserve
the original evidence, including a negative result.

A successful comparison covers only the evaluated inputs. The script
requires unchanged reports and deliberately fails if the candidate would
produce a different report. Inspect those changes separately. Exercise
positive action candidates and altered constraints with synthetic tests
outside the production archive. Check changes to the release manifest,
source pins, archive readers, operating resources and paired writer
selection independently before rollout.

## HOME evidence from December 20, 2026

Six consecutive confirmed states covered four forecast bundles. Both
directions between the proposed reader and the withdrawal variant
replayed all six exactly. Both read the selected originals. The installed
16-file reader refused all six 17-file forward envelopes. The extra
entry identifies the protected equipment policy.

The proposed withdrawal variant keeps the expanded reader and capability
checks. It omits the thermal configuration explanations while preserving
battery deadlines. The verification used temporary read-only overlays in
isolated processes. No service or installed artifact changed. No original
in this sample contained a candidate action or a capability registry entry.

Do not fall back to the unmodified 16-file reader once the new format is
published. Revalidate the pair against the actual release directories and a
fresh confirmed chain before switching. Keep the compatible reader on both
sides. The current production selection has no dependency on this verifier.
Reverting the source change removes the tool without touching HOME data.
