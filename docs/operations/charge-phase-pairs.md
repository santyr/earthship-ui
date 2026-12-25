# Comparing net charging at reported 100%

Use `scripts/charge_phase_review.py` and its offline function
`matched_full_charge(hours, through=assessment_iso)`. The assessment time
bounds completed hours. The comparison is retrospective. Later observations
can establish charger stage for this analysis only.

Before calling, validate each retained score with `verify_retained_score`
and match the original power source digest. Supply ordered completed UTC
hours with start, score digest, meter cohort digest, policy digest, model
digest and twelve ordered five-minute bins. Report missing hours separately.
Keep one measurement cohort, scoring policy and model per call. Each bin needs

* `start` with UTC offset and `soc` with three reported percentages or null
* `covered` in seconds for controller input and `battery_w` as positive
  minus negative terminal energy in kWh times 3,600,000 divided by covered
  battery seconds, null below 285 seconds
* `solar` in W/m² from the qualified OpenHAB station proxy at the bin
  midpoint, null when absent
* `phase` from the persisted native charger code bracket. Use unknown
  without a bracket and transition if the right event precedes bin end.

For the December review, use 07:00–14:00 Denver time. The exploratory
comparison requires three readings of 100%, at least 285 seconds of input
coverage, qualified battery power and a station proxy of at least 100 W/m².
Within a local date match Absorption to later Float within 25 W/m²,
preferring smaller light differences, shorter gaps and earlier starts.
Never reuse an interval. Both output arrays follow Absorption, Float order.
The battery array is mean terminal watts and light is mean station W/m².
Give each supported date equal weight. Preserve dates without pairs as
missing estimates. These thresholds describe comparison support only.

The December 13–24, 2026 replay included 83 of 84 hours. December 15 at
18:00 UTC was absent. Eight pairs on seven dates reproduced the original
pairing. Day-weighted net power was +792 W during Absorption and −120 W
during Float. Station proxies averaged 232 and 246 W/m². Loads, time of
day and geometry can differ. The comparison supports reporting charging
at full indicated SoC. It cannot identify unrestricted array potential,
extra capacity, causal effects or a forecast correction. Existing scores,
admission and control policies stay unchanged.

Run the offline checks with the selected repository Python and
`PYTHONPATH=scripts:openhab/scripts` using
`python3 -m pytest scripts/test_charge_phase_review.py openhab/scripts/test_household_state_charge_model.py`.
