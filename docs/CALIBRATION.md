# Time and image calibration

## Evaluation plan

The clock experiment uses a separately integrated damped pendulum, a fixed damped hypothesis and a common observation-noise realization. Stretch recorded timestamps by −10%, −5%, −2%, −1%, 0%, +1%, +2%, +5% and +10%. Before running the evaluation, set a relative tolerance of 0.2% for the transformation of fitted k, damping and natural frequency relative to the unperturbed fit. Set a tolerance of 0.0002 rad for the change in same-frame future RMSE. Record fixed-physical-time errors separately.

For a separate Monte Carlo experiment, use 40 independent synthetic records with independent deterministic seeds, analytic small-angle solutions, additive angle noise and one clock offset per record drawn from a declared uniform ±5% range of the correction factor. Pre-specify a conditional fixed linear model, local interval coverage and width, and coverage and width after taking the envelope over the supplied bound. Report the denominators and Wilson intervals. This small experiment tests the impact of including a known calibration range. It cannot establish 95% coverage under unknown physical acquisition errors.

Exercise image geometry separately using a known radius, an anisotropic projection, a pinhole tilt, camera roll, radial lens distortion, a varying-depth swing and a wrong pivot. Compare changes in image angle, apparent radius, k and future error against physical angles. Test length and scale errors independently. Keep every run including abstentions. No geometric cut-off is tuned on this experiment.

## Calibration file

Supply a UTF-8 JSON object. All numbers use seconds, metres or full-resolution decoded pixels, as indicated in each name. The following example describes two observations of the same event interval, an in-plane scale reference and a separately measured pivot-to-centre-of-mass length. Replace the numbers and reference description with the trial measurements.

```json
{
  "clock": {
    "recorded_duration_s": 10.5,
    "reference_duration_s": 10.0,
    "reference": "independent quartz event timer visible at both marks",
    "source": "independent",
    "relative_bound": 0.01
  },
  "pivot_px": [96, 19],
  "pivot_bound_px": 1,
  "position_bound_px": 0.7,
  "length_m": 0.80,
  "length_bound_m": 0.002,
  "length_source": "measured",
  "reference_distance_m": 0.25,
  "reference_distance_px": 50,
  "reference_distance_bound_m": 0.001,
  "reference_distance_bound_px": 1,
  "geometry": "frontoparallel_assumed"
}
```

The parser accepts a direct `meters_per_pixel` with optional absolute `meters_per_pixel_bound` in m/px, or a reference distance pair. Use `length_source` or `gravity_source` equal to `measured`, `assumed` or `supplied_unverified`. The last value is the default. Optional `gravity_m_s2` and `gravity_bound_m_s2` serve calculations of effective length. Re-run tracking with corrected pivot coordinates because the detector, rejection logic and causal smoothing all use that pivot. A different geometry declaration changes the stated physical assumption only.

The clock reference must identify **the same interval** on the independent timer and recording. The user-supplied relative bound covers the ratio, including marker localization, reaction time when relevant, clock accuracy and drift over the analysed segment. For a nominal ratio obtained by assumption, choose `clock.source = "assumed"`. With no reference the time scale is unverified. With a named independent reference the software records its provenance as supplied by the operator. It cannot authenticate an instrument. A player time display driven by file timestamps supplies no independent reference.

## Clock model and image timestamps

