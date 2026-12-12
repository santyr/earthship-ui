# Receipt coverage on the December 12 snapshot

The private calibrated inventory had 26,766 files in 105 sealed pages.
The inventory and receipt manifest are separate evidence. The reader
verifies their digests, file sizes in aggregate and ordinal order, then
matches selected markers by the original SHA-256 of their bytes. It
never reads a loose file in place of a packed receipt.

| Forecast family | Files |
| --- | ---: |
| Retention marker v2 | 8,465 |
| Loose multiday receipt v2 | 2,846 |
| Component forecast | 2,092 |
| Component emission | 2,092 |
| Prior calibrated forecast | 886 |
| Extended PV | 586 |
| Independent future PV | 225 |
| PV backbone | 15 |

The pinned selection has 5,733 routes in 180 packs. None of those
routes had a second loose receipt. The remaining 2,459 routes and
76 packs at 32 receipts each permit at most 2,432 additional members
even before byte limits. That falls 300 short of the other 2,732
markers. Extending this selection alone cannot cover the snapshot.
The active marker set itself continues to consume forecast entries.
Any durable solution must address marker references and route
generations as well as the loose payloads.

The outcome directory also contains 3,707 shared energy reports and
174 schedule archive pages. Their references and readers need separate
qualification. This report confers no collection or migration authority.

## Original marker and source binding

The first metadata pass checked 105 page hashes, ordinal order, inventory
identity, file counts, byte totals and route digests. The first complete
marker read refused the assumption that a v2 marker always identifies a
v2 receipt. The pinned selection routes 492 v1 and 5,241 v2 receipts.
Both original namespaces are supported by the installed receipt reader.

The second read verified the digest and retention identity of each of
8,465 original markers. Each receipt path was unique. For 5,733, the
original file name and marker hash matched the selected packed route.
The other 2,732 named a captured loose file with matching bytes. All
runtime package paths and digests matched the sealed file inventory.
No selected receipt also had a loose copy. Of the 2,846 loose receipts,
114 were outside this marker set.

The writer retains the source and receipt before creating the marker.
A loose receipt by itself proves neither availability while fresh nor
publication. These 114 remain protected. Do not synthesize markers or
assign new availability times. This audit did not replay all pack
members, validate every payload against its source, or qualify any
file for removal.

## Reproduction

Run test_route_inventory.py under the admitted offline launcher with
the review branch's openhab/scripts on the import path. Eleven cases
passed. Run links.py in the private December 12 multiday-reader working
directory with the sealed inventory, scorer command witness, selection
pin, read-only original owner and a fresh private output path. The
script refuses to overwrite a prior result. The inventory is a dated
snapshot. Re-capture it before any proposed live operation.

## Unmarked receipts

The follow-up run passed 18 tests including the v1 receipt case. It
rechecked all links and read the 114 unclaimed originals (52,531,332
bytes). All 114 matched their content-addressed paths and receipt
identities. They were unissued, with null prospective availability,
no promotion and no actuation. Completion clocks ranged from November
11 through December 5. They cannot explain the December 7–12 cohort
of 73 previously missed, marked offers. No new markers were written.
