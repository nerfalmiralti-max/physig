# PHYSIQ field study · enrollment, blinding and evaluation

**IMPLEMENTED digital workflow. OWNER ACTION REQUIRED for collection. BLOCKED for independent physical validation.** No real video, participant annotations, rig acceptance, release comparison or independent measurement was available in the repository on 2026-12-14. The supplied example uses an existing simulator. Do not include it in physical trial counts.

## One recording checklist

1. Confirm permission, adult supervision and [apparatus acceptance](../hardware/lab01/README.md) before using a physical rig. Start with an approved low-angle manual release. Keep people and the phone clear of the swept path. Withhold any angle or automation setting that has not been cleared. A near-horizontal release risks slack, impacts and out-of-plane motion.
2. Allocate a pseudonymous session and trial **before** recording. Measure taut pivot-to-center-of-mass length three times. Record the readings, end-point and ruler uncertainty, measured initial angle and its bound, lighting, bob, release method, background, camera position and independent plumb direction. Place a scale in the oscillation plane. Keep genuinely unknown measurements absent.
3. Fix the phone on a tripod perpendicular to the motion plane. Lock framing, focus and exposure when possible. Disable digital zoom changes, cinematic stabilization and slow motion. Keep pivot and entire swing in view. On a pilot check the bob is clearly distinguishable at the analysis width of at most 480 px. Aim for a diameter around 12–24 working pixels as a planning heuristic only. Log measured diameter and verify visibility under each light.
4. Start ordinary 720p, 30 Hz H.264 MP4 before release. Release without pushing. Leave the phone fixed. Preserve the unmodified original. Avoid personal identifiers. Record twelve free cycles if feasible. Mark the first free frame and any perturbation independently, before seeing predictions. Track failed takes and exclusions.
5. For a server demonstration use an approved 5–10 s excerpt within 32 MiB. A synthetic 10 s portrait took 48.183 s in a [direct Preview test](../artifacts/engine-v3/mobile-branch.json). One 30 s request took 116.593 s, close to the deadline. Different phones, codecs and timing can fail. Use the offline engine for the study. It accepts a continuous window up to 30 s, 3,600 frames and 256 MiB within the [engine limits](../physiq/vision.py). Preserve longer originals, source hashes and exact frame/time mapping. Do not count multiple windows as independent releases.
6. Measure each analysis pivot independently in decoded pixels. Use an independent elapsed-time check where available. If a separate observer times a period, log the same-direction crossings, elapsed seconds, number of cycles, instrument and uncertainty. A PHYSIQ simulation or a period used to tune the clock cannot serve as an independent reference.
7. Transfer the **exact** analysis window privately. Seal the metadata and blinded annotations below. Keep locked predictions unavailable to developers until the recording plan, classifiers, thresholds, labels and evaluation settings are frozen.

## Collection order

| Group | Design and use |
| --- | --- |
| Pilot | Four separate manual trials on one approved short length. Take two near 10° in even light, one near 10° with a second stable light direction, then one near 30° if cleared. Check geometry, camera timing, compression, safe clearance and observer disagreement. Keep failed recordings and a reason. No pilot may enter evaluation. |
| Development | Fresh sessions after remounting. Compare bob visibility, scale, pixel tolerance, missing marks and calibration. Use this material only to fix settings and eligibility rules before the locked release. |
| Locked baseline | Three approximate nominal lengths 20, 30 and 40 cm × four angles near 10°, 30°, 60° and 90° × two stable lighting conditions (even, side) give 24 planned cells. Three independent releases per cell yield 72 **planned** trials. Prefer separate remounted sessions for the three replicates. Randomize feasible order within safety constraints. Keep release mode and bob fixed. Record actual measured values. Document unsafe or impossible cells and their reduced denominator. |
| Bob comparison | If a second approved bob is available, add a matched appearance block at one measured length, 30° and both lights. Retain standard round and metallic hollow bobs as distinct subgroups. Never duplicate a trial to fill a cell. |
| Release comparison | Only after hardware acceptance. Pair three or more manual and three or more automatic releases per matched session, bob, length, angle and light. Alternate the order. Record missed triggers. Align the first free frame using video only, with repeatable direction and matching timebase. |
| Unsupported motion | Fresh dedicated sessions with one challenge at a time. Predeclare the condition, expected class and onset. Keep results separate from baseline. |

