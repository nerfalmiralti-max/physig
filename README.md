# PHYSIQ · pendulum identification

[Public branch Preview](https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app/) · [Windows offline demo](docs/OFFLINE_DEMO.md) · [Field study](docs/FIELD_STUDY.md) · [Lab-01](hardware/lab01/README.md) · [Competition drafts](competition/README.md) · [Release evidence (RU)](artifacts/rc-5-9/REPORT_RU.md)

The isolated Preview supports optional measurements and a separate experimental hollow-bob tracker. All published scoring examples are synthetic. Independent physical validation is pending. Use short 5–10 second clips for staging and prefer the local demonstration at the event.

[Engine and browser verification](docs/ENGINE_UPGRADE.md) · [Staging measurements and limitations](artifacts/engine-v3/REPORT_RU.md) · [Blind recording protocol](docs/REAL_WORLD_PROTOCOL.md)

## Browser laboratory

Open the Next.js application to select a pivot on a recording, track the bob, inspect the fitted equations and replay the simulated motion. The frontend sends video directly to a separate scientific API. The local CLI and its calibration workflow remain available. [Run locally or configure Vercel](docs/WEB_DEPLOYMENT.md)

PHYSIQ estimates how a single planar pendulum moves from a local video and a manually supplied pivot. Version 0.2 runs a frozen visual classifier on the CPU, checks camera movement, fits three competing equations and evaluates their predictions on future measurements. Its report distinguishes forecast availability, model adequacy, the clock reference and the conditions for interpreting a coefficient physically. Validation evidence comes from synthetic trajectories and rendered videos. [Experimental results](EXPERIMENTS.md)

## Run on Windows

