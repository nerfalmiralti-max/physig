"""Reproducible paired video benchmark on independently rendered synthetic workbenches."""

from __future__ import annotations

import argparse
from collections import Counter
import cProfile
import dataclasses
import json
from pathlib import Path
import platform
import pstats
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from zipfile import ZIP_DEFLATED, ZipFile

import cv2
import numpy as np
from scipy.integrate import solve_ivp

from physiq.inference import analyze
from physiq.io import write_csv, write_json
from physiq.reporting import digest, environment, future_errors
from physiq.scene_quality import TrackingOptions
from physiq.tracker import MODEL_PATH
from physiq.vision import track_video


CONFIG = Path("configs/vision_v02.json")
SOURCES = [Path(__file__), CONFIG, MODEL_PATH, *map(Path, (
    "physiq/tracker.py", "physiq/vision.py", "physiq/scene_quality.py", "physiq/inference.py",
    "physiq/physics.py", "physiq/reporting.py"))]
ARMS = {
    "A": ("classical", None),
    "B": ("learned", None),
    "C": ("learned", TrackingOptions()),
    "without_temporal_rank": ("learned", TrackingOptions(temporal_ranking=False)),
    "without_background_rejection": ("learned", TrackingOptions(background_rejection=False)),
    "without_quality_filter": ("learned", TrackingOptions(quality_filter=False)),
}


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf8"))


def signature() -> dict:
    return {p.name: digest(p) for p in SOURCES}


def freeze_protocol(path: Path):
    bundle = path.with_suffix(".zip")
    if path.exists() or bundle.exists():
        raise ValueError("Choose a fresh freeze filename to preserve the archived protocol.")
    members = [CONFIG, MODEL_PATH, Path("experiments/vision_v02.py"), *sorted(Path("physiq").glob("*.py"))]
    with ZipFile(bundle, "x", ZIP_DEFLATED) as archive:
        for source in members:
            archive.write(source, source.as_posix())
    write_json(path, dict(sha256=signature(), targets=read(CONFIG)["targets"], environment=environment(),
                          archive=bundle.name, archive_sha256=digest(bundle),
                          scope="Code snapshot, stimulus recipe, random seeds, thresholds and paired scoring"))


def score_frozen(tracks: Path, out: Path, freeze: Path):
    recorded = read(tracks/"summary.json")
    if recorded["freeze_sha256"] != digest(freeze):
        raise ValueError("The tracking run and requested frozen scientific package differ.")
    info = read(freeze)
    archive = freeze.with_suffix(".zip")
    if digest(archive) != info["archive_sha256"]:
        raise ValueError("The protocol source archive checksum differs.")
    with TemporaryDirectory() as tmp, ZipFile(archive) as bundle:
        # Only restore the local source/recipe allowlist, irrespective of archive contents.
        members = [CONFIG, MODEL_PATH, Path("experiments/vision_v02.py"), *sorted(Path("physiq").glob("*.py"))]
        for p in members:
            if p.as_posix() in bundle.namelist():
                restored = Path(tmp)/p
                restored.parent.mkdir(exist_ok=True, parents=True)
                restored.write_bytes(bundle.read(p.as_posix()))
        subprocess.run([sys.executable, "-m", "experiments.vision_v02", "score",
                        "--tracks", str(tracks.resolve()), "--out", str(out.resolve()), "--snapshot-worker"],
                       cwd=tmp, check=True)


def fresh_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=False)


