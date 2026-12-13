# PHYSIQ v0.1 experiments

For the subsequent pendulum studies, see the [paired search comparison](docs/ENGINE_UPGRADE.md), [nut-v1 experiment](docs/NUT_TRACKING.md), [abstention protocol](docs/ABSTENTION_PROTOCOL.md) and [2026-12-14 report](artifacts/engine-v3/REPORT_RU.md). The historical results below retain their original versions.

All data on this page are synthetic. No independent smartphone recording was supplied. The [evaluation configuration](configs/evaluation.json) fixes the seeds, cases, comparator and engineering targets. The evaluation videos and trajectory labels are inaccessible to the fitting routines. A tracking unit test and a development clip use separate seeds from the benchmark.

## Design fixed before the benchmark

Ten seeds for each of ten profiles give 100 trajectory cases. The two small-angle profiles use different generating equations. Other profiles cover a larger ideal pendulum, damping at two ranges, noise, irregular sampling with missing values, isolated outliers, short windows and external forcing. The linear and ideal references use closed-form solutions. The dissipative and forced references use an independently implemented split friction/kick/drift scheme with steps of at most 2 ms. The fitter uses a closed-form linear model or LSODA sensitivities. Forecasts use DOP853. All generated trajectories start at a turning point.

Fit parameters on the first 60% of frame indices, compare candidates on the next 20%, then score the frozen uninterrupted simulation on the final 20%. Splits precede missing-value filtering. For the two early/late forecast errors, divide that last segment in half. Synthetic prediction error uses the known physical angle at every future timestamp, including those without a detected center. A real video's reported error uses only observed frames and can be biased when tracking fails selectively.

| Pre-specified engineering target | Population and denominator |
| --- | --- |
| Median relative error of k ≤ 5% | Available forecasts among 80 long in-library trajectories. Include ambiguous forecasts and report availability |
| Median future truth RMSE ≤ 0.08 rad | Same 80 intended cases and resulting forecast count |
| Mean learned position error ≤ 3 px | Euclidean distance on accepted visible frames, pooled across four synthetic videos |
| Learned missed visible frames ≤ 15% | All visible frames, including missed and rejected detections |

Report model choice both unconditionally and conditional on committing to a model. The 20 short or forced cases are separate diagnostic challenges. Score nominal 95% model-conditional parameter intervals whenever issued and report their denominator. No prediction interval is issued. These four targets are engineering tolerances and contain no criterion for competition acceptance.

Render four 201-frame videos at 20 Hz with light/dark backgrounds, static line clutter and a controlled occlusion. Use a shared clock, pivot and native resolution for three arms: classical tracking + fixed linear equation, learned tracking + fixed linear equation and learned tracking + candidate selection. Both fixed arms estimate the linear parameters. Report the enforced fixed-model prediction separately when the normal adequacy gate abstains. Video labels include continuous centers before rasterization, ideal angles and visibility. The learned and classical tracking runtimes include decoding plus preprocessing. Fitting is timed separately. Individual frames within a clip are dependent.

## Reproduction

