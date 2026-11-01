# Shared future PV numerical and custody backbone

This is required work within the existing shared-state plan, especially its
consumed-dependency reuse, original replay and bounded archive requirements. It
does not replace any S00–S22/Q01–Q34 or release/retirement gate. The UI adapter
is selected; extended publisher activation remains pending this custody work.

## Actual capacity finding and numerical evidence

At the rollout check, the existing calibrated-energy owner retained 5,743 files
and 1,101,999,440 bytes under its existing 10,000-entry/2-GiB envelope. Its
remaining byte headroom was 1,045,484,208. The actual 12:35:15 extended receipt
was 2,071,723 bytes, including 1,760,892 bytes of repeated raw/calibrated window
details. At one new issue per five minutes, extension originals alone would
add about 596.7 MB per 24 UTC hours, before near-term originals/outcomes. This
is a reason to fix repeated custody, not raise limits or delete old evidence.

A private frozen-original prototype projected one complete future window,
2026-11-02 07:00 through November 11 07:00 UTC, with the same selected owner,
original weather and original native calendar. Clipping original raw segment
power to the literal 24-hour join, then applying the original native gain only
to supported segments, reproduced every existing native suffix step and public
hourly interval **literally**. Full calibrated-step energy multiplied by a
fraction need not preserve floating operation order; retain raw-power × elapsed,
then gain, as in the incumbent kernel.

A deliberately constructed second origin five minutes later, using the same
original input packet, produced identical full-window numerical steps/segments.
This is dependency-reuse evidence, not a second as-served forecast. The complete
prototype original was 2,005,392 bytes; lossless zlib reduced it to 245,954 bytes.
Evidence: writer/BACKBONE_NUMERICAL_QUALIFICATION.json and its retained original
under artifacts/shared-extended-pv-20261101.local/. No operational cache, source,
model or device was changed by this experiment.

## Implementation contract

1. Keep the existing component worker, lock, model owner, archive envelope and
   timer. Introduce no independent forecast/geometry acquisition or scheduler.
   Keep v1 originals and their immutable source authority replayable.
2. Build a future numerical window from the next local midnight to the supported
   final midnight. On the 25-hour day, if the rolling-24-hour join precedes that
   midnight, start at the join's UTC-hour floor instead. This start is always
   after the original issue. Preserve all near-term intervals literally; never
   substitute the backbone grid into the first 24 hours.
3. Derive a bounded physics key from the actually consumed future point-weather
   brackets/solar energies and grid semantics, geometry positions/native runtime,
   PV model/runtime/physical configuration and admission/fallback regime, plus
   exact window bounds. A new receipt or issue timestamp alone must not rerun
   identical physics. Source, availability and interpretation validation remain
   mandatory before numerical reuse; provenance is retained outside that key.
4. Refuse mixed models/sites/grids, invalid/future source custody and changed
   parents. Recheck selected model eligibility at every issue. Crossing model
   ready/expiry or a different raw/calibrated regime invalidates affected reuse.
   SoC, charger phase, comfort preferences and unrelated room updates do not
   invalidate independent PV physics.
5. Retain one identified original backbone per dependency key, with its actual
   original computation/availability clocks, original forcing and calendar
   references, selected fit and runtime. Reuse cannot renew those clocks or
   claim a fresh execution. Current per-issue lineage binds both the current
   central weather selection and the mathematical dependency-equivalence proof.
6. Store bounded lossless originals in the existing owner namespace. Closed
   capsules must validate literal/compressed and original identities, lengths,
   canonical JSON, decompression completion/tails and exact original bytes.
   Charge every new object/byte to the existing capacity/disk-reserve checks
   before writing any pointer. Do not implement eviction by dropping an oldest
   source or exceeding the current limits.
7. Per-issue extension custody references the backbone instead of duplicating
   full projection windows. Clip native raw segment power at the precise
   retained-prefix join and preserve the incumbent gain operation order. Hourly
   public sums conserve those native energies. The native five-minute scoring
   population remains confined to qualified native intervals.
8. Independent replay uses retained original clocks and references, constructs
   an independent model owner/cache, reexecutes the backbone, and reproduces the
   per-issue slice and public product. It does not consult current selection,
   newer archives or a future cache entry to repair historical inputs.
9. Publication guards verify every referenced original before/through commit.
   Missing or expired optional extension support preserves the selected near-term
   forecast. Actual model/selection/resource refusal retains existing guards.
10. Preserve the 576-interval public grid and 512-KiB state bound, independent
    storage/load/thermal horizons, human-only advice and all equipment limits.

## Qualification before operational selection

Exercise repeated same-dependency opportunities, source/value/grid/model/regime
changes, midnight and both DST days, partial native-bin joins, original clock
custody, a future cache, missing/corrupt/tampered/truncated capsules and parents,
capacity exhaustion, interrupted writes and exact replay. Verify original v1
and native score populations remain separate and available. Prove actual
first-24-hour and suffix numerical parity, storage/load/thermal parity, bounded
RSS/runtime, object/byte growth and a complete real-clock private worker/browser
handoff. Register only the final immutable publisher while preserving v3 aliases
and every historical authority. Then qualify natural publication/scoring and
paired UI/producer reversal.

Full dependency-aware retention and external-consumer inventory remain required
before daily-producer retirement. This backbone is not authorization to delete
historical source/model/forecast/action/outcome evidence.
