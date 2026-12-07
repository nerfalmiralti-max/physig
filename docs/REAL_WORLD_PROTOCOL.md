# Recording a real pendulum trial

**Status on 2026-12-05:** school or smartphone recordings collected for this project are pending. This is a proposed procedure. A simulated clip exercises the software and supplies no measurement of its real-world accuracy.

## First recording

1. Under supervision, suspend a small lightweight round bob from a secure fixed support using a light, low-stretch string. Clear the swing path. Measure the distance **from the pivot axis to the bob's center of mass** with the string taut. Take three independent readings in metres. Record the individual readings, ruler graduations, and uncertainty in locating each endpoint. A large bob or a heavy rod introduces physical-pendulum effects.
2. Mount a smartphone on a stable support. Point its optical axis perpendicular to the plane of motion, keep the image vertical using a plumb reference, and leave the phone fixed for the full take. Place a ruler with two clearly visible marks in the same plane as the bob. Frame the entire swing and pivot with a margin. Use a contrasting, uncluttered background and steady illumination. A stationary trial or an empty preview can check pivot visibility, focus, tracking size and image orientation.
3. Use ordinary real-time video, preferably 60 fps if lighting permits, or 30 fps. Disable cinematic stabilization, variable-speed playback and digital zoom if possible. Keep the original file, its metadata and its orientation. If time accuracy matters, record a separate check against an independent visible time reference. Header FPS alone cannot establish elapsed time for a variable-rate recording.
4. For the first test, draw the bob to about **25°** in the image plane, start recording, release without pushing, and keep hands clear. Preserve at least **12 complete oscillations** where feasible. Note the release frame. For the analysis input choose a continuous interval of free motion starting immediately after release. If a trim is needed, keep the original, record the timestamp mapping and verify the time intervals in the derived file.
5. In a decoded frame at the original image dimensions, click the center of the pivot. Record its `(x, y)` coordinates in pixels, with the origin at top left, x rightward and y downward. Repeat the click to estimate placement uncertainty. The rest position should lie directly below the pivot. If the two ruler marks span a known distance, their distance in metres divided by their separation in pixels gives a local in-plane scale. Camera tilt, lens distortion and different depths violate a single uniform scale.
6. From the activated environment, replace `X Y` with those two measured numbers, and point the input path to the recording. The example assumes the free-motion interval has been saved as `recording.mp4`. Details of all available flags are shown by `python -m physiq analyze --help`.

   ```powershell
   python -m physiq analyze recording.mp4 --pivot X Y --out artifacts/trial
   ```

7. Inspect timestamps, missing frames, tracking warnings and the raw trajectory before interpreting parameters. Check several center positions by hand, including turning points and central crossings. In this coordinate system the inferred angle is `atan2(x_bob − x_pivot, y_bob − y_pivot)`. Use pixel and angle units unless a scale is recorded. A varying apparent radius is a reason to inspect camera alignment, motion outside the plane, motion blur and mistaken tracking.

## Trial design and independent references

- Make independent releases near 5°, 25° and 50° if the setup safely permits, with at least three trials per setting. Alternate release order. Record the actual release angle, not just its target. Small amplitudes probe ambiguity between linear and nonlinear models. Use a distinct session, changed camera placement and a second measured length for a stronger transfer test. These counts and angles are proposed acquisition settings.
- Assign whole sessions to development or final evaluation before training or adjusting any thresholds. Reserve an untouched session. Fix the tracker settings, pivot extraction procedure, model candidates and chronological split before scoring it. Compare both trackers using the same clips, calibration, split boundaries and visible-frame references. Keep failed and partial recordings in the manifest.
- Before inspecting predictions, have a second observer label pivot and bob center on a preselected sequence of frames in each split. Sample both swing directions, turning points and short/long future horizons. Mark occlusions explicitly. Have two observers independently label a shared subset and report their disagreement in pixels and radians. A stopwatch or a separate reference timing several complete periods can test the clock independently. Tracker can be used for manual reference marks. [Tracker documentation](https://opensourcephysics.github.io/tracker-website/index.html)
- Fit on the training prefix only. Compare candidates on validation and score a single uninterrupted numerical forecast on future timestamps. Keep future labels inaccessible until settings are fixed. Compare observed and independently annotated future angles with the predictions using RMSE and MAE in radians by short and long horizon, valid frame count and lost-frame rate. Report per trial before aggregating. Frame counts do not represent independent releases.
- Report `k = g/L` in s⁻² and damping in s⁻¹ when supported. To check k independently, use measured length and a separately sourced or measured gravity value with uncertainties. Label an assumed gravity as assumed. A period-derived k from the same held-out frames is a consistency check. Report uncertainty conditional on the fitted model separately from independent measurement error. Estimate interval coverage only when the reference quantity and enough independent trials support that calculation.

## File and measurement record

Keep each original in `data/real/raw/YYYYMMDD_sessionNN_trialNN/`. Store the file unchanged alongside a plain-text or CSV manifest. Use a new output directory such as `artifacts/real/YYYYMMDD_sessionNN_trialNN/` for each run. Save the exact command and software revision or file hashes so that a second analyst can reproduce the run.

| Record for each trial | Examples of fields and units |
| --- | --- |
| Source and design | Session/trial ID, original filename, file SHA-256, date, development/evaluation assignment, number of attempted takes |
| Apparatus and camera | Three measured lengths in m, measurement resolution, bob size, reference mark spacing, device, decoded dimensions in px, nominal fps, actual timing source, tilt or stabilization settings |
| Release and calibration | Target and measured release angle in degrees, release frame, free-motion interval and original time offset, manual pivot in px, local scale in m/px if available |
| References and outcomes | Annotator ID, frame index, time in s, center in px or missing reason, processing settings, evaluation horizons, errors and warnings for successful and failed trials |

Dataset cards identify additional potential external recordings. An external recording requires its own provenance, compatible time/geometry calibration and a separately reported result. [IRIS](https://huggingface.co/datasets/rasulkhanbayov/IRIS) · [Delfys75 authors' repository](https://github.com/Alejandro-neuro/Learning_physics_from_video)
