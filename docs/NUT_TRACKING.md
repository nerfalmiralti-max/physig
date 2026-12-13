# Hollow-bob tracking experiment · nut-v1

Use `--method nut` for an explicit **experimental** hollow-bob run. The default
`learned` tracker and its [original coefficients](../physiq/models/bob_svm.json)
remain available. Choose a method before inspecting held-out labels. The
evaluation below enabled reliability checks. No physical M14 recording was
available and no service latency or real-world accuracy follows from these data.

## Diagnosis

The existing MJPEG metal proxy reproduced the
[archived input hash](../artifacts/tracking-shift-probe/summary.json),
6 of 101 correct centers and 29 wrong accepted positions with the original
tracker. Its solid hexagonal control scored 101/101 and a hollow hexagon
50/101. The original patch generator trains on solid disks. Its color axis
uses the median central color against the surroundings. The background can
be visible through the hole, while adjacent facets have opposite contrasts.

[Diagnostic replay](../artifacts/nut-v1/development/summary.json) of the
95 metal misses found a proposal within 4 px in all cases. Nine had no
positive nearby SVM margin. Among the other 86, the tracker returned 48
unconfirmed motions, 28 wrong accepted positions, nine radial outliers and
one ambiguous result. Only 12 of the 95 patches sampled at the true center
**and true scale** scored positive. On frame zero, the original 4 px
proposal near the hole scored about +0.28. A 10 px bob can therefore yield
a positive but poorly scaled candidate. Checking motion and estimating
centroids on the hole or a facet can fail even when proposal centers are
close. For comparison, the earlier [tiny and low-contrast disk probes](../artifacts/tracking-shift-probe/diagnostics.json)
showed 101 misses without a nearby positive and 101 without any nearby
proposal, respectively. Those disk failures remain open.

## Model and training

[Detector](../physiq/nut.py) · [training](../experiments/nut_train.py) ·
[coefficients](../physiq/models/nut_v1.json) · [protocol](../artifacts/nut-v1/freeze.json)

The local generator uses seed 824701 and 12,000 independent 17 × 17
luminance patches, 4,000 positive and 8,000 negative. Positive hexagonal
rings vary in rotation, translational offset, face compression, six facet
levels, opening, size, string, gradient, soft edges, noise and blur.
Negatives include misaligned or incorrectly scaled rings, solid disks,
lines, edges, corners, crosses and background. The training renderer uses
analytic distances. No video pixels, trajectories or evaluation labels
enter training.

A capped 3 × 3 morphological gradient and three box means per scale
favor compact edge rings with quiet centers and surroundings. The search
retains at most eight peaks per radius from 4 to 28 processing pixels.
For each patch, absolute differences from the exterior median are
compressed as `d/(d+32)`. Five sorted sector statistics for each of six
radial bands form 30 features. A linear SVM minimizes mean squared hinge
loss plus 0.001 times the squared coefficient norm, excluding the intercept.
SciPy L-BFGS-B trains the model. Inference uses local OpenCV and NumPy.

The dedicated acceptance threshold is **margin > 1.5**. This threshold
belongs only to nut-v1. On the weak development clip, using only a
positive margin yielded 42 wrong accepted centers. The largest observed
raw winning margin on its false detections was approximately 1.31.
The next half-unit cutoff rejected those errors. This also sacrifices
some valid blurred observations. The locked split was generated after
freezing this choice. Quality is the winning SVM margin divided by one
plus that margin. It is uncalibrated.

The original causal scene-change check examines the complete patch.
Ranking penalizes distance from the previous detection. A distant rival
within 0.25 rank units causes abstention. Accepted centers within 0.35
winning radii are averaged using positive learned margins. The position
requires current visual evidence. No dynamical model fills gaps.
A fresh detector is required per video.

## Paired synthetic evidence

[Development scores](../artifacts/nut-v1/development/scores.csv) ·
[Locked scores](../artifacts/nut-v1/locked/scores.csv) ·
[Locked totals and hashes](../artifacts/nut-v1/locked/summary.json)