Run the benchmark and the audit experiment from the repository root using the pinned Windows environment in the [README](README.md). The benchmark saves each trajectory's observations, truth, fit, split and predictions, the source/parameter manifests, video ground truth and per-arm metrics. Timings include local contention and vary across runs.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m physiq benchmark --config configs/evaluation.json --out artifacts/v01-evaluation
.\.venv\Scripts\python.exe -m experiments.audit_checks --out artifacts/audit_checks.json
```

## First frozen run · 5 December 2026

The [summary](artifacts/v01-evaluation/summary.json), [trajectory scores](artifacts/v01-evaluation/trajectory_scores.csv) and [matched video scores](artifacts/v01-evaluation/video_scores.csv) preserve successes and failures. All 100 trajectories and 12 video arms completed.

| Trajectory result | Measured |
| --- | ---: |
| Long in-library trajectories with a forecast | 80 / 80 |
| Correct unique selections / all 80, counting abstentions as misses | 51 / 80 (63.75%) |
| Correct unique selections / unique decisions | 51 / 51 (100%) |
| Median relative k error, including ambiguous forecasts | 0.0562% |
| Median held-out truth RMSE, including ambiguous forecasts | 0.00150 rad |
| Nominal 95% k intervals covering the generating k | 65 / 80 (81.25%) |
| Nominal 95% damping intervals covering the generating damping | 44 / 50 issued (88%) |
| Median inference time per trajectory on this run | 0.128 s |

Across all 100 cases the system returned 52 unique decisions, 32 ambiguous results, 11 insufficient-data results and 5 model-mismatch results. It abstained on all 10 short windows. For the 10 forced cases, it returned 5 mismatches, 1 insufficient-data result, 3 ambiguous forecasts and 1 unique linear choice. In forced case **41099** the generating restoring coefficient was 9.013 s⁻² and the effective linear estimate was about 69.1% lower. A small forecast residual can occur when the restoring coefficient has the wrong interpretation. Both interval coverage rates fell below their nominal level. Model selection, approximate covariance, missing calibration uncertainty and the finite samples limit interpretation.

| First-run video | Learned accepted / visible | Learned position error on accepted frames | Future truth RMSE, learned + selection | Future truth RMSE, classical + fixed linear |
| --- | ---: | ---: | ---: | ---: |
| Light | 201 / 201 | 0.382 px | 0.000272 rad, ambiguous | 0.00271 rad |
| Dark | 201 / 201 | 0.375 px | 0.000163 rad | 0.20027 rad |
| Clutter | 43 / 201 | 60.708 px | Abstained | 0.00871 rad |
| Occlusion | 112 / 184 | 50.408 px | Abstained | Abstained |

The learned tracker accepted all 17 fully hidden frames. The conventional tracker accepted zero of them. Over visible frames the learned system missed 230/787 (29.22%) and averaged 15.10 px position error on accepted frames. Both video targets were missed. The median tracking time was 5.00 ms/frame for the learned arm and 0.397 ms/frame for the conventional arm at 192×144. On the same two clean videos the fixed linear forecast RMSEs were 0.00271 and 0.20032 rad with learned tracking. The dark-case gain comes from allowing a damped equation. Comparing only the surviving forecast medians across arms would select different subsets of clips.

## Independent audit probes

The [audit record](artifacts/audit_checks.json) contains a separately seeded analytic trajectory, a clock perturbation, a projection perturbation, a future shift, and new supervised patches. The true restoring coefficient was 9 s⁻².

- Stretching time by a factor of 1.05 changed k from 9.00049 to 8.16371 s⁻², as expected from the inverse-square time scaling. Both measured-angle RMSEs were 0.00272 rad. The stretched-clock interval [8.16180, 8.16562] s⁻² excluded the true k. Calibrating the clock is essential even with excellent forecasts.
- Scaling horizontal coordinates by 0.75 changed the selected equation from ideal to linear. RMSE was 0.03617 rad against the distorted future measurements and 0.10053 rad against the known physical angle. Pixel tracking and ODE fit residuals alone cannot establish the geometry.
- Adding 0.60 rad to all 49 held-out angles left the selected model, all candidate fits, parameters, uncertainty and simulated values identical. Future observed RMSE rose from 0.00272 to 0.60050 rad.
- Frozen SVM test AUC and accuracy were both 1.000 on 500 positive and 500 negative held-out patches from the training generator. Under 199 label permutations the median AUC was 0.5001. This is a test of synthetic patch discrimination. The failed clutter and occlusion videos measure the limitations of transporting that result to localization.

## Preserved audit evidence

The first-run [archived source](artifacts/v01-evaluation/evaluated-source.zip) contains the exact package modules checked against the [run manifest](artifacts/v01-evaluation/manifest.json), the original weights and pinned dependencies. Once the static-clutter failure became known, the first four videos became diagnostic data. The [paired follow-up configuration](configs/video_audit.json) fixed three new four-video batches, the generator and the original thresholds before evaluating a revised tracker. The first-run trajectory fits remain the evidence for the physical engine.

## Tracking correction and paired follow-up

A stationary circular detail could repeatedly win on its SVM appearance score, even after the moving bob disappeared. A development regression used an independently drawn stationary decoy, an occlusion and reappearance. A second case added sensor-like noise to a stationary scene. Archived code failed both tests and passed the slow-turning-point control. The revised code passed all three. It tests for local scene change in positive-margin candidates using only prior views. Both SVM acceptance and the causal visual check are needed once tracking has initialized. [Original regression output](artifacts/video-audit-before/regression-baseline.xml) · [Final suite](artifacts/pytest.xml)

For 12 new videos, content hashes and weight hashes matched across the two versions. Only the tracker module differed among package source hashes. The table pools frames for tracking errors and counts independent clips for forecasts. [Before](artifacts/video-audit-before/summary.json) · [After](artifacts/video-audit-after/summary.json) · [Per-video metrics](artifacts/video-audit-after/scores.csv)

| Same 12 synthetic clips | Accepted / visible | False detections / hidden | Mean error on accepted visible frames | Clips with forecast |
| --- | ---: | ---: | ---: | ---: |
| Classical tracker + fixed linear | 1,850 / 2,361 | 1 / 51 | 0.843 px | 11 / 12 |
| Original learned tracker + selection | 2,155 / 2,361 | 2 / 51 | 0.503 px | 11 / 12 |
| Revised learned tracker + selection | 2,361 / 2,361 | 0 / 51 | 0.406 px | 12 / 12 |

The revised learned tracker met both pre-existing visual targets on these clips. On the same 12 videos and same revised tracks, median future truth RMSE was 0.10459 rad for a fixed linear equation and 0.000820 rad with hypothesis selection. Eight clips gave one selected model and four retained an ambiguous forecast. Median tracking latency increased from 4.48 to 7.79 ms/frame at 192×144 in the paired runs. The archived tracker already performed better on these seeds than on the first four, which illustrates the sensitivity of small video benchmarks to scene composition.

Replaying the four original videos with the revised tracker reduced mean accepted-position error from 15.10 to 0.473 px and the visible miss rate from 29.22% to 2.41% (19/787). False detections in the 17 hidden frames fell from 17 to zero. Forecasts were available on all four. These known cases test regression; the 12 new clips provide the follow-up estimate. Every clip still shares the project renderer and fixed-camera assumptions. [Original-case replay](artifacts/video-regression-original/summary.json)

```powershell
.\.venv\Scripts\python.exe -m experiments.video_audit --archived --out artifacts/video-audit-before
.\.venv\Scripts\python.exe -m experiments.video_audit --out artifacts/video-audit-after
.\.venv\Scripts\python.exe -m experiments.video_audit --config configs/evaluation.json --out artifacts/video-regression-original
.\.venv\Scripts\python.exe -m pytest -q --junitxml=artifacts/pytest.xml
```

Those are the recorded output directories. Use fresh directories for another run. The final suite executed **50 tests with zero failures, errors or skips**. The original CLI could overwrite an input named `trajectory.csv` and hide failed or absent future evaluation behind a successful fit summary. The six CLI audit cases now verify distinct forecast status, data preservation, exact simulation end time and rejection of infeasible sampling requests. The CLI runs locally. Concurrent job handling, hostile file isolation, student use and real smartphone performance remain unverified.
