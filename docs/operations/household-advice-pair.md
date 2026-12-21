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

## Publishing through withdrawal in a disposable store

After the read-only chain checks, rebuild a prospective withdrawal using
the forward package as its predecessor. Preserve its historical scoring
routes and include the forward stage itself. Verify the original model,
configuration, common capture and observation options against that stage.
A sibling prepared against the installed predecessor lacks this additional
route. Its live file comparisons also predate the forward installation.

Run the following test under the admitted launcher with network isolation,
the three stage directories mounted read-only, and TMPDIR pointing to an
empty, writable private scratch directory. Use the selected interpreter.
Supply the external deployment SHA-256 pins from the qualification receipts.

    "$py" -IB scripts/rehearse-household-advice-chain.py \
        --installed "$installed/final" "$installed_pin" \
        --forward "$forward/final" "$forward_pin" \
        --withdrawal "$withdrawal/final" "$withdrawal_pin"

The tool creates its own temporary store. Each process loads the pinned
stage Python files and uses the repository's synthetic full forecast.
The installed and forward sources each publish once. The installed reader
must refuse the expanded receipt. Another forward process exits immediately
before pointer replacement. Withdrawal then publishes against the previous
confirmed head and forward resumes. A stale write must fail after every
publication. The interrupted advice must remain readable and unconfirmed.
Finally withdrawal verifies the full confirmed chain and must reject a
damaged historical advice confirmation with a sound current pointer.

This is a migration-specific negative control for an incompatible installed
reader. It will fail after the compatible reader becomes the incumbent.
The test does not install services or test equipment. Repeat the managed
preflight with actual service files and current archive membership before
any live withdrawal. Never install the rehearsal output or reuse an old
selector packet.

## HOME deployment on December 20, 2026

The managed switch completed at 23:23:02 MST. Serving revision ee16127f
and controller 15dd2c50 selected the expanded receipt reader. The earlier
16-file reader is now historical. The compatible withdrawal sources are
d18c2c23 and controller c6089665. The configured thermal model and the
independent scoring command remained unchanged. No equipment permissions
changed. The release restored all eight managed triggers. The retained
23:20:15 issue kept its original 23:35:15 expiry across the switch.

At generation 25052 the presentation explained that the old thermal
forecast had a different configuration. Generation 25053 delivered the
23:25:15 issue. Its original capture, preparation, confirmed bundle,
five forecast projections and openHAB agreed. Both readers reproduced
both generations, the previous 16-file receipt and the UI transition.
Neither generation contained an action candidate. This evidence covers
server presentations and receipt continuity. It does not establish user
interaction, equipment response or long-term predictive performance.

HOME retains private evidence in the advice-chain-20261220.CYlB38Lc
artifact directory. Use its README for custody and withdrawal instructions.
Recompute live selections and historical scoring membership before any
future change. The original switch and its prepared selectors are spent.

## Rehearse withdrawal against a confirmed forward issue

Use this additional check when the difference between writers is limited
to explaining withheld thermal comparisons. Run on a read-only mount
under the existing admission launcher with no network, a single numerical
thread and the selected Python environment.

    "$python" -IB scripts/check-advice-withdrawal.py \
        --forward "$forward/final" "$forward_pin" \
        --withdrawal "$withdrawal/final" "$withdrawal_pin" \
        --store "$shared_store" --head "$confirmed_state_id" --count 9

Use 1–12 consecutive confirmed forward publications per call. Continue
from the returned predecessor only while it still belongs to the same
forward release. Keep output private. Each reader verifies the actual
state, advice, predecessor and receipt. Each writer then uses the original
policy, snapshots, predecessor report and evaluation time. The withdrawal
may omit only the thermal configuration or sensor identity explanation.
It must reproduce the suggestions, energy outlook, deadlines, and every
other reason exactly. A thermal recommendation during either transition
fails the check.

Both readers must replay the same unissued alternative, including the
withdrawal revision and recomputed report, state and evidence identities.
Each alternative starts independently at the actual predecessor. This
checks a single possible withdrawal at each publication. Use the isolated
publication rehearsal above for consecutive writes, interruption and
recovery. Never import the alternatives into history.

On December 21, HOME checked generations 25052 through 25069 across ten
forecast bundles with the installed forward and staged withdrawal
packages. Both readers reproduced all 18 originals and agreed on the
18 unissued alternatives. Only generation 25052 omitted the configuration
explanation under withdrawal. Both withheld the thermal comparison there.
The subsequent 17 reports each retained a suggestion. A changed digest,
the older incompatible 9a9b1869 package and a 13-record request were
refused. No live ownership switch occurred. Private evidence is in
advice-transition-check-20261221.