The development set includes both historical proxies plus seven newly
rendered profiles with seeds 402400–402406. The locked set uses seeds
908500–908506 and excludes historical clips. The generator draws polygons
on a textured wall at 224 × 164, 20 Hz, with 81 frames per new clip.
It changes facet intensity and rotation, applies a varying horizontal
compression to the face for the dark case and averages seven exposures
for motion blur. These approximations do not simulate material optics or
three-dimensional pendulum dynamics. The scripted sinusoidal motion
only tests localization. Each method gets the same encoded bytes, pivot,
clock, camera monitor and trajectory gates. Tolerance is 4 native pixels.
A wrong accepted position counts as a false positive and a localization
miss. Frames within a clip are dependent.

| Split | Detector | Within 4 px / visible | Wrong accepted incl. hidden | Accepted hidden | Mean error on accepted visible |
|---|---|---:|---:|---:|---:|
| Development | Original learned | 98 / 760 | 132 | 2 / 9 | 8.108 px |
| Development | nut-v1 | 564 / 760 | 4 | 0 / 9 | 1.280 px |
| Development | Classical | 0 / 760 | 399 | 0 / 9 | 68.003 px |
| Locked | Original learned | 32 / 558 | 211 | 0 / 9 | 8.330 px |
| Locked | nut-v1 | 413 / 558 | 4 | 0 / 9 | 1.477 px |
| Locked | Classical | 0 / 558 | 269 | 0 / 9 | 48.773 px |

On the original metal proxy, nut-v1 scored 101/101 with 0.00750 rad
accepted angular RMSE. The locked results varied sharply. Nut-v1 localized
70/81 rotating, 78/81 dark tilted, 48/81 blurred, 77/81 small, **0/81
weak**, 67/72 visible in the obstruction clip and 73/81 with a static
distractor. It missed all five partially obstructed frames and recovered
on the first visible frame after full occlusion. Three spurious weak-case
detections and one rotating-case error remain. That single rotating error
raised accepted angular RMSE to 0.153 rad. A similar distractor gave only
**1/81** correct on development. Initialization and competing objects
remain risks. These are same-renderer samples, one clip per profile per
new split. No claim about forecast quality, smartphone generalization or
production suitability is supported.

[Detector timing](../artifacts/nut-v1/speed.json) used single-threaded
OpenCV on three runs of 101 synthetic 480 × 853 frames. Median wall time
was 67.31 ms/frame, with 6.55–9.19 s wall and 3.31–5.50 s CPU per run.
Each run had 98/101 correct centers. Timing excludes rendering, decoding,
camera checks, model loading, physics and transport. Concurrent local
workloads were uncontrolled. The model file was 1,184 bytes on Windows.

## Reproduction

From the repository root and the documented Python environment, choose
fresh destinations. The training command never overwrites existing files.
The frozen comparison used the original tracker before subsequent search
optimizations. [Runtime snapshot](../artifacts/nut-v1/runtime.zip) has
SHA-256 `119dcb3b0a016b8397f677143672a30ecd2abbcb4f33717d503393fcc2fbac3a`.
Use the snapshot for historical parity because source and model hashes
include line endings. New comparisons need new output paths and a new
freeze. These exposed seeds cannot serve as an untouched evaluation again.

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$python = (Resolve-Path .venv/Scripts/python.exe).Path
& $python -m pytest -q tests/test_nut.py
& $python -m experiments.nut_speed --out artifacts/nut-repeat/speed.json
Expand-Archive -LiteralPath artifacts/nut-v1/runtime.zip -DestinationPath artifacts/nut-repeat/snapshot
Push-Location artifacts/nut-repeat/snapshot
& $python -m experiments.nut_train --output ../rebuilt.json
& $python -m experiments.nut_probe development --out ../development
& $python -m experiments.nut_probe locked --freeze ../../nut-v1/freeze.json --out ../locked
Pop-Location
```

The original freeze command was
`python -m experiments.nut_probe freeze --out artifacts/nut-v1/freeze.json`.
The snapshot, generated data and coefficients were created with coding-agent
assistance for PHYSIQ. No third-party model or paid service was used.
Project redistribution licensing and independent student replication are
unconfirmed. Validate on independently measured and blind-annotated
recordings before considering wider use.
