# Nonexecuting consumer source fixtures

These text files are exact source-review inputs. Tests read them as strings;
they are not runtime owners, install templates or equipment qualifications.
Never copy them to OpenHAB as part of an analyzer test or source review.

`southoutlet-installed-source.txt` matches the retained and current REST action
`hex_southoutlet_cycle` / `earthship-southoutlet-owner`, SHA-256
`4c34780e544d80af8eb36d047a949fa30e0198bb50fa57650285052db3c52d9b`.
Four current read-only GETs confirmed the original source/trigger definitions
and Item types before adding this fixture. It contains controller code and
logical Item identities, without credentials or private connection settings.

The repository's `openhab/rules/southoutlet-cycle.js` is a different, older staged
single-pump rewrite. Its SHA-256 is
`0c26398e2099544ff5c3447b6f04d11f389bf8d6115eb7b91b7e040c50f28081`.
The exact current-source reviewer must refuse that file rather than transferring
the installed two-pump owner's target/timing/receipt qualification to it.

`feeder-v2-installed-source.txt` matches the captured action of
`lightning_goats_owner_v2_fixture`, SHA-256
`4f02d5ad19635c9842c83256cdb024107e38547eb8bd58eb7796960ed3b23053`.
Its fixture UID and Item names must remain separate from the legacy physical
owner. This is not permission to run a pulse or activate v2. Reduced name/type
metadata does not establish physical linkage or isolation of a test actuator.
The captured legacy action separately matches `openhab/rules/feeder-owner.js`,
SHA-256 `730053e0f3245cb83461e3fe6e3b05d49c8b508631e8cdb4a889c8be8d915978`.

`schneider-safety-installed-source.txt` matches the retained/current
`hex_schneider_safety` action, SHA-256
`e905a6fdcdba22bef61e9b429390b982ead2aab31f2d5a8bfa971f83566fb3ec`.
It is an input for target-domain review, not qualification of its timestamps,
loaded callbacks, charge classification or any downstream equipment effect.
