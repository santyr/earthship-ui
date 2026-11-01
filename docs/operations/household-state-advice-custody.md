# Original policy and coordinated-advice custody

Original custody is operational in selected bba96d6, with natural off/on
publication and exact replay verified. Policies and fitted models are unchanged.
Full shared-state acceptance and real coupled alternatives remain open; see
`household-state-advice-rollout-20261101.md` for current rollout evidence.

The policy reader captures exact bounded source bytes once, retaining its existing
source-change and absent-file guards. A closed private context records read time,
base64 originals and byte hashes, access status and the derived effective policy.
Invalid UTF-8 can be retained as invalid original evidence; an unreadable source
is explicitly unavailable rather than absent or approved. Pure replay rebuilds
the effective policy from those originals and refuses a reidentified context whose
claimed preferences differ from its bytes. Existing two-result reader APIs remain.
No source approval, native observation time, expiry or equipment authority is added.

`state_advice_originals.py` binds the archived state bytes, original advisory,
bundle/input IDs, policy context, predecessor report, candidate scenarios,
capability context and relevant source hashes. Replay requires the original
matching runtime and reconstructs the original report at its original evaluation
time. It neither reads current preferences nor runs a forecast. The private
capsule is bounded to 128 KiB and explicitly `issued: false`; its existence alone
cannot prove delivery. Historical runtime dispatch and original source archives
remain necessary, and a newer source cannot silently stand in for the original.

Under the existing publication lock, quota and disk checks cover the state,
weather custody, advice capsule and confirmation before immutable writes. The
capsule is retained before the state object/current pointer. After actual current
readback, a separate deterministic confirmation marker proves that root readback.
Its root-published timestamp is copied; no new source/freshness clock is invented.
Marker filenames use normal 64-hex identities, preserving the existing hard-link
recovery protocol. Interrupted prepared originals stay unissued. Confirmation
failure after pointer replacement does not relabel successful publication: the
existing worker reports `FAILED_AFTER_PUBLICATION` separately. Its partial/final
paths supply custody only when advice exists, preserving independent no-advice
weather/forecast publication.

`advice-originals` joins the existing aggregate archive inventory, byte/object
quota, shared lock, disk reserve and read-only monitoring. No quota, permanent
service, timer, database or provider access was added. New retained-baseline
publication refuses a missing original context. The other historical publication
interface remains compatible; old objects and receipts are not rewritten.

## Qualification

Initial transaction tests reproduced the missing publication/context path and
unprotected new baseline. An affected run exposed five synthetic worker fixtures
that deliberately contain no advice: custody is now attached only when an advice
object exists, retaining their original workload rather than inventing advice.
Tests cover exact original replay after configuration changes, invalid/unavailable
sources, runtime mismatch, changed effective policy, quota refusal before writes,
source mutation after retention, failure before pointer publication, confirmation
failure afterward, and interrupted confirmation-link recovery without byte changes.
Separate worker fixtures verify successful versus failed confirmation while the
component emission and actual shared publication remain truthful.

At 2026-11-01T03:14:34 UTC a private transaction used actual retained issue
03:10:15 and existing preferences. It preserved every numerical forecast byte,
retained weather originals and advice custody under the same quota, and reopened
an exact confirmed advice replay. The private archive held 23 objects / 2,630,485
bytes; its advice capsule plus marker occupied 3,865 bytes. The transaction took
1.513 seconds under the original 256–768 MiB / 24-task / 90-second wrapper. This
is one measured custody transaction, not a whole-cycle speedup or model-skill claim.
Evidence is in `artifacts/shared-advice-custody-20261101.local/`, including
`PRIVATE_QUALIFICATION.json`, `POLICY_CONTEXT.json`, `ARCHIVE_HEALTH.json` and
`shadow-store/`. No operational store, equipment, model or configuration was
changed; private readback is not natural operational delivery.

Before activation, qualify the complete immutable worker/profile package and
source-version dispatch, exercise a storage-aware rollback, and observe actual
policy/advice publication. Once this new bucket exists operationally, an older
writer that omits it from aggregate accounting is not an adequate rollback owner.
Prepare a compatible storage-aware fallback or equivalent proven quota-preserving
reversal; never delete original capsules or raise limits to bypass that gate.
Dependency-aware lifecycle, mature outcomes and all full-plan gates remain open.

The final affected run passed 105 checks plus eight subtests in 11.37 seconds
under the original 256–768 MiB / 24-task / 90-second wrapper. OpenSpec strict
validation and whitespace checks passed. This verifies source/private behavior,
not operational selection or the full shared-state completion audit.

## Reversible baseline-advice selection

The component worker defaults this new thermal projection off. Explicit
`--shared-baseline-advice` enables it through the common owner; the existing
thermal opt-in and all policy/effect gates still apply. Removing the argument
withdraws only this baseline comparison while the same storage-aware writer
continues counting/retaining every archive bucket and preserving critical alarms.
The selected execution flag is retained and replayed in private capsule v2.
The public state/advisory contracts are unchanged. Capsule v1 remains immutable
and replays through its frozen b7d3710 source, rather than being upgraded silently.

The on/off/on transaction fixture preserves original archive bytes, forecasts,
expiry and confirmations. Explicit-boolean/common-owner checks and fresh critical
charge precedence pass. All 108 affected checks plus eight subtests passed in
11.50 seconds under the unchanged wrapper. Actual cross-source handoff and the
complete immutable publisher/profile qualification remain separate gates.
