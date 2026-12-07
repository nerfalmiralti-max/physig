# When the equations fail to explain the observations

A fitted frequency can predict the next swing even when the assumed restoring or damping mechanism is wrong. PHYSIQ compares three free, planar, constant-length equations. Its additional decision layer asks whether any equation retained by the original comparison has consistent residuals on the observed training and validation segments.

## How to read a decision

| Reliability state | Interpretation |
| --- | --- |
| supported_model | One candidate survived the original comparison and the additional residual checks. Its physical interpretation also requires a suitable clock, camera and mechanical setup. |
| ambiguous_models | Multiple admissible equations survive, or a requested competitor failed to converge. Conditional results identify the admissible equations. |
| conditional_fixed_model | The caller requested one equation and it passed residual screening. Cross-equation selection was unavailable. |
| unsupported_dynamics_suspected | The original fit failed its adequacy check, or all remaining equations exceeded the added residual limits. A calibration or measurement defect can produce the same warning. |
| insufficient_observations | The original sampling, excitation or conditioning requirements prevented interpretation. The specific cause appears in the reason. |
| optimization_failure | The original fit could not produce a usable candidate. |

The selected equation, original forecasting equation, prediction availability, future reference coverage and physical interpretation have separate fields. The residual rule can veto an otherwise usable forecast's physical interpretation. Reference future angles are used for external scoring only.

## Diagnostic rule

For each historically admissible equation, take signed predicted-minus-measured angle residuals on the first 80% of frames. On training, estimate a local innovation scale $s$ as 1.4826 times the median absolute deviation of adjacent measured residual differences, divided by $\sqrt{2}$. With fewer than six adjacent differences, use the existing irregular-time interpolation scale. Let $a$ be half the training angle's 90th–10th percentile spread.

Partition training and validation separately into contiguous groups about 0.32 s wide, with a target minimum of five frame positions. Unequal terminal group sizes follow from equal splitting. Ignore a group with fewer than four measurements. Let $b$ be the largest absolute **signed median** across groups, and $v$ the median absolute individual validation residual. A candidate fails if $b>\max(0.020,0.045a,5.5s)$ or $v>\max(0.026,0.075a,4s)$ in radians. The floors are frozen engineering thresholds. The rule uses a sustained directional error to avoid letting one isolated bad pixel dominate an entire trial. Lag-one correlation remains available as a warning. Correlated measurement error can mimic model failure.

## Locked results

In 96 synthetic cases outside the library, the added screening raised explicit mismatch detections from **30/96 to 71/96**, with a Wilson interval of 64.4–81.7% for v0.2. The engineering target was at least 70%. Unique incorrect interpretations fell from 34/96 to 12/96. Of the 25 cases without a mismatch flag, 7 were ambiguous and 6 lacked enough information. Twelve were uniquely accepted. [All case outcomes](../artifacts/reliability-v02-locked/cases.csv) · [Generator and equations](../experiments/reliability_v02.py)

| Generating trajectory outside the library | Original mismatch / 16 | v0.2 mismatch / 16 | v0.2 unique incorrect / 16 |
| --- | ---: | ---: | ---: |
| Sinusoidal external torque | 7 | 9 | 1 |
| Periodically varying length, including the radial-velocity term | 0 | 12 | 1 |
| Quadratic drag | 0 | 7 | 9 |
| Moving pivot with horizontal support acceleration | 15 | 16 | 0 |
| Three localized external pulses | 7 | 15 | 0 |
| Two-frequency non-pendulum trajectory | 1 | 12 | 1 |

The hardest failure was quadratic drag. Over a finite range of amplitudes, linear viscous damping can approximate its decay. In seed 910212 a false unique physical conclusion accompanied 0.0140 rad future RMSE. The benchmark supplies angles relative to the true moving pivot for that family. Errors from extracting an incorrect pivot from video belong to the separate spatial-calibration experiments.

In the 180 in-library cases, the original rule flagged 0/180 as mismatch and the new rule flagged **4/180** (Wilson 0.9–5.6%), all in low-amplitude AR(1) noise. Another 52/180 had insufficient observations, all from 2.6 s clips. There were 69 ambiguous and 55 unique results, of which 54 were correct. Among the 72 low-amplitude cases (0.09–0.30 rad), 38 were ambiguous and 11 uniquely accepted. Among the 108 higher-amplitude cases (0.55–1.65 rad), 31 were ambiguous and 44 uniquely accepted. The 16/24/32 Hz acquisition rates, missing-frame patterns, damping levels and remaining settings can be inspected per case. These marginal counts also reflect differences in duration and sampling.

## Held-out motion

For in-library cases the unchanged forecast was available on 128/180. Median relative k error was 0.353% on those 128; its 95th percentile was 11.84%. The median future truth RMSE was 0.00614 rad and median MAE 0.00548 rad. In the first and second halves of the future segment, median RMSE was 0.00520 and 0.00592 rad. Median trial maximum deviation was 0.00909 rad. The median discrepancy between the largest observed absolute future angles on reference and predicted tracks was 0.00298 rad. An approximate phase metric compared same-direction crossings entirely inside the held-out interval. It multiplied the nearest time error by fitted $\sqrt{k}$ and discarded matches beyond half a nominal cycle. Median discrepancy was 0.0121 rad on 120/128 paired forecasts. Using $\sqrt{k}$ is a small-angle frequency approximation. Peaks outside the future window and trajectories several cycles beyond the recording remain untested. [Locked full-population and accepted-case metrics](../artifacts/reliability-v02-locked/summary.json)

## Controlled fitting comparison

The original optimizer uses two harmonic-based starts, analytic/ODE sensitivities, within-model bounds and soft-L1 loss. With the selected forecast equation held fixed and an identical single harmonic seed, compare conventional least squares and soft-L1 on identical training masks. Across 128 supported cases with forecasts, median relative k errors were respectively 0.409% and 0.353%. On the 35 heteroscedastic/outlier cases with forecasts, medians were 0.474% and 0.221%; the 95th percentiles were 6.88% and 2.61%. On 30 AR(1) cases, the conventional fit had lower median error (0.553% versus 0.655%). The experiment isolates loss choice conditional on an equation chosen by the original robust pipeline. It provides no oracle for global optimization or evidence that one loss always improves recovery.

All generators are synthetic, including the moving support and impulsive disturbances. A force that perfectly mimics a free solution on the recorded interval cannot be identified from that interval. A second release, a direct view of the support or an independently measured force can resolve some such ambiguities.
