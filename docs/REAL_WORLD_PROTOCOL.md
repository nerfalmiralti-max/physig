# Recording a real pendulum trial

**2026-12-14 update.** Start with the [phase 6–7 recording checklist and sealed study workflow](FIELD_STUDY.md) and [private directory guide](../datasets/physiq-real/README.md). The current study plan calls for a four-release pilot, then separate development and locked sessions. The locked baseline targets three lengths, four angles and two lights with three releases per feasible cell, up to 72 trials. The software workflow has run on synthetic video. Independent smartphone trials, student annotations and validation of the Lab-01 Mini M14 nut remain pending. No trial count in this protocol is a measured result.

## First recording

1. Under supervision, start with the approved apparatus and keep the swing path clear. Record whether the bob is the Lab-01 Mini M14 nut or a round reference bob. Measure the distance **from the pivot axis to the bob's center of mass** with the string taut. Take three independent readings in metres. Record the individual readings, ruler graduations, and uncertainty in locating each endpoint. A large bob or a heavy rod introduces physical-pendulum effects.
2. Mount a smartphone on a stable support. Point its optical axis perpendicular to the plane of motion, keep the image vertical using a plumb reference, and leave the phone fixed for the full take. Place a ruler with two clearly visible marks in the same plane as the bob. Frame the entire swing and pivot with a margin. Use a contrasting, uncluttered background and steady illumination. A stationary trial or an empty preview can check pivot visibility, focus, tracking size and image orientation.
3. Use ordinary real-time video, preferably 60 fps if lighting permits, or 30 fps. Disable cinematic stabilization, variable-speed playback and digital zoom if possible. Keep the original file, its metadata and its orientation. If time accuracy matters, record a separate check against an independent visible time reference. Header FPS alone cannot establish elapsed time for a variable-rate recording.
4. For the first development test, use a target near **10°** in the image plane, start recording, release without pushing, and keep hands clear. Preserve **12 complete oscillations** where feasible. Note the release frame. For the analysis input choose a continuous interval of free motion starting immediately after release. If a trim is needed, keep the original, record the timestamp mapping and verify the time intervals in the derived file.
5. In a decoded frame at the original image dimensions, click the center of the pivot. Record its `(x, y)` coordinates in pixels, with the origin at top left, x rightward and y downward. Repeat the click to estimate placement uncertainty. The rest position should lie directly below the pivot. If the two ruler marks span a known distance, their distance in metres divided by their separation in pixels gives a local in-plane scale. Camera tilt, lens distortion and different depths violate a single uniform scale.
6. Complete the blinded packet below before running analysis or opening a tracking overlay. In this coordinate system the inferred angle is `atan2(x_bob − x_pivot, y_bob − y_pivot)`. A varying apparent radius is a reason to inspect camera alignment, motion outside the plane, motion blur and mistaken tracking.

## Earlier exploratory matrix

This smaller design remains available for development. It does not replace the locked protocol. The legacy single-recording commands below use a binary visibility CSV. Use the [new annotation tool](FIELD_STUDY.md) for ambiguous observations and the four-arm study.

Reserve distinct **whole sessions** for `development` and `locked_evaluation` before capture. Repeat the planned design on a different day with the camera remounted and the lengths remeasured. Keep every original, derivative and annotation from one release in one split. Change a single factor at a time in the smaller comparison blocks.

| Block | Conditions per split | Repetitions and interpretation |
| --- | --- | --- |
| Free, planar reference | Two measured lengths × targets near 10°, 30°, 60° and 90°, same M14 bob, even light, manual release | Three independent releases per available cell, up to 24 trials. Interleave target order. Record actual angle and release method. |
| Appearance and illumination | At one length and 30°, cross M14 and round reference with even and uneven light | Three releases per cell, reuse matching reference trials only once in totals. Record orientation, shine, background and apparent bob diameter. |
| Release | Manual and automatic where available, fixed length, angle, bob and light | Three independent releases per method. Record failed triggers and any initial push. |
| Visibility and camera | Brief full obstruction with reappearance, low contrast, and camera displacement as separate trials | Three releases per condition. The first two challenge observation of supported motion. The third invalidates a fixed image pivot. |
| Outside the model | Out-of-plane motion, moving support or an externally driven change where the supervised setup permits | Three trials per available condition, log onset from an independent observation. A change confined to the held-out future tests prediction, beyond the information available for model selection. |

