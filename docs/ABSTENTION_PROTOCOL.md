# Abstention audit protocol v1

The project compares a linear oscillator, an ideal nonlinear pendulum and a nonlinear pendulum with linear viscous damping. The unit here is **one trial**. All data in this audit are synthetic. No weights, physical equations, comparison margins, or reliability thresholds are fitted in the audit.

## Fixed interpretation

The 52 historical development cases include six unique selections, 19 ambiguous comparisons, one mismatch and ten insufficient windows among 36 in-library trials. That last group makes an explicit count of unavailable decisions important. We score the [existing rules](MODEL_MISMATCH.md) in three columns.

| Outcome | Existing reliability status |
| --- | --- |
| Accept | `supported_model` |
| Ambiguous | `ambiguous_models` |
| Reject | `unsupported_dynamics_suspected`, `insufficient_observations` or `optimization_failure`, with each reason also counted separately |

Single-equation fits are outside this comparison. Rejecting an unavailable measurement can be appropriate even for a valid pendulum. Calling this a false rejection measures lost yield for supported input. Only the explicit mismatch column addresses detection of unsupported dynamics. Correct acceptance means admitting an in-library trial. Count correct equation names separately. Keep unavailable, ambiguous and rejected cases in all class denominators. Record forecast availability across every column independently of physical interpretation.

The historical analysis re-tabulates the previously published v0.2 development and locked CSVs using their original statuses. Report calibration perturbations separately since their generating equation is supported while the observation mapping is wrong. The CSV has no final metrology decision. Its forecast may use the pre-screening candidate. This is retrospective analysis, with no new independence claim.

## New challenge set

Run one development replicate per family before opening three locked replicates per family. Use consecutive, disjoint seeds starting at 726100 and 726200 respectively. Freeze this document, the scoring script, source modules, renderer configuration and classifier by digest. Preserve per-case outcomes and failed fits. A changed implementation requires a new development lock. These small counts are fault probes with the same generators in both splits.

* Render 240 × 160 workbench, low contrast, occlusion and vibration clips with the [workbench generator](../experiments/vision_v02.py) and its existing 4 px native tolerance. Use the offline learned tracker with quality checks, the supplied pivot, the synthetic independent clock and assumed frontoparallel geometry. Score against center and visibility labels after inference. The first three settings contain supported physical motion. Count tracking losses against end-to-end yield. Vibration shifts the image in two intervals, violating the fixed-pivot assumption.
* Add independent angle and image-coordinate inputs at 24 Hz for ten seconds. Use uniformly sampled k between 7 and 12 per second squared, amplitude 0.35–0.75 rad, and 0.002 rad standard deviation white angle noise. For the out-of-plane case project a conical pendulum orthographically. For a cone half-angle A and azimuth rate sqrt(k / cos A), the normalized image coordinates are (sin A cos(ωt), cos A). The projected angle relative to downward vertical need not identify the cone.
* Add a piecewise linear restoring coefficient that increases by a factor of 1.8 at 4.5 s. Preserve angle and angular velocity at the change. Also distort a linear oscillator's time scale by 5% while supplying a nominally independent reference with the same hidden bias. The erroneous reference stress-tests trust in metadata. Neither fault is disclosed to inference.

For the **physical interpretation** matrix, a compromised geometry or withheld interpretation is a rejection regardless of the equation comparison. A single model with conditional reference and geometry is accepted. Retain remaining model ambiguity separately. Keep the underlying model-only counts and per-case reasons to expose the effect of this distinction. Vibration, conical motion, the coefficient change and the biased clock are unsafe for the requested interpretation. A residual check alone cannot establish metrological validity. A retained comparison under synthetic observation error is a possible failure, even with good prediction at the recorded timestamps.

Field trials require a separate [blinded recording protocol](REAL_WORLD_PROTOCOL.md) and untouched sessions.