Run from the repository root in PowerShell. The pinned environment was exercised on 64-bit Windows with CPython 3.14.7. Once packages are installed, analysis runs offline.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-win-py314.txt
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m physiq --help
.\.venv\Scripts\python.exe -m pytest -q
```

### Synthetic video and measurements

```powershell
.\.venv\Scripts\python.exe -m physiq video --profile light --seed 15 --out artifacts/demo.avi
.\.venv\Scripts\python.exe -m physiq analyze artifacts/demo.avi --pivot 96 19 --out artifacts/demo-report
.\.venv\Scripts\python.exe -m physiq generate --profile irregular_missing --seed 21 --out artifacts/observations.csv
.\.venv\Scripts\python.exe -m physiq fit artifacts/observations.csv --out artifacts/trajectory-report
.\.venv\Scripts\python.exe -m physiq simulate --model damped --k 9 --damping 0.2 --theta0 0.7 --duration 8 --hz 30 --out artifacts/counterfactual.csv
```

### A recording

For a documented trial, copy [the metadata template](configs/trial-template.json), fill in the trial, session, provenance and pivot, then add independent clock or length measurements when available. Optionally prepare [reference annotations](configs/annotations-template.csv) before inspecting the tracker. The `recording` command exports a frame-indexed overlay and scores annotations only after identification. Use a fresh output directory for every run. [Recording and annotation workflow](docs/REAL_WORLD_PROTOCOL.md)

```powershell
.\.venv\Scripts\python.exe -m physiq recording recording.mp4 --metadata my-trial.json --annotations my-marks.csv --max-width 480 --out artifacts/first-recording
.\.venv\Scripts\python.exe -m physiq recording artifacts/demo.avi --metadata configs/synthetic-trial.json --out artifacts/try-synthetic
```

For `fit` and `analyze`, `--calibration measurements.json` takes just the inner calibration object. Without an independent time reference absolute time-dependent coefficients remain scale dependent. The `benchmark` command reproduces the historical design. The new locked scientific and visual suites have separate development and freeze commands. [Benchmark methodology](docs/UNCERTAINTY.md)

Replace the example pivot coordinates with a measurement in the **decoded, full-resolution** image. The angle uses downward image vertical as zero. The camera must be level, fixed and approximately perpendicular to the swing plane. Match the processing resolution to the apparent bob size. A successful decoder supplies timing metadata whose accuracy as a physical clock still needs independent verification. [Recording protocol](docs/REAL_WORLD_PROTOCOL.md)

```powershell
.\.venv\Scripts\python.exe -m physiq analyze recording.mp4 --pivot 952 184 --max-width 480 --out artifacts/trial
```

Use `--method classical` for the explicit OpenCV baseline and `--fixed-model linear` to fit a predefined equation. Optional `--meters-per-pixel` converts pivot-relative coordinates using a measured in-plane reference. Default smoothing uses one observation. Larger causal windows can introduce phase delay. Each run records processing settings. For an angular CSV, provide chronological `time_s,theta_rad` columns and leave unavailable angles blank. The fit command ignores synthetic truth columns.

For local video analysis use a free-motion window of up to 30 seconds, at most 3,600 frames and 256 MiB. Processing resolution is limited to 2,073,600 pixels; for larger supported sources choose `--max-width` explicitly. The detector uses the stationary background and can abstain when movement cannot be verified. Additional source-dimension limits and codec assumptions are listed in the [vision documentation](docs/AI_COMPONENT.md).

### Inspect results

| File | Contents |
| --- | --- |
| `report.json` | Input hash, software versions, tracking and calibration metadata, reason for selection or abstention, fitted parameters, conditional intervals, future evaluation and warnings |
| `trajectory.csv` | Measurements, timestamps, chronological split, independent simulation and signed residuals. For video, inspect raw versus accepted coordinates and angles alongside per-frame status |
| `diagnostics.png` | Observed angles and simulation, residuals and validation RMSE by candidate. Shading marks the held-out future. The selection rule uses robust median error and the damping criterion |
| `calibration-sensitivity.png` | Conditional HAC interval, delete-block model envelope, and the parameter range from the stated clock bound. Unavailable quantities are labeled |
| `overlay.avi` (recording workflow) | Frame-indexed view with a pivot and status-marked detections. The overlay is constant-rate for inspection. The CSV retains the analysis timestamps |

Use a distinct output directory per experiment. Read identification status and future-test status together. A model can fit its training and validation data even when later motion changes abruptly. A partial future score describes the measured frames only. An ambiguous fit retains a forecast and its model-conditional parameters. The ratio `g/L` requires a valid physical model and clock. Separate estimates of gravity and length require external information. [Derivations and limitations](docs/PHYSICS.md)

### Reproduce evaluation

```powershell
.\.venv\Scripts\python.exe -m physiq benchmark --config configs/evaluation.json --out artifacts/reproduction
.\.venv\Scripts\python.exe -m experiments.audit_checks --out artifacts/reproduced_audit.json
```

The benchmark requires an empty output directory to preserve earlier evidence. The manifest records the configuration hash, software versions and source hashes. Parameter estimates and scientific metrics should reproduce in the pinned environment. Runtime measurements depend on the machine and load. The local CLI supports trusted files and short experimental clips. Processing untrusted media as a multi-user service would require separate isolation and operational verification.

## Architecture and ownership

| Function | Implementation |
| --- | --- |
| Video decoder, frame clock, pivot calibration, quality flags | `physiq/vision.py` |
| Multiscale proposals, trained patch classifier, conventional baseline | `physiq/tracker.py`, `physiq/models/bob_svm.json` |
| ODE library, integration, fitting, conditional uncertainty, model selection | `physiq/physics.py`, `physiq/inference.py` |
| Independent truth generation, renderer, matched benchmark and audit experiments | `physiq/synthetic.py`, `physiq/benchmark.py`, `experiments/audit_checks.py` |
| Local commands, plots, JSON and CSV | `physiq/cli.py`, `physiq/reporting.py`, `physiq/io.py` |

The owner supplied the specifications. Coding agents implemented and tested this version using NumPy, SciPy, OpenCV, Matplotlib and pytest. There is no verified student implementation or independent real-data result in this checkout. Record subsequent student contributions with evidence. [Student guide](docs/STUDENT_GUIDE.md) · [AI component](docs/AI_COMPONENT.md) · [Prior art](RESEARCH.md) · [Competition requirements](docs/COMPETITION_REQUIREMENTS.md) · [Approved roadmap](ROADMAP.md)
# physig