Skip settings outside the apparatus's approved operating range and record why. A near-horizontal release can violate the taut-string assumption. Flag slack, impacts, twist, visible precession and geometry problems before opening predictions. Retain the intended and observed class in the log. A mechanical exception needs its own stratum. A second observer should review disputed labels before unblinding.

## Blind packet and post-fit scoring

Keep originals, frame exports, reports and overlays in a private, unsynced local directory. Example paths use a sibling directory outside this checkout. Use anonymous session and trial identifiers such as `20261213_S01_T03`. Limit access to the approved team, avoid faces, and obtain permission before capture or sharing. The tools run locally on trusted recordings. Use a fresh directory for each packet and run.

1. Save the sensor original unchanged. If using a derived time window, store it separately as `window.mp4` with its source hash, frame mapping and time offset. Use the exact same file for annotation and analysis. The local engine accepts up to 30 s, 3,600 frames and 256 MiB. Keep longer originals intact.
2. Copy the [trial template](../configs/trial-template.json). Set the trial and session identifiers, `source_kind` to `physical_recording`, the preassigned split, a source description and the independently measured pivot. Use the [calibration schema](CALIBRATION.md) for lengths, timing, scale and bounds. Keep additional acquisition fields in a separate log. The CLI rejects unknown metadata keys.
3. Select frame indices in advance using the raw recording only. Sample every split, both directions, extremes and crossings. Include **every frame** from before an obstruction through a predeclared reappearance window. This example assumes a 300-frame window. Replace the paths and indices with the trial's actual values. Ranges are inclusive and zero based.

```powershell
$py = '.\.venv\Scripts\python.exe'
$trial = '..\PHYSIQ-private\20261213_S01_T03'
Copy-Item -LiteralPath configs/trial-template.json -Destination "$trial\trial.json"
& $py -m experiments.field prepare "$trial\window.mp4" --frames 0 30 60 90-120 145 190 220 245 270 299 --out "$trial\blind"
```

4. Give each observer a separate copy of the packet. It contains decoded PNGs at native size, a frame and video manifest, and a blank `marks.csv`. No track or pivot is drawn. In an image viewer with pixel-coordinate readout, mark the center of the visible bob and the pivot. For a nut use the projected center of the outline, recording any ambiguity in `event`. Fill `annotator` with a pseudonym, `visible` with `true`, and both coordinate pairs in source pixels. For a fully hidden bob enter `false` and leave center coordinates blank. Never interpolate a mark. If a required mark cannot be established, retain the failed packet and log the reason.
5. Return each observer's completed CSV before opening predictions. Keep the original manifests and record SHA-256 digests of the packet, trial metadata and returned labels in the session log. For multiple annotators, concatenate the rows under one header in `blind/marks.csv`. Each annotator must complete that packet's frame set. Freeze model files, code revision, processing width, calibration, label plan and tolerance before unlocking evaluation. Hash comparisons detect accidental mismatches. Custody of the blind split and independent references remains a team responsibility.
6. Run the existing recording workflow after the labels are sealed. The CLI fits the models before reading annotations. The second command verifies that the source hash, dimensions, decoded count, trajectory, annotation digest and preselected indices agree. The example uses the existing workbench tolerance of 4 native pixels. Justify the value for the actual resolution and observer repeatability on development sessions. Set it before testing.

```powershell
& $py -m physiq recording "$trial\window.mp4" --metadata "$trial\trial.json" --annotations "$trial\blind\marks.csv" --method learned --max-width 480 --out "$trial\learned"
& $py -m experiments.field score "$trial\learned" --packet "$trial\blind" --tolerance-px 4 --out "$trial\learned-scores.json"
```

Repeat with `--method classical` and a new report and score path. For a separately frozen nut model use `--method nut` on the same frames. Do not choose an arm after seeing its score. If a teacher independently timed several consecutive full cycles on the same release, pass their measured elapsed seconds divided by the cycle count as `--period-s` to the score command. Record the reference instrument, start and end events, window, repetitions, uncertainty and whether it also calibrated the clock.