def render(path: Path, cfg: dict, case: dict) -> tuple[dict, list[dict]]:
    """Use dense DOP853 dynamics and analytic illumination on a textured, occluding surface."""
    rng = np.random.default_rng(case["seed"])
    w, h, profile = case["width"], case["height"], case["profile"]
    scale = cfg["recorded_per_physical_second"]
    recorded = np.arange(cfg["frames"])/cfg["fps"]
    physical = recorded/scale
    pivot = (round(.49*w), round(.13*h))
    length = h*(.53 if profile == "distant" else .63)
    radius = h*({"distant": .018, "motion_blur": .054}.get(profile, .042))
    k = float(rng.uniform(8.5, 12))
    damping = .16 if profile in ("compression", "low_contrast", "vibration") else 0.
    model = "damped" if damping else "ideal"
    a0 = float(rng.uniform(.62, .95))
    sol = solve_ivp(lambda t, q: [q[1], -k*np.sin(q[0])-damping*q[1]],
                    (0., float(physical[-1])), [a0, .03], method="DOP853",
                    rtol=2e-11, atol=1e-12, dense_output=True)
    if not sol.success:
        raise RuntimeError(sol.message)
    theta = sol.sol(physical)[0]
    yy, xx = np.mgrid[:h, :w]
    grain = rng.normal(0, 1.8, (h, w))
    wall = 170 + 21*xx/w - 32*yy/h + 9*np.sin(xx/(.047*w) + .7*np.sin(yy/(.12*h))) + grain
    wall = np.uint8(np.clip(wall[..., None] + [8, 5, -1], 0, 255))
    # Distributed board fasteners, ruled lines, circular clutter and shadows have fixed identity.
    for _ in range(48):
        xy = tuple(map(int, rng.integers([0, 0], [w, h])))
        color = tuple(map(int, rng.integers(85, 172, 3)))
        if rng.random() < .5:
            end = (xy[0]+int(rng.integers(2, w//7)), xy[1]+int(rng.integers(-7, 8)))
            cv2.line(wall, xy, end, color, 1, cv2.LINE_AA)
        else:
            cv2.circle(wall, xy, int(rng.integers(2, max(4, round(radius*1.3)))), color, -1, cv2.LINE_AA)
    cv2.putText(wall, "B-17", (w//13, h//3), cv2.FONT_HERSHEY_SIMPLEX, h/430, (112, 105, 94), 1, cv2.LINE_AA)
    cv2.circle(wall, pivot, 4, (95, 91, 83), -1, cv2.LINE_AA)
    centers = np.column_stack((pivot[0]+length*np.sin(theta), pivot[1]+length*np.cos(theta)))
    codec = "mp4v" if profile == "compression" else "MJPG"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), cfg["fps"], (w, h))
    if not writer.isOpened():
        raise RuntimeError(f"Cannot open {codec} output {path}")
    body = np.array([132, 149, 157] if profile == "low_contrast" else [41, 65, 100])
    axis_ratio = .74 if profile in {"workshop", "motion_blur"} else 1.
    labels = []
    try:
        for i, (cx, cy) in enumerate(centers):
            visibility = "visible"
            if profile == "occlusion":
                visibility = "hidden" if 49 <= i < 62 else "partial" if 89 <= i < 102 else "visible"
            frame = wall.copy()
            pos = (round(cx), round(cy))
            cv2.line(frame, pivot, pos, (126, 126, 125), 1, cv2.LINE_AA)
            if profile == "moving_decoy":
                decoy = (round(w*(.50+.23*np.sin(.081*i+.75))), round(h*(.71+.05*np.cos(.067*i))))
                cv2.circle(frame, decoy, round(radius*1.1), (62, 73, 88), -1, cv2.LINE_AA)
            if visibility != "hidden":
                cv2.ellipse(frame, (pos[0]+3, pos[1]+3), (round(radius), round(radius*axis_ratio)),
                            15, 0, 360, (141, 139, 134), -1, cv2.LINE_AA)
                # Rasterize continuous pixel coverage with offset highlight and elliptical silhouette.
                x0, x1 = max(0, int(cx-radius-2)), min(w, int(cx+radius+3))
                y0, y1 = max(0, int(cy-radius-2)), min(h, int(cy+radius+3))
                dx = (xx[y0:y1, x0:x1]-cx)/radius
                dy = (yy[y0:y1, x0:x1]-cy)/(axis_ratio*radius)
                d = np.hypot(dx, dy)
                alpha = np.clip(.5 + (1-d)*radius, 0, 1)
                specular = 38*np.exp(-((dx+.25)**2+(dy+.32)**2)/.12) - 9*dy
                patch = frame[y0:y1, x0:x1]
                patch[:] = np.clip((1-alpha[..., None])*patch + alpha[..., None]*(body+specular[..., None]), 0, 255)
            if visibility == "partial":
                cv2.rectangle(frame, (pos[0]+1, pos[1]-round(radius)-2),
                              (pos[0]+round(radius)+5, pos[1]+round(radius)+4), (155, 166, 179), -1)
            shift_x, shift_y = (7, -4) if profile == "vibration" and (24 <= i < 41 or 88 <= i < 118) else (0, 0)
            if shift_x:
                frame = cv2.warpAffine(frame, np.float32([[1, 0, shift_x], [0, 1, shift_y]]),
                                       (w, h), borderMode=cv2.BORDER_REFLECT_101)
            if profile == "motion_blur":
                kernel = np.zeros((7, 7), np.float32)
                kernel[3] = 1/7
                frame = cv2.filter2D(frame, -1, kernel)
            if profile == "compression":
                ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 26])
                if not ok:
                    raise RuntimeError("JPEG compression failed.")
                frame = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
            frame = cv2.convertScaleAbs(frame, alpha=1+.035*np.sin(i*.19), beta=3*np.sin(i*.093))
            writer.write(frame)
            labels.append(dict(frame_index=i, recorded_time_s=float(recorded[i]), physical_time_s=float(physical[i]),
                               theta_truth_rad=float(theta[i]), x_truth_px=float(cx+shift_x),
                               y_truth_px=float(cy+shift_y), visibility=visibility, camera_moved=bool(shift_x)))
    finally:
        writer.release()
    settings = {**case, "synthetic": True, "model": model, "k": k, "damping": damping, "theta0": a0,
                "pivot_px": list(pivot), "bob_radius_px": radius, "pendulum_radius_px": length,
                "codec": codec, "recorded_duration_s":float(recorded[-1]), "reference_duration_s":float(physical[-1])}
    return settings, labels


def measurement_rows(rows: list[dict], truth: list[dict], tolerance: float) -> list[dict]:
    records = []
    for row, label in zip(rows, truth, strict=True):
        if row["frame_index"] != label["frame_index"] or abs(row["time_s"]-label["recorded_time_s"]) > .001:
            raise ValueError("Encoded frame/time alignment differs from the simulation.")
        seen = label["visibility"] != "hidden"
        accepted = row["theta_rad"] is not None
        error = (float(np.hypot(row["x_px"]-label["x_truth_px"], row["y_px"]-label["y_truth_px"]))
                 if seen and accepted else None)
        records.append(dict(visible=seen, accepted=accepted, error_px=error,
                            localized=error is not None and error <= tolerance,
                            partial=label["visibility"] == "partial", camera_moved=label["camera_moved"],
                            camera_rejected=row["status"] == "camera_motion"))
    return records


def ratio(a: int, b: int) -> float | None:
    return a/b if b else None


def metrics(records: list[dict]) -> dict:
    visible = sum(r["visible"] for r in records)
    accepted = sum(r["accepted"] for r in records)
    localized = sum(r["localized"] for r in records)
    hidden = len(records)-visible
    false_hidden = sum(r["accepted"] and not r["visible"] for r in records)
    stable_visible = sum(r["visible"] and not r["camera_moved"] for r in records)
    stable_correct = sum(r["localized"] and not r["camera_moved"] for r in records)
    partial = sum(r["partial"] for r in records)
    moved = sum(r["camera_moved"] for r in records)
    rejected_motion = sum(r["camera_moved"] and r["camera_rejected"] for r in records)
    errors = [r["error_px"] for r in records if r["error_px"] is not None]
    return dict(frames=len(records), visible=visible, hidden=hidden, accepted=accepted,
                accepted_visible=len(errors), accepted_hidden=false_hidden, correct_within_tolerance=localized,
                false_positive=accepted-localized, false_negative=visible-localized,
                localization_precision=ratio(localized, accepted), localization_recall=ratio(localized, visible),
                incorrect_or_missing_visible_fraction=ratio(visible-localized, visible),
                accepted_frame_coverage=ratio(accepted, len(records)), visible_coverage=ratio(len(errors), visible),
                stable_visible=stable_visible, stable_correct=stable_correct,
                stable_visible_recall=ratio(stable_correct, stable_visible), partial_visible=partial,
                partial_localized=sum(r["partial"] and r["localized"] for r in records),
                hidden_false_detection_fraction=ratio(false_hidden, hidden),
                moved=moved, moved_rejected=rejected_motion, camera_motion_rejection=ratio(rejected_motion, moved),
                incorrectly_camera_rejected=sum(not r["camera_moved"] and r["camera_rejected"] for r in records),
                accepted_position_mean_px=float(np.mean(errors)) if errors else None,
                **{f"accepted_position_p{p}_px": float(np.percentile(errors, p)) if errors else None
                   for p in (50, 90, 95, 99)})


def peak_memory_mib() -> float:
    """Process-lifetime peak resident set including imported native libraries."""
    if platform.system() == "Windows":
        import ctypes as ct
        from ctypes import wintypes as wt
        class ProcessMemoryCounters(ct.Structure):
            _fields_ = [("cb", wt.DWORD), ("faults", wt.DWORD)] + [
                (name, ct.c_size_t) for name in ("peak", "working", "paged_peak", "paged",
                                                 "nonpaged_peak", "nonpaged", "pagefile", "pagefile_peak")]
        counters = ProcessMemoryCounters()
        counters.cb = ct.sizeof(counters)
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wt.HANDLE
        psapi = ct.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [wt.HANDLE, ct.POINTER(ProcessMemoryCounters), wt.DWORD]
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ct.byref(counters), counters.cb):
            raise ct.WinError(ct.get_last_error())
        return counters.peak/2**20
    import resource
    units = 1 if platform.system() == "Darwin" else 1024
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*units/2**20


