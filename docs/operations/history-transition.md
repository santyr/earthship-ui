# Before extending the history catalog

Run the read-only predecessor check in a quiet window with the existing
household job launcher. Use the release Python environment, read-only
filesystem and a bounded deadline. From openhab/scripts supply the verified
installed family’s common capture path and SHA-256 as separate arguments.

    household_history_transition.py CONFIG CONFIG_SHA256

The command expects a full allocation of ledger slots. The last ledger can
still have space. It checks the actual current state against its confirmed
original and then checks the current checkpoint, generation fence, legacy
ledger and retained chain. It holds nonblocking shared leases on the selected
catalog, checkpoint directory and individual ledgers through the retention
read. A writer in progress, pending new events, a newer selection or an
unconfirmed publication may require a fresh inspection during the next quiet
window. Never remove a lock or manufacture a checkpoint to get a result.

The proof proposes one additional segment within the retention reader’s
bound. The digest identifies this observation only. Keep the source revision,
original family, configuration hash, state and evidence together. A change of
any input requires revalidation. The count covers history events. Outcome
updates have independent watermarks. The proof checks the latest checkpoint
and its ancestry. A full archive audit must separately check every retained
scored root and model dependency.

## Rollout and rollback boundaries

* Use the capacity audit for the independent membership, checkpoint, ledger,
  index and filesystem budgets. Qualify storage, pack continuity, time and
  memory on the target before adding a segment.
* Both the observation owner and forecast owner must agree on the same
  catalog, segment allowance and pinned archive. Existing handoff checks
  refuse a bare count edit. No transition command is enabled by this proof.
* Preserve the original active ledger references and catalog hash. Ledger
  publication takes the active ledger references only. The aggregate
  checkpoint across all segments would be the wrong predecessor.
* Only an empty and never-checkpointed successor is reversible with
  reverse_empty_history_catalog. Recheck under writer exclusion. Once
  any checkpoint is issued, including one on an empty ledger, keep the new
  catalog and use an already-qualified compatible writer for recovery.
  Keep all older generations, ledgers, packed membership and manifests.
* This diagnostic needs no rollback on HOME. Stop invoking the operator
  command to remove its workload. It has no service, timer or equipment path.

## Verify the installed pair

Add `--installed` on HOME under the admitted read-only host launcher with
access to the user systemd bus. This reads the selected forecast ExecStart,
checks its stage and deployment identity against the family, reconstructs
the observation schedule and checks each installed and staged unit file
against it before and after the predecessor inspection. It constructs the
two proposed input dictionaries in memory. Only max_segments and
history_max_segments increase by one. The report contains canonical object
identities, not file hashes for a newly installed release. Neither proposed
input is written. No systemd unit is changed.

This does not check every effective unit override or requalify the runtime.
Use the existing family, writer pairing, route, resource and handoff checks
during release preparation. A verified predecessor alone cannot authorize
replacing those checks or changing either installed writer.

## Candidate capacity-only handoff

Managed activation supports three to four or four to five segments, one
step per operation. Both directions require the smaller catalog to be full.
Both stages must already use this same revision and source
manifest. A normal source upgrade must therefore carry these capabilities
with the current segment setting first. Separately qualify the independent
writer and the recovery pair before scheduling any count change.

For a capacity-only operation the sealed activation input needs both
observation schedule references and `capacity_catalog_sha256` from the
verified current predecessor. Use the ordinary lifecycle owner, reservation,
writer pairing, admission and timer checks. Never edit an existing activation
file. No learner or normal successor sets the extra field. The handoff checks
the original fitted model, configuration, source, catalog, membership archive,
and unchanged observation flags. It reconstructs and binds a fresh confirmed
predecessor at handoff preparation and verification. If the state changes
between checks, abandon the stale proposal and prepare from fresh evidence.

Reverting the allowance requires the same paired procedure with the
unchanged smaller head and compatible source. Selecting another ledger
is a separate maintenance operation. Once selected, the smaller reader cannot
open the head. Even before any write, reverse the empty catalog selection
first if the original reversal guards still accept it. After the first
checkpoint or event the recovery writer must support the larger catalog.
No permission to remove history or to control equipment is conveyed.

## Check an existing spare slot

When the installed readers already allow another ledger, use the read-only
command with both flags under the same household launcher and pressure guard.

    household_history_transition.py CONFIG CONFIG_SHA256 --installed --rollover

Mount the source and history read-only and retain access to the user systemd
bus. Use the common capture path and digest from the currently selected
family. This mode requires at least one retained ledger, the current active
ledger and an unassigned slot. It keeps the installed limit and both owner
inputs unchanged. The default expansion check continues to require a full
allocation. The rollover result uses a separate schema and cannot authorize
expansion, publication or deletion.

Before maintenance, compare the active history references in the proof
against a fresh capacity audit. Check the current ledger profile, index,
checkpoint, membership, filesystem and archive budgets separately. The spare
slot does not increase shared budgets. Rehearse on disposable copies of the
current selection and checkpoint with read-only access to every ancestor.
Verify empty reversal, reopening, preservation of the prior checkpoint and
refusal to reverse after the first successor checkpoint. A copy of a single
checkpoint does not test the duration of a full reversal inventory scan.

Recheck all bindings under writer exclusion before any managed switch.
Discard a stale proposal if the active ledger, current state or either owner
has advanced. A successful inspection makes no live change and needs no
rollback. The recovery rules above still apply after an actual switch.

## One prepared successor

The optional operator in `scripts/maintain_history_slot.py` uses the existing
household job launcher and catalog publisher. It takes a digest of the private
`inputs.json` package manifest, which pins the binding, script, shared
maintenance window helper, history verifier and maintenance module. Run
`python3 -IB maintain_history_slot.py DIGEST` from a durable release for
read-only qualification. Supply `--wait SECONDS` for at most six minutes
of waiting outside the worker. The command yields to the learner, host
pressure, forecast and scoring jobs.

Provision a single empty, privately owned sibling ledger on the catalog
filesystem with HistoryStore and install_history_capacity. Match the
current capacity profile exactly. Bind the original catalog digest, path,
maximum segments, profile, common capture path and digest, source revision
and manifest identity, runtime paths, prepared successor and empty journal.
Keep the package and journal separate. Requalify after changes to these
bindings. Ensure the recovery release supports the full installed allowance.

Only `--apply` mounts the catalog and journal writable. This accepts one
specific predecessor. The switch becomes eligible at 3,072 remaining records
or 4 MiB remaining in either original storage or the index. These are early
maintenance triggers, not reduced publication limits. Checkpoint and page
reserves of 512 and 4,096 cover over one normal day at five-minute cadence.
The membership store must also have 32 MiB free and the filesystem must have
128 MiB beyond the existing reserve. A separate capacity issue requires
operator review. Rechecking both owners and the confirmed state precedes
the catalog lock and final ledger comparison.

A durable intent precedes selection. An intent without verification requires
manual inspection of the head, checkpoint evidence and successor. A verified
switch confirms the new catalog and resolution of the former checkpoint.
Follow the next normal confirmed publication to establish new data flow.
Never clear a used journal to retry. After a switch, remove the scheduled
invocation before any reversal and follow the recovery procedure above.