## Reading the field metrics

| Measurement | Denominator and limitations |
| --- | --- |
| Pixel and angular error | Per annotator, mean Euclidean position error in native px and wrapped angle MAE and RMSE in rad on accepted visible labels. Wrong accepted centers remain in these errors. |
| Coverage and misses | Accepted visible labels divided by visible labels. `missed_visible` counts missing measurements. A wrong accepted center beyond tolerance contributes one false positive and one false negative. Each hidden acceptance is also a false positive. |
| Recovery | Each adjacent hidden-to-visible transition starts a timer. Report seconds from first reappearance to the first accepted center within tolerance. Zero is immediate recovery. A gap, another occlusion or end of labels before recovery gives `null`. An empty list means no observed transition. |
| Period | Median interval between consecutive rising zero crossings of the full conditional simulation, interpolated in elapsed time. Report signed estimate minus independent period. Fewer than two crossings, a missing prediction or a time step over three median intervals suppresses the estimate. A damped finite-amplitude period can vary over time. This is a trial-level consistency check. |
| Forecast | Wrapped MAE and RMSE against visible independent marks in the final 20% of timestamps. Score available predictions even on missed detections. Separate tracked-observation metrics appear under `evaluation` in the original report. |
| Processing | `runtime_s` reports input and tracking, then calibration, fitting and assessment. These times exclude report writing, display overlay, manual annotations and transport. Log end-to-end time separately. |

Always retain the scientific decision and reference quality beside the errors. A conditional forecast can survive a model or geometry veto. A low forecast error cannot validate an unknown time scale. The [abstention protocol](ABSTENTION_PROTOCOL.md) defines separate model and physical interpretation outcomes.

## Trial design and independent references

- Before inspecting predictions, have a second observer label pivot and bob center on a preselected sequence of frames in each split. Sample both swing directions, turning points and short/long future horizons. Mark occlusions explicitly. Have two observers independently label a shared subset and report their disagreement in pixels and radians. A stopwatch or a separate reference timing several complete periods can test the clock independently. Tracker can be used for manual reference marks. [Tracker documentation](https://opensourcephysics.github.io/tracker-website/index.html)
- Fit on the training prefix only. Compare candidates on validation and score a single uninterrupted numerical forecast on future timestamps. Keep future labels inaccessible until settings are fixed. Compare observed and independently annotated future angles with the predictions using RMSE and MAE in radians by short and long horizon, valid frame count and lost-frame rate. Report per trial before aggregating. Frame counts do not represent independent releases.
- Report `k = g/L` in s⁻² and damping in s⁻¹ when supported. To check k independently, use measured length and a separately sourced or measured gravity value with uncertainties. Label an assumed gravity as assumed. A period-derived k from the same held-out frames is a consistency check. Report uncertainty conditional on the fitted model separately from independent measurement error. Estimate interval coverage only when the reference quantity and enough independent trials support that calculation.

## File and measurement record

Store the file unchanged alongside a plain-text or CSV manifest. Save the exact command and software revision or file hashes so that a second analyst can reproduce the run. If working inside the checkout, `data/real/` and `artifacts/real/` are ignored by Git. Git exclusions do not provide access control.

| Record for each trial | Examples of fields and units |
| --- | --- |
| Source and design | Session/trial ID, original filename, file SHA-256, date, development/evaluation assignment, number of attempted takes |
| Apparatus and camera | Three measured lengths in m, measurement resolution, bob size, reference mark spacing, device, decoded dimensions in px, nominal fps, actual timing source, tilt or stabilization settings |
| Release and calibration | Target and measured release angle in degrees, release frame, free-motion interval and original time offset, manual pivot in px, local scale in m/px if available |
| References and outcomes | Annotator ID, frame index, time in s, center in px or missing reason, processing settings, evaluation horizons, errors and warnings for successful and failed trials |

Dataset cards identify additional potential external recordings. An external recording requires its own provenance, compatible time/geometry calibration and a separately reported result. [IRIS](https://huggingface.co/datasets/rasulkhanbayov/IRIS) · [Delfys75 authors' repository](https://github.com/Alejandro-neuro/Learning_physics_from_video)
