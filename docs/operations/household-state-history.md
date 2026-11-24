# Shared-state observational history

The component publication worker accepts `--shared-history-store` only together
with its selected `--shared-state-store`. It indexes facts already present in
the validated current snapshot. It performs no device/provider request, fitting
or equipment dispatch, and adds no timer. The original source receipts and
forecast archives remain their existing owners' responsibility.

Available typed facts retain physical event time, source identity, units and a
binding/transform epoch. Their journal availability is the actual interpretation
and ingestion time. Importing an old receipt does not claim it was served by
the new architecture in the past. The same original receipt reuses its first
retained fact and availability; a distinct native acquisition of the same value
remains distinct. Fields without qualified physical clocks are explicitly omitted,
not assigned publication time or zero. Current unavailable-state reasons remain
in the snapshot.

History references bind the public state to a digest and count of the actual
journal. Counts describe retained records, not successful actions. The current
snapshot ingestion path creates no outcome episodes: outcome count remains zero
until a separately identified outcome ingestion is implemented. Existing action
and feedback journals remain canonical, with their request/acknowledgment/report/
physical-feedback distinctions intact. Full S03 action import and S10 episode
integration remain tracked requirements.

SQLite is a rebuildable index, never evidence of source time. Reads verify its
metadata binding and the selected immutable originals. Append, rebuild and read
are serialized with a private nonblocking ledger lock. A changed index is refused
until reopened and rebuilt from originals. A corrupt owned database is retained
in quarantine before rebuilding; an unmarked or foreign database is refused.
Interrupted object/index commits recover without rewriting event/availability
clocks. Corrections cannot silently replace another field or hardware epoch.

The default archive bound is 16 MiB and 16,384 original objects. Writes also
preserve 32 MiB of disk reserve. Capacity refusal preserves existing evidence.
History failure makes that component unavailable while valid forecast products
remain usable. A deployment requires a new immutable worker package and its
exact reviewed runtime profile; do not edit an installed package or repurpose a
measured OpenHAB Item. Record actual installation and natural operation separately
from these source contracts. The complete retention lifecycle and monitoring
remain part of S20–S22.

## Installed verification, 2026-10-31

Immutable backend source `c2be1dc6d77a26fd40ed10998baae5dbd344337e` is selected
through the existing component worker with the history opt-in. Its reviewed
profile changes only the runtime identity; model, configuration, authorization,
resource bounds and schedule remain unchanged. All previous numerical producer
registrations are retained. UI source remains `1ab31ce577ed` and was not restarted.

Natural 20:05 and 20:10 UTC issues retained two and four native energy facts,
respectively. Repeated partial/complete delivery retained each receipt once.
The three legacy temperature fields lacking physical measurement clocks were
not fabricated into clock-qualified facts; existing native temperature histories
and thermal predictions remain intact. The 20:10 issue passed exact SoC and
1e-9 kWh PV-total parity against the actual confirmed receipt. A copy of its
retained facts survived corrupt-index quarantine/rebuild with identical bytes
and clocks. The deployed HTTP reader accepted the history references.

Private evidence and the guarded writer-only rollback are under
`artifacts/shared-state-completion-20261031.local/`. Rolling back keeps the
retained facts, source package and replay registration. This is observational
history installation; complete action/outcome ingestion and S03 acceptance
remain open. No equipment command or new device permission was introduced.


## Source target builders (not installed)

`household/episodes.py` builds demand days from measured AC power originals,
thermal sensor-location endpoints and vent/shade/fan observation windows. Demand
integration is explicitly adjacent linear power integration with a caller-supplied
maximum gap. Day boundaries use America/Denver's civil calendar; UTC durations
correctly retain 23/25-hour days. Missing coverage, ambiguous simultaneous records,
estimates, negative demand or mixed epochs censor the target rather than filling
gaps with zero. Label availability is the builder's actual assessment cutoff,
not an invented earlier physical measurement clock.

Action windows require native physical feedback and mapping identity to be
uncensored. A measured temperature change after a confirmed action is still an
observational association and never a qualified causal benefit. These builders
have no acquisition/transport side effects. Their source tests do not prove that
production archives contain the required measured AC or confirmed action inputs.
The existing live estimated-load field cannot become a measured demand label.
Actual source adapters and outcome collection remain separate acceptance work.