A whole release and all of its derivatives, reshoots from the same mounted session and annotation copies remain in **one** split. Use new session identifiers after remounting on a different occasion. Keep physical phenomena with inadequate evidence labeled `uncertain`. Never infer eligibility from model outcomes. The custody officer must review conditions before annotation and keep the locked material away from tuning. Hashing cannot detect every re-encode, mislabeled origin or unreported shared session.

### Safe challenge design

- Camera movement and projection problems can be tested from a separate fixed oblique camera or a planned digital pan of a dedicated take. Mark digital changes as derived in the provenance and retain the original. Physical out-of-plane motion requires explicit local safety approval. Projection errors challenge geometry, not necessarily the swing equation.
- Use a foreground screen outside the swept volume or a derived mask to hide the bob briefly. Reduce contrast with a different stationary backdrop. Predeclare these as supported motion with challenged visibility unless the motion itself is outside the model. Mark every hidden and reappearance frame.
- An incorrect pivot or clock can be introduced in copied measurement metadata of a dedicated take, with the independently correct reference archived separately. Never pass an intentionally biased value as the truth. Keep a wrong pivot separate from manual pivot annotations. Invalidate gravity comparison if the reference itself is challenged.
- Film a slowly moving paper marker for non-pendulum motion. Use an independently approved existing interrupted-motion recording for a disturbance or omit that condition. Never reach into an active arc. A disturbance strictly in the final holdout is a forecast shock and cannot test pre-forecast rejection.
- Use independent sessions for every group. A trial with slack, impact, unforeseen intervention or uncertain setup remains in the attempt log even if unusable. Publish attempts, exclusions and availability separately.

## Commands

