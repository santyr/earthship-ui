# Calibrated energy archive limits

The hourly score owner and the five-minute forecast publisher share the calibrated energy store. They write separate directories but each admission counts the whole store. A full directory can therefore interrupt generation or scoring while there is still space in the separate shared-state archive.

The setting is `EARTHSHIP_CALIBRATED_ARCHIVE_POLICY`. The default and all earlier names retain their original behavior. The additional choice is explicit.

| Policy | Forecasts | Outcomes | All entries | Stored bytes |
| --- | ---: | ---: | ---: | ---: |
| `paired-8g-48k-forecasts32k-outcomes16k-v1` | 32,768 | 16,384 | 49,152 | 8 GiB |
| `paired-16g-96k-forecasts64k-outcomes32k-v1` | 65,536 | 32,768 | 98,304 | 16 GiB |

Directories, top-level files, owners and packages also count against the total. Owners and packages are each limited to 10,000 entries. A writer reserves its pending additions in the aggregate and in the directories it may write. All namespaces are checked on every admission, including read-only ones. The existing free-space check, source and ownership checks, and deadline guard still apply. No storage is preallocated.

## Sizing

Count all retained entries and bytes, including unsampled forecast markers and later outcomes. Check both growth over time and changes after routine maintenance. Estimate time remaining for each constraint from remaining capacity after the write reserve divided by recent positive daily growth. Use recent peaks as well as means and compare with free filesystem space and inode counts. File timestamps alone can miss earlier removals or count replacements. The smallest remaining margin matters. Check the shared state store, independent reader enumeration limits, schedule index, receipt selections, packing limits and retention policy separately.

The December review found the existing outcome directory could reach its limit in about eight days under the fastest recent retained-file rate. The existing byte allowance could also bind within two weeks. Doubling these specific allowances supports the next month of observations with margin at the recorded rates. This is a conditional capacity estimate. Increasing an entry limit does not shorten a directory scan or authorize collection of retained originals.

## Selecting the new policy

1. Verify the live publisher, learner controller, scorer, reader roots, service overrides, archive selection, schedule binding and current index. Preserve the exact prior configuration and signed release manifests. Rehearse scans at capacity and one entry over it under the existing resource constraints.
2. Prepare the signed publisher and controller using the existing release procedure. The capacity module is included in the PV runtime fingerprint. Verify its exact file delta, preserve the model and calibration settings and update only the corresponding runtime identity. Stage a compatible scorer, keeping its original outcome evidence and receipt bindings. Run read-only replay and the disposable score exercise before selection.
3. Install support with the original policy still selected. Change the effective policy for both services and the matching schedule maintenance binding in a single quiet maintenance window. Verify both readbacks before releasing work. The maintenance helper checks the selected scorer command, source, archive owner and policy. Use a fresh binding for this deployment. Keep all prior manifests intact.
4. Confirm the next regular forecast, its original timestamps and receipt, and the regular score. Check the archive index and the next maintenance result independently. Do not launch a replacement learner, regenerate an original observation or treat a successful metadata scan as a published forecast.

## Reversal

Before reverting, check the actual counts, pending reserves, bytes and every reader limit against the former policy. If they fit, restore both prior settings and the matching maintenance package together. Recheck one writer, original selection and timing. Restore earlier source only through the managed release procedure on the current learner baseline. If the old limits would block an inventory, retain the compatible capacity reader and policy while reverting unrelated code. Never remove original evidence to fit a rollback.

The change confers no model promotion or equipment authority. It does not modify the archive on import or change the independent worker budgets.