def track(split: str, out: Path, freeze: Path | None):
    cfg = read(CONFIG)
    if split == "locked" and (freeze is None or read(freeze)["sha256"] != signature()):
        raise ValueError("The locked evaluation requires a matching, pre-existing vision freeze.")
    fresh_dir(out)
    cv2.setNumThreads(1)
    pooled = {arm: [] for arm in ARMS}
    details = []
    start = perf_counter()
    for case in cfg[split]:
        folder = out / case["profile"]
        folder.mkdir()
        path = folder / ("input.mp4" if case["profile"] == "compression" else "input.avi")
        settings, truth = render(path, cfg, case)
        settings["input_sha256"] = digest(path)
        write_json(folder/"settings.json", settings)
        write_json(folder/"truth.json", truth)
        print(f"{split} {case['profile']}", flush=True)
        for arm, (method, options) in ARMS.items():
            tick, cpu = perf_counter(), process_time()
            meta, rows = track_video(path, tuple(settings["pivot_px"]), method=method,
                                     max_width=case.get("max_width"), reliability=options is not None,
                                     tracking_options=options)
            elapsed, cpu_s = perf_counter()-tick, process_time()-cpu
            records = measurement_rows(rows, truth, cfg["localization_tolerance_native_px"])
            pooled[arm].extend(records)
            score = dict(profile=case["profile"], seed=case["seed"], arm=arm, tracking_s=elapsed,
                         tracking_cpu_s=cpu_s, ms_per_frame=1000*elapsed/len(rows), **metrics(records))
            write_json(folder/f"{arm}.json", dict(metadata=meta, rows=rows, score=score))
            details.append(score)
    summary = {arm: metrics(records) for arm, records in pooled.items()}
    targets = {}
    for name, target in cfg["targets"].items():
        metric, direction = name.rsplit("_", 1)
        measured = summary["C"][metric]
        targets[name] = dict(measured=measured, target=target, met=measured is not None and
                             (measured >= target if direction == "min" else measured <= target))
    write_csv(out/"scores.csv", details)
    write_json(out/"summary.json", dict(split=split, config=cfg, sha256=signature(), environment=environment(),
               options={arm: dataclasses.asdict(opts) if opts else None for arm, (_, opts) in ARMS.items()},
               process_peak_resident_mib=peak_memory_mib(), wall_s=perf_counter()-start,
               freeze_sha256=digest(freeze) if freeze else None, arms=summary, targets=targets))