Use the installed [scientific environment](../README.md) from the checkout root. The desktop observer also requires Tk. The default private tree is [documented here](../datasets/physiq-real/README.md). For a different directory pass `--root PATH` before **every** subcommand.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m experiments.field_study init
& $py -m experiments.field_study new P01 S01 pilot mp4
```

Fill `datasets/physiq-real/private/metadata/P01.json`. Place the original or analysis window at `datasets/physiq-real/private/pilot/P01.mp4`. Complete each draft before creating the next one. The registry checks **all** enrolled metadata before packet creation, freezing or verification. The table is the data dictionary. The executable schema is [template and validate](../experiments/field_study.py).

| Field | Rule |
| --- | --- |
| schema, trial_id, session_id, split, extension, source_kind | Generated by `new`. Use one unique trial per independent release. Short pseudonyms begin with a letter. The split and source kind must agree. Do not identify a person. |
| permission, provenance, camera | Enter `approved` only after obtaining actual permission. Describe source, independent acquisition date and method, tripod alignment, orientation, stabilization and timebase. Keep ownership documentation private. |
| light, bob, target_cm, target_deg | Use repeatable labels. These numerical values are the nominal design cell only. Use null if absent and never infer measured length from the cell. |
| condition, truth | Consistent condition name for stratification and one of `supported`, `unsupported`, `uncertain`. A supported trial is a free, planar stationary-pivot observation eligible for physical interpretation under its recorded geometry and clock. Record uncertainty if eligibility cannot be established. |
| pivot_px | Measured [x,y] on the decoded source, origin at upper left, right/down positive. Independent of annotation pivots. |
| measurements | Uses the [same calibration validator](../backend/measurements.py) as the web service. Require release_method manual, automatic or other. Include only known quantities. Examples of supported names are length_m, length_bound_m, length_source measured, initial_angle_rad, initial_angle_bound_rad, vertical_rad, vertical_bound_rad, geometry, position_bound_px, pivot_bound_px, reference_distance_px, reference_distance_m, clock and gravity_reference. See the [exact contract](../backend/README.md). Use SI and radians. The vertical angle is measured from image down toward image right. Use an independently sourced gravity reference with provenance and bound only. |
| period_s, period_bound_s, period_source | Independent positive period in seconds, its bound and instrument description. Use null if unavailable. Keep raw cycles and timing records. |
| original, window_mapping | Both null for the unchanged input. Otherwise put the original under originals/ and give its anonymous filename, frame bounds, timestamps, transformation, any changed dimensions and original-to-analysis mapping. Never include personal directory paths. |
| notes | Record raw length readings, uncertainty method, camera distance, bob size, timing checks, target exceptions, release frame, planned annotation sample and independent observations. Record setup approvals in the private log. |

For a **300-frame** window the following example samples all chronological segments. Replace it with the predeclared indices. Use `0-299` to label every frame. Include adjacent frames through occlusion, reappearance and across rising crossings. Budget disk space for original-size PNG images. Never select indices using output quality.

```powershell
& $py -m experiments.field_study packet P01 --frames 0 15 30 45 60-90 120 150 180 200 230 240-299
& $py -m experiments.field_study annotate P01 A
```

Give each observer a separate private copy of the packet without earlier drafts, reference coordinates, model overlays or results. For independent second labels use another identifier, e.g. `B`, on at least one preselected release per sampled condition when possible. Collect each CSV in `annotations/P01/`. The PNG files and their decoder times are bound to the input. Use the **annotate** window for this workflow. The blank legacy marks.csv is for the older single-trial tool only.

| Control | Action |
| --- | --- |
| Right click, then left click | Set pivot, then mark the projected bob center. A nut uses the outline center. Pivot remains available until replaced. Recheck on every frame. |
| Left / Right | Step one assigned frame. The full schedule enables frame-by-frame navigation. |
| Z | Toggle 4× display magnification around the pointer. Positions remain in native pixels. |
| O / A | Mark fully occluded or ambiguous. Both omit coordinates. Never guess an invisible center. |
| Delete / Enter | Clear the current observation or export when all labels are complete. Close and reopen to resume the private draft. A completed CSV cannot be overwritten. |

Register all trials in the group. Justify the tolerance in **native pixels** on development footage before opening evaluation. Four pixels is only the workbench example. Keep the printed digest outside this dataset with independent custody. Reuse it verbatim, even on a new machine.

```powershell
$seal = & $py -m experiments.field_study freeze pilot Pilot1 --tolerance-px 4
$seal
& $py -m experiments.field_study verify Pilot1 $seal
& $py -m experiments.field_study evaluate Pilot1 $seal Run1
```

Use a new output name on each replay. For a locked dataset replace `pilot` with `locked-evaluation` and assign a fresh lock name. The other groups use `development`, `unsupported-motion` and `release-comparison`. Freeze every group before unblinding. A locked release cannot be frozen a second time, even under another ID. Any later tuning with locked data retires that evaluation. Run `& $py -m experiments.field_study retire Pilot1 $seal 'Used for development'` with the affected lock and real reason. Preserve the entire old dataset root privately. For the next study archive retired metadata, keep the manifest and retirement record for collision checks, then enroll truly new sessions. Never change a frozen set to improve its score.

## Reproducibility and reading the output

Use `& $py -m experiments.field_study --root artifacts/real/rehearsal01 demo` in an empty location to rehearse on a deterministic synthetic video with complete renderer labels. The command renders 201 frames including 17 occluded frames. It does not produce physical evidence. The [rehearsal record](../artifacts/field-workflow/README.md) describes the executed run.

- The sealed manifest binds input and original SHA-256, metadata, packet and observer hashes, split, engine and evaluation files, both SVM weights, software revision, scientific library versions, comparison thresholds and metric definitions. Preserve exact file bytes and line endings. The checker tolerates platform strings and unrelated Git revisions when the underlying frozen source, models, package versions and data match. It runs before and after inference. Keep the original Git revision plus any local code changes. A digest is not a signature. Use trusted local videos only and a private access-controlled copy.
- Each arm runs on identical decoded dimensions and timestamp samples with a 480 px width cap, no temporal smoothing and reliability enabled. Compare learned global search, learned hybrid search, experimental nut-v1 and classical detection. All marks and independent period are scored **after** the scientific decision. A manual, independent external comparator may use Tracker to label the predeclared frames on the unmodified file with no automatic PHYSIQ marks. Preserve Tracker version, source, frame mapping, origin and axes, export native coordinates, and compare to a distinct observer under the same tolerance. No external scores are claimed.
- See `results/Run1/report.json` for all denominators, per-observer errors, candidate parameters, matched comparisons, failure examples, subgroup results, scientific decisions, model hashes and resource estimates. `comparison.csv` is one row per trial and arm. `comparison.svg` displays trial means with contributing counts. Each arm has its own trajectory CSV. Timing covers decoding, tracking, calibration and fitting. Process CPU seconds divided by elapsed seconds estimates equivalent busy cores. RSS before and after includes the running Python process. It is not a peak or an isolated model allocation.
- Report labels independently. Ambiguous frames are unscorable. Wrong accepted centers are both false positives and misses, including in conditional localization error. The normalized mean error divides by the source diagonal. Recovery starts at an adjacent hidden-to-visible transition and ends at the first correct accepted center. Missing labels censor episodes. Observer disagreement reports status differences, Euclidean and angular discrepancies. Inter-observer differences indicate reference uncertainty, not algorithm performance.
- Fit only on the first 60% of timestamps and compare using the next 20%. Per-candidate future simulations are descriptive and never reselect an equation on the last 20%. For each candidate and chosen forecast keep residuals against the tracker distinct from wrapped errors against visible reference marks, including missed detections. Crossing phase is unavailable without enough adjacent observations and matched rising events. Residual autocorrelation requires consecutive scored pairs. A standalone reference period is compared to the median interval between rising crossings in the full numerical curve. Group model outcomes by target angle and inspect actual measured angle in the metadata.
- Model-only outcomes follow the [abstention audit](ABSTENTION_PROTOCOL.md). The stricter field decision counts an acceptance only for a single model conditional on reference and geometry, ambiguity for a conditional hypothesis and rejection for unavailable or compromised interpretation. Error states and no-track cases remain visible. Distinguish no tracking, insufficient observations and optimizer failure from a scientific mismatch. Count refusals on supported trials as lost yield. Exclude uncertain truth from correct or false acceptance claims. A forecast may still exist after rejection. Use per-condition cells for scientific comparisons, particularly when the challenge group includes supported visibility problems.
- Interpret nonlinear k as g/L only conditionally. A supplied measurement of length and independent clock with geometry and a supported model can permit g = kL. The length, clock and fit bounds propagate through the existing calibration routine. Coordinate sensitivity uses directional refits. Compare interval widths and availability across missing fractions, models and conditions. Reference coverage is descriptive at the central value of independently supplied gravity divided by measured length. Check reference bounds separately and never count a missing interval as a success. Linear effective frequency, model ambiguity, unknown timing, FPS substitution and geometric failures limit physical interpretation. These intervals do not cover all biases, including vertical misalignment and model misspecification.
- Frame rows are not independent samples. The table averages available observer metrics within each release. An arm contrast is hybrid minus comparator on jointly scored trials with each metric's own count. Report mean, median, sample SD and missing outcomes. A descriptive 95% percentile bootstrap of equal-weight session means uses 2,000 resamples with seed 4141 only when at least ten independent sessions contribute. Interpret with caution under small counts, overlapping conditions or nonrandom session selection. Do not infer significance from the synthetic rehearsal.
- Release comparison groups by session, condition, nominal length, target angle, bob, light and truth. Report each method's sample SD of the measured initial angle, fitted initial velocity, estimated period, parameters and tracking yield alongside selected-model counts. Trajectory differences use only identical elapsed timestamps with accepted pairs. Avoid claims from unmatched time grids, unmatched support or differing actual lengths. Treat velocity at the first analyzed frame as a proxy, never an independent sensor measurement. A claim of mechanical improvement needs repeated matched sessions, independently verified triggers and measured uncertainty.
