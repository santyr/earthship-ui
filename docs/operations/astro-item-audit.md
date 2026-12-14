# Check issued solar positions against openHAB

For a confirmed household state, retain the openHAB persistence JSON responses for
Sun_Azimuth and Sun_Position_Elevation in an owner-only directory under their
Item names with a .json suffix, mode 0600. Use Number:Angle values in degrees,
UTC Unix milliseconds and ascending unique times. Include 12 seconds on either
side of the desired window. The limit per file is 1 MiB and 10,000 observations.
Use the household resource launcher with the release Python environment and
the following arguments from openhab/scripts.

    household_astro_item_audit.py STORE STATE_ID EXPORT_DIRECTORY --steps 96

The audit selects the retained thermal preparation through the confirmed
selection and verifies the original grid against its recorded runtime and hash.
Choose 1–288 elapsed five-minute endpoints from the issue. The last endpoint
must have passed by at least 12 seconds. The nearest reading within 12 seconds
wins, with ties going to the earlier one. This tolerance covers the observed
16-second cadence with four seconds of jitter. Both target and observation
must follow confirmation. Missing observations stay missing. Examine both
matched counts before comparing errors. An empty match has null error.
Signed differences are Item minus issued degrees, circular for azimuth.
The report includes the SHA-256 of each export. Preserve the inputs separately.

This retrospective comparison detects timing and transport differences.
Both paths use openHAB Astro. Agreement says nothing about cloud cover,
actual irradiance or hallway heating. Keep original weather station readings
and issued forecast geometry separate. The audit never writes Items, feeds
later observations into the forecast, or changes the learner.
