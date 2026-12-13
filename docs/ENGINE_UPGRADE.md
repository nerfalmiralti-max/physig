# Pendulum engine and reliability audit · 2026-12-14

[Russian findings](../artifacts/engine-v3/REPORT_RU.md) · [HTTP contract](../backend/README.md) · [Hollow-bob model](NUT_TRACKING.md) · [Abstention](ABSTENTION_PROTOCOL.md) · [Field study](REAL_WORLD_PROTOCOL.md)

## Scope and decisions

Baseline `caa567f` already omitted temporary plots for the web worker. The [live failure](../artifacts/engine-v3/live-timeout.json) involved the previous production API. The isolated Render service reproduced the timeout with the baseline before deploying `5a5bb0a`. Scientific weights for the disk, equations, thresholds, timestamp alignment, splits and 480 px work-width cap stayed fixed. `nut-v1` has its own separate training and lock.

Hybrid search is enabled in the upgraded service. Offline defaults still use global search. The detector evaluates the full image for the first three frames, every 24th frame, small images below 100,000 work pixels, absence of relevant history or a time step outside (0, 100 ms]. Otherwise a causal image velocity centers a crop at the next expected position. Search adjacent radii and exclude edge peaks. Score fresh visual patches in full-image coordinates with the 23-feature SVM, appearance checks and fixed-background evidence. A local miss, low margin or conflict causes another global search on that same frame. Unreliable positions remain missing. No motion equation supplies observations. The camera monitor caches the absence of enough corners on the fixed reference.

This reduces the area and scales entering repeated Gaussian filters. We kept full-frame decoding, selected OpenCV's single-thread limits, retained the short metadata probe to reject browser size conflicts and left physical inference intact. The camera monitor still uses optical flow on observable backgrounds. No extra optical-flow predictor or Kalman filter was needed for this comparison. A local detector can miss a competing object outside the crop. Rechecks bound the time between full searches, without guaranteeing identity. Keep the global switch for comparisons.

The [11 paired cases](../artifacts/engine-v3/paired.jsonl) use the same input digest, pivot, width, time vector and chronological fit in both arms. All acceptance masks, model states and forecast choices matched. Maximum per-clip RMS differences were 0.140 native pixels, 0.0000121 rad for measured angles and 0.00000683 rad for available future predictions. Period differences were under 0.000001 s where defined. The 20 s and 30 s fixtures use continuous ideal motion with k = 10 and release angle 0.85 rad. The shorter fixtures have a different source. The long cases each retain one missing angle. Their hybrid truth-based future RMSE values were 0.0000263 and 0.0000515 rad. The 10 s file's 0.03047 rad compares predictions to tracked angles. This distinction matters.

## Reproduction

Use fresh output paths and the existing scientific environment. The four H.264 clips are under [clips](../artifacts/engine-v3/clips). For the broader codec comparison, restore the local files named in the [codec manifest](../artifacts/codec-probe/manifest.json) and check every hash. Run the probes serially with one API process. The staging command sends only the fixed synthetic files to the project test service. Verify its revision first.

```powershell
python -m pytest -q
python -m experiments.profile_engine --out global-new.json
python -m experiments.profile_engine --hybrid --out hybrid-new.json
python -m experiments.compare_search paired-new.jsonl
python experiments/engine_probe.py --out local-new.jsonl 5 10 10 20 30
python experiments/engine_probe.py --stage --out stage-new.jsonl 10 5 10 20 30 10 5
python -m experiments.abstention --split development --out artifacts/repeat-dev
python -m experiments.abstention --split locked --lock artifacts/repeat-dev/manifest.json --out artifacts/repeat-locked
```

The two profiles include nested calls, so never sum their timings. Process launch is a separate empty interpreter wall-clock probe. The HTTP samples include fresh worker imports. [Linux evidence](../artifacts/engine-v3/linux.json) extracts measurements from [the container job](https://github.com/nerfalmiralti-max/physig/actions/runs/49100753225) under 0.15 CPU, 512 MiB and one worker. Compare `measures` for the fixed pivot. Earlier smoke probes use a different pivot. The hosted Free CPU setting was 0.1 in the dashboard. Time per CPU second and CPU cost varied across hosts.

The [locked challenge](../artifacts/abstention-v1/locked/summary.json) has nine physically supported trials (one accepted, four ambiguous, four rejected) and twelve unsafe interpretations (zero accepted, three ambiguous, nine rejected). All three hidden clock biases remained ambiguous. Three conical cases were vetoed by geometry while retaining forecasts. Six of twelve unsafe cases were ambiguous at the model-only stage. Historical data contain 12 model-only false acceptances among 96 unsupported cases. The new study uses the small global-search track and direct angles. It cannot establish large-frame hybrid robustness. Preserve both exposed locks and create fresh sessions for independent tests.

Windows and Git may use different text line endings. Raw file digests identify the actual artifact bytes. Parsed nut coefficients matched across the working copy and committed file. For historical locks, preserve original bytes and environment. The field scoring example is synthetic. Archive physical recordings privately.

## Browser evidence

Run `node e2e/motion-budget.mjs after` in frontend with the built application at 127.0.0.1:3000. The harness checks three sizes, idle draw calls after the pointer settles, subsequent pointer wake, horizontal overflow and SVG subtree size. Its byte estimate covers one RGBA8 color buffer. It excludes browser memory, compositor copies and driver costs. The demonstration retains velocity Verlet at 120 Hz, 8 Hz angular observations and nine conditional length trajectories. A numeric array holds angles and only the forecast start needs angular velocity. SVG paths batch tick marks and sample marks. The animated background now sleeps after its entrance and pointer response. Prior drawings of the bob at negative times were removed from the release frame.

## Methods and skills used

- `superpowers:systematic-debugging` for separating transport, deployment, visual detection and numerical costs.
- `superpowers:test-driven-development` for regression cases covering tracker recovery, service limits, calibration and rendering budgets.
- `superpowers:dispatching-parallel-agents` for independent evaluation, detector and API work during the earlier engineering pass.
- `superpowers:verification-before-completion` for fresh runs, comparisons and release gates.
- `computer-use:computer-use` for inspecting Render service state, build logs and free compute settings.
- `frontend-design` for the owner-approved simplification of the overview, controls and phone setup diagram.
- `vercel-react-best-practices` for rendering cost, transient animation storage and component lifecycle review.
- `vercel:env-vars` for scoping the staging API URL to the motion workspace Preview branch.
