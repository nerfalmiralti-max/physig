# Coefficient uncertainty in PHYSIQ v0.2

The question for one recording is how much its fitted coefficient could move if different parts of the training record carried the estimate. A second question is how much it could move if another admissible equation described the motion. PHYSIQ reports these contributions separately. An effective frequency squared from the linear equation and the nonlinear point-pendulum coefficient may share units while having different physical meanings.

## Historical audit

In the original 80 long in-library trajectories the nominal 95% HAC interval covered the generating coefficient in 65/80. Coverage was 46/51 among unique decisions and 19/29 under ambiguity. The **forecast equation** matched the generator in 69 cases and covered its coefficient in 61/69. The remaining 11 forecasts used a different equation and covered the generating value in 4/11. Model choice explains part of the shortfall. Even with the generating equation, fitted residuals, finite windows, lag bandwidth and nonlinear estimation can affect coverage. These counts do not identify a unique cause for the other eight misses. The old implementation uses robust Gauss–Newton sensitivities and Bartlett-weighted score covariance. [Historical scores](../artifacts/v01-evaluation/trajectory_scores.csv) · [HAC method](https://www.nber.org/papers/t0055)

## Calculation for an individual trajectory

1. Estimate each equation using the original bounded soft-L1 fit on the first 60% of timestamps. Compare the equations on the next 20%. The independent forecast occupies the final 20%.
2. For each equation that passes the reliability checks, split the observed training indices into up to eight consecutive groups of nearly equal size. At least five groups with four or more observations each are required. Missing indices stay on the time grid.
3. Omit one group of measurements at a time and **refit** all free coefficients and initial conditions. Each refit keeps the original time origin, original bounds, full-data robust loss scale and full-data starting estimate. This design preserves elapsed time even when the omitted block contains the first observation.
4. For a coefficient with delete-group estimates $p_j$ and $G$ groups, compute $s^2=(G-1)/G\sum_j(p_j-\bar p)^2$. Center the interval at the full estimate and use $t_{G-1,0.975}s$ on either side, intersected with its fitted parameter bounds. A failed refit, too few groups or a bound-active full estimate suppresses the corresponding interval. The method exposes completed group counts and an explanation.
5. Report each candidate interval and its smallest enclosing range across the surviving candidates. The envelope can include values between disjoint intervals. A missing candidate interval suppresses the combined range for that parameter. If damping is estimated by a surviving damped equation, an admissible undamped equation contributes its fixed zero to the damping envelope. In an entirely undamped comparison there is no estimated damping interval.

Deleting a contiguous group preserves more local error dependence than treating frames as independent observations. PHYSIQ uses a finite, nonoverlapping design with at most eight refits per admissible equation. Student scaling is an approximation. The classical theory for stationary observations does not establish a finite-sample confidence level for bounded, model-selected nonlinear regression. Long-memory residuals, unequal time spans occupied by groups, influential endpoint blocks, strong measurement bias, selection error and local optima can defeat the construction. The forecast has no prediction band. [Künsch, block jackknife and bootstrap](https://doi.org/10.1214/aos/1176347265)

## Independent synthetic evaluation

The first development run contained 52 cases. Its manifest froze the generator, numerical code, configuration and targets before scoring 300 separate seeds once. There were 180 supported cases, 96 cases with a different generating equation and 24 with a distorted clock or projection. For reproducibility, use the pinned environment and new output paths. [Configuration](../configs/reliability_v02.json) · [Development lock](../artifacts/reliability-v02-development/manifest.json) · [Locked cases](../artifacts/reliability-v02-locked/cases.csv)

```powershell
.\.venv\Scripts\python.exe -m experiments.reliability_v02 --split development --out artifacts/my-reliability-development
.\.venv\Scripts\python.exe -m experiments.reliability_v02 --split locked --lock artifacts/my-reliability-development/manifest.json --out artifacts/my-reliability-locked
```

The following comparison uses the **same 124 in-library trajectories** for which both versions issued coefficient ranges. The original method also issued four intervals on cases subsequently flagged for model mismatch. Its full-population count was 98 covered of 128 issued. The new method issued 124/180 and covered 116/180 across all eligible cases. The coverage numerator measures containment of the numeric generator coefficient under the simulated library. A mixed-equation envelope cannot authorize a single physical interpretation.

| Method on the 124 matched cases | Generating k covered | Wilson 95% interval for coverage | Median width (s⁻²) | Mean width (s⁻²) |
| --- | ---: | ---: | ---: | ---: |
| Original HAC for the forecasting equation | 94/124 | 67.6–82.5% | 0.107 | 0.279 |
| Delete-group refits for the forecasting equation | 100/124 | 72.8–86.6% | 0.185 | 0.491 |
| Envelope over admissible equations | 116/124 | 87.8–96.7% | 0.399 | 1.002 |

The envelope's median width relative to the generating k was 3.65%. The width target was at most 10%, and the issued-coverage target was at least 90%. These are engineering criteria. The intervals remain approximate, especially in individual strata. Wilson bounds below describe the uncertainty in a *measured proportion* using independent case counts. The design fixes the number of cases in each family, so pooled bounds are descriptive for this artificial mixture. [Wilson's original article](https://doi.org/10.1080/01621459.1927.10502953) · [Full subgroup coverage, issuance, widths and limits](../artifacts/reliability-v02-locked/summary.json)

| In-library subgroup | Eligible | Envelope covered / issued | Wilson 95% | Median width (s⁻²) | Mean width (s⁻²) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linear | 60 | 38/40 | 83.5–98.6% | 0.669 | 1.276 |
| Nonlinear ideal | 60 | 39/42 | 81.0–97.5% | 0.722 | 1.177 |
| Nonlinear damped | 60 | 39/42 | 81.0–97.5% | 0.276 | 0.565 |
| White Gaussian, σ = 0.004 rad | 45 | 26/31 | 67.4–92.9% | 0.064 | 0.303 |
| White Gaussian, σ = 0.035 rad | 45 | 31/32 | 84.3–99.4% | 1.187 | 1.596 |
| AR(1), lag coefficient 0.8 | 45 | 25/26 | 81.1–99.3% | 0.679 | 1.110 |
| Heteroscedastic Gaussian with outliers | 45 | 34/35 | 85.5–99.5% | 0.380 | 0.995 |
| Duration 2.6 s | 60 | 8/8 | 67.6–100% | 1.858 | 2.509 |
| Duration 5.8 s | 60 | 53/57 | 83.3–97.2% | 0.549 | 0.969 |
| Duration 9.2 s | 60 | 55/59 | 83.8–97.3% | 0.297 | 0.829 |

All 37 damping intervals came from the damped-generator stratum of 60 cases. The original method covered 34/37, with a median width of 0.0329 s⁻¹. The new method covered 36/37, with a Wilson interval of 86.2–99.5% and median width of 0.0568 s⁻¹. When evaluating the point estimate on 43 damped cases with forecasts, including fits with zero damping under an undamped equation, the median absolute damping error was 0.00534 s⁻¹.

### Calibration sensitivity

On 12 separate clock-error cases, the original HAC intervals covered 0/12. The new envelope covered 5/11 issued intervals under the assumed clock. Supplying an external bound for $s=t_\mathrm{recorded}/t_\mathrm{true}$ of [0.92, 1.08] and transforming the interval endpoints by $s^2$ gave 11/11 covered, Wilson 74.1–100%. The simulated ratio lay in [0.94, 1.06] by design. Median width increased from 0.821 to 3.543 s⁻². This bounded sensitivity assumes the supplied limits enclose the actual error. On 12 independent horizontal projection-error cases the uncorrected envelope covered 3/11 issued (9.8–56.6%). Camera geometry remains a material limitation. [Calibration method](CALIBRATION.md)

### Cost and limits of the comparison

Across 300 cases, median added assessment time was 33 ms, p95 126 ms, including early refusals. Original fit time was 114 ms median and 244 ms p95. The single CPU process used 99.8 MiB peak working set. The experiment, including repeated fits for the loss comparison, took 53.4 s elapsed, 24.8 s process CPU. The 52-case development run and 300-case evaluation use separate seeds and the same family of synthetic experiments. Independent camera trials, other error structures and repeat measurements are needed to estimate field coverage.