Let the independent duration divided by recorded duration be q. Calibrated elapsed seconds are q times the recorded elapsed seconds, measured from the first supplied timestamp. Without calibration, the camera or CSV times pass through. CSV output preserves `recorded_time_s` alongside the times actually used for fitting. Video rows retain frame indices, raw decoder milliseconds, FPS-based PTS ticks and a source tag identifying the timestamp selected by the existing VideoClock. The FFmpeg backend exposes PTS in the nominal-FPS time base. The decoder timestamp, PTS and nominal FPS can all inherit an incorrect recording scale. [OpenCV VideoCaptureProperties](https://docs.opencv.org/4.x/d4/d15/group__videoio__flags__base.html)

The timing audit counts missing readings, duplicate readings and backwards steps between successive available readings of each raw clock. It counts affected fallback frames. A normalized gap exceeds 1.5 median intervals. The nominal frame rate is flagged when its difference from the reciprocal median step exceeds 10% of nominal. A relative P90−P10 interval span over 10% flags variable sampling. Thresholds are descriptive heuristics. Sparse drops, valid variable-rate streams, decoder bugs and genuinely missing exposures can produce overlapping symptoms. Constant timestamps sometimes indicate unsupported OpenCV properties. A video with perfectly regular timing can still have a hidden global clock error.

Write a stretched observation clock as s = a t where t is true elapsed time. The chain rule gives

$$
\frac{d^2\theta}{ds^2}+\frac{c}{a}\frac{d\theta}{ds}+\frac{k}{a^2}\sin\theta=0.
$$

Thus k scales as 1/a², and c, initial velocity and the natural frequency √k scale as 1/a. The nonlinear finite-amplitude oscillation frequency also depends on amplitude. A coherent rescaling of the equation and evaluation times produces identical noiseless same-frame angles, even though the predictions at fixed physical elapsed seconds can differ substantially. The reference ratio q reverses an observation-clock stretch of a when q = 1/a.

With a bounded relative error b on q, the plausible time scales are q(1−b) through q(1+b). Positive k endpoints divide by (1+b)² and (1−b)². Similar transformations use exponent one for c and velocity. The software envelopes the forecast model's conditional statistical interval over those scale bounds. This operation does not establish a probability distribution on scale. It preserves uncertainty in the fitted measurement coordinate conditional on the model and a valid bound. The two fixed-time forecast trajectories use the clock endpoints, and their separation measures sensitivity. Intermediate clock values can yield larger phase shifts or extrema. Projection errors and clock drift within the interval require a different observation model.

## Spatial propagation and identifiability

An isotropic scale h converts pivot-relative image coordinates to (h Δx, h Δy). With a measured distance D ± d and pixel separation P ± p, the scale range is [(D−d)/(P+p), (D+d)/(P−p)]. This range preserves signs when converting interval endpoints for coordinates on either side of the pivot. An isotropic scale cancels in atan2. A known pendulum length alone does not establish the camera pose or the true angular amplitude.

The position and pivot bounds each describe a disk in pixels, not independent Gaussian axes. If both are specified, their sum E bounds relative center error. For nominal radius R > E the angle changes by at most asin(E/R), obtained from the tangent to the disk. At R ≤ E the angular bound is undefined. Per-source and combined bounds apply to individual raw image angles. They do not describe a probability interval on an arbitrarily smoothed time series. Bounds absent from the input stay unknown. The coordinate ranges combine the supplied localization and scale bounds.

Four further refits displace the relative center along the two image axes in both directions by the sum of the supplied bounds. They retain the baseline accepted frames, propagate the angular perturbation through the declared trailing smoothing window, condition on the forecast equation, and use only training and validation angles. They record k, c, abstentions and shifts of future predictions. These four scenarios probe coherent pivot error and systematic localization bias. They neither bound an arbitrary displacement direction nor propagate a general sequence of independent frame errors or rerun candidate detection. The software assigns no distribution to unknown image error.

The training image-radius span uses (P90−P10)/median for available positions on the initial 60% of rows. More than 12% gives a geometry warning. It can flag tracking errors, a bad pivot, moving support or projection error. A small span also occurs with a rolled camera and with certain out-of-plane trajectories. `geometry` accepts `unverified`, `frontoparallel_assumed` and `violated`. Single-view trajectory data with uncertain pose cannot establish a Euclidean reconstruction. Intrinsic or lens calibration with multiple views and a known target is a separate measurement procedure. [Zhengyou Zhang, A Flexible New Technique for Camera Calibration, 2000](https://www.microsoft.com/en-us/research/publication/a-flexible-new-technique-for-camera-calibration/)

An unambiguous nonlinear model, an externally referenced clock and explicitly assumed frontoparallel geometry permit conditional derivation of g = kL or L = g/k when the corresponding independently measured or explicitly assumed reference is supplied. A known reference to scale image pixels supplies neither g nor a verified pivot-to-centre-of-mass length. Linear effective k, ambiguous hypotheses, unsupported dynamics, suspect geometry and unidentified external inputs suppress these separate derived quantities. Supply the clock bound, external quantity bound and an available statistical interval to obtain a conditional range. Read the geometric sensitivity cases alongside this range.

The distinction between standard uncertainties, bounded inputs and specified probability distributions follows the measurement-model framework of JCGM 100:2008 and its Monte Carlo supplement JCGM 101:2008. PHYSIQ uses deterministic interval propagation where only bounds are supplied. The synthetic coverage experiment declares its input distribution separately. [JCGM publications and DOI records](https://www.bipm.org/en/committees/jc/jcgm/publications)

## Reproduction

Run from the repository root with a fresh output directory.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_calibration_v02.py
.\.venv\Scripts\python.exe -m experiments.calibration_v02 --out artifacts/v02/calibration
```

The output includes per-case JSON, a table of clock transformations and a plot comparing identical-frame prediction with prediction at fixed physical times. All inputs are synthetic.
