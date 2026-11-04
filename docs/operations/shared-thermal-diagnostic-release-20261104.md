# Thermal diagnostic and learner admission release

This isolated release extends selected `933649c` with the admission repair from
`c154e56`, capture diagnostics from `98a4edf`, and thermal diagnostics from
`63959db`. Numerical kernels, model selection, source clocks, equipment
permissions, caps, reserves and activation retry state remain unchanged.

The learner can declare its required 256 MiB collection child within the
existing 512–2048 MiB parent range. Default allocation is unchanged. This plans
headroom rather than leasing it; contention may still defer collection. Exit 75
is reported as a fixed normal-workflow deferral rather than a model failure.

Capture/thermal preparation failures retain fixed codes and bounded
module/function/line frames in the operator result. Exception text and private
paths are excluded. Numerical receipts and independent-domain fallback remain
unchanged.

Closed-source qualification used supported Python 3.12 through the original
managed 256–512 MiB, 24-task, 90-second test profile:

- Budget, launcher, worker admission and daily learner: 85 passed in 3.46 seconds.
- Thermal/capture diagnostics, actual-kernel partial-domain and publication:
  nine passed in 76.12 seconds, 50 deselected.

No model fit, production activation or equipment action occurred in these tests.
The full shared-state plan remains open. Deployment needs matching component
and weather runtime descriptors, paired native/writer activation, and the
installed learner child flag. Natural thermal diagnosis and the next normal
learner run remain unverified.