def profile_track(folder: Path, out: Path, arm: str):
    """Resource profile in a separate process, measuring one complete decode/tracking pass."""
    fresh_dir(out)
    cv2.setNumThreads(1)
    source, = folder.glob("input.*")
    case = read(folder/"settings.json")
    method, options = ARMS[arm]
    profiler = cProfile.Profile()
    start, cpu_start = perf_counter(), process_time()
    profiler.enable()
    _, rows = track_video(source, tuple(case["pivot_px"]), method=method, max_width=case.get("max_width"),
                          reliability=options is not None, tracking_options=options)
    profiler.disable()
    elapsed, cpu = perf_counter()-start, process_time()-cpu_start
    with (out/"calls.txt").open("w", encoding="utf8") as f:
        pstats.Stats(profiler, stream=f).strip_dirs().sort_stats("cumulative").print_stats(60)
    write_json(out/"performance.json", dict(input=digest(source), frames=len(rows), arm=arm,
               width=case["width"], height=case["height"], max_width=case.get("max_width"),
               wall_s=elapsed, cpu_s=cpu, peak_resident_mib=peak_memory_mib(), environment=environment(),
               caveat="Profiling hooks add overhead. The peak includes loaded OpenCV, NumPy and SciPy."))


def score_physics(tracks: Path, out: Path):
    from physiq.analysis import analyze_rows
    manifest = read(tracks/"summary.json")
    cfg = manifest["config"]
    # Track labels are used only after the fit; the known durations model an external timer.
    fresh_dir(out)
    all_scores = []
    for case in cfg[manifest["split"]]:
        folder = tracks/case["profile"]
        settings = read(folder/"settings.json")
        truth = read(folder/"truth.json")
        for arm in [*ARMS, "D"]:
            track_arm = "C" if arm == "D" else arm
            run = read(folder/f"{track_arm}.json")
            rows, meta = run["rows"], run["metadata"]
            start, cpu = perf_counter(), process_time()
            if arm == "D":
                calibration = {"clock": {"recorded_duration_s": settings["recorded_duration_s"],
                                         "reference_duration_s": settings["reference_duration_s"],
                                         "relative_bound": cfg["reference_relative_bound"],
                                         "reference": cfg["clock_reference"]},
                               "geometry": cfg["arm_D_geometry"], "pivot_px": settings["pivot_px"]}
                _, fit = analyze_rows(rows, meta, calibration=calibration)
            else:
                fit = analyze([r["time_s"] for r in rows], [r["theta_rad"] for r in rows],
                              fixed_model=cfg["fixed_model"] if arm == "A" else None)
            elapsed, fit_cpu = perf_counter()-start, process_time()-cpu
            decision = fit.get("scientific_decision", {})
            physical = decision.get("physical_interpretation")
            interval = (fit["calibration"]["clock_sensitivity"].get("conditional_interval_envelopes", {}).get("k")
                        if arm == "D" else fit["uncertainty"]["k"])
            actual = settings["k"]
            estimate = fit["parameters"].get("k")
            damping = fit["parameters"].get("damping")
            future = future_errors([r["theta_truth_rad"] for r in truth], fit["prediction"], fit["split_indices"][1])
            score = dict(profile=case["profile"], arm=arm, input_sha256=settings["input_sha256"],
                         track_arm=track_arm, status=fit["status"], model_status=decision.get("model_status"),
                         physical_interpretation=physical, selected=fit["selected_model"],
                         correct_selection=fit["selected_model"] == settings["model"], forecast_model=fit["forecast_model"],
                         k=estimate, true_k=actual, estimated_damping=damping, true_damping=settings["damping"],
                         relative_k_error=abs(estimate/actual-1) if estimate is not None else None,
                         damping_error=abs(damping-settings["damping"]) if damping is not None else None,
                         k_interval_width=interval[1]-interval[0] if interval else None,
                         k_interval_covers_physical=interval[0] <= actual <= interval[1] if interval else None,
                         future_truth_rmse_rad=future["future_observed_rmse_rad"],
                         future_truth_frames=future["future_observed_count"], tracking_s=run["score"]["tracking_s"],
                         fitting_s=elapsed, fitting_cpu_s=fit_cpu, tracking_plus_fitting_s=elapsed+run["score"]["tracking_s"])
            write_json(out/case["profile"]/f"{arm}.json", dict(fit=fit, score=score))
            all_scores.append(score)
    write_csv(out/"physics.csv", all_scores)
    summary = {}
    for arm in [*ARMS, "D"]:
        group = [r for r in all_scores if r["arm"] == arm]
        aggregate = {"clips": len(group), "forecasts": sum(r["forecast_model"] is not None for r in group),
                     "selections": sum(r["selected"] is not None for r in group),
                     "correct_selections": sum(r["correct_selection"] for r in group),
                     "fit_states": dict(Counter(r["status"] for r in group)),
                     "intervals_issued": sum(r["k_interval_width"] is not None for r in group),
                     "intervals_cover_physical_k": sum(r["k_interval_covers_physical"] is True for r in group)}
        for key in ("relative_k_error", "future_truth_rmse_rad", "k_interval_width", "fitting_s", "tracking_plus_fitting_s"):
            values = [r[key] for r in group if r[key] is not None]
            aggregate["median_"+key] = float(np.median(values)) if values else None
        summary[arm] = aggregate
    write_json(out/"summary.json", dict(arms=summary, tracking_summary_sha256=digest(tracks/"summary.json"),
               source_sha256={p.name:digest(p) for p in sorted(Path("physiq").glob("*.py"))},
               score_script_sha256=digest(Path(__file__)), process_peak_resident_mib=peak_memory_mib(),
               caveat="A/B/C intervals are conditional on the recorded time unit. Physical k comparisons expose the hidden clock bias."))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["dev", "freeze", "locked", "score", "profile"])
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--freeze", type=Path)
    parser.add_argument("--tracks", type=Path)
    parser.add_argument("--arm", choices=ARMS, default="C")
    parser.add_argument("--snapshot-worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.operation == "freeze":
        freeze_protocol(args.out)
    elif args.operation == "profile" and args.tracks:
        profile_track(args.tracks, args.out, args.arm)
    elif args.operation == "score" and args.tracks:
        if read(args.tracks/"summary.json")["split"] == "locked" and not args.snapshot_worker:
            if args.freeze is None:
                parser.error("Locked physics scoring requires its matching --freeze.")
            score_frozen(args.tracks, args.out, args.freeze)
        else:
            score_physics(args.tracks, args.out)
    elif args.operation == "dev":
        track("development", args.out, None)
    elif args.operation == "locked":
        track("locked", args.out, args.freeze)
    else:
        parser.error("This operation requires --tracks.")


if __name__ == "__main__":
    main()
