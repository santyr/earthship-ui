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
