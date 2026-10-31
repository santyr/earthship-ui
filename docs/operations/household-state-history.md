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
