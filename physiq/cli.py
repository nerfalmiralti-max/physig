"""Local developer CLI. Truth sidecars are used exclusively by the evaluator."""

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from time import perf_counter

import numpy as np

from .io import artifact_stage, write_csv, write_json
from .physics import MODELS, simulate
from .reporting import digest, export_report
from .synthetic import PROFILES, VIDEO_PROFILES, render_video, scenario


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="physiq", description=__doc__)
    cmds = p.add_subparsers(dest="command", required=True)
    gen = cmds.add_parser("generate", help="Generate synthetic angular observations")
    gen.add_argument("--profile", choices=PROFILES, default="damped")
    video = cmds.add_parser("video", help="Render a synthetic MJPEG AVI and truth sidecars")
    video.add_argument("--profile", choices=VIDEO_PROFILES, default="light")
    for cmd in (gen, video):
        cmd.add_argument("--seed", type=int, default=21)
    fit = cmds.add_parser("fit", help="Compare equations using an observation CSV")
    track = cmds.add_parser("analyze", help="Track and model a local video")
    trial = cmds.add_parser("recording", help="Analyze a documented trial and export an overlay")
    trial.add_argument("--metadata", required=True, type=Path)
    trial.add_argument("--annotations", type=Path, help="Independent frame labels, scored after fitting")
    for cmd in (track, trial):
        cmd.add_argument("--pivot", type=float, nargs=2, metavar=("X", "Y"), help="Override decoded pixel pivot")
        cmd.add_argument("--method", choices=("learned", "nut", "classical"), default="learned")
        cmd.add_argument("--max-width", type=int)
        cmd.add_argument("--meters-per-pixel", type=float)
        cmd.add_argument("--smoothing", type=int, default=1)
    for cmd in (fit, track):
        cmd.add_argument("--calibration", type=Path, help="Independent clock and geometry measurements (JSON)")
    for cmd in (fit, track, trial):
        cmd.add_argument("input", type=Path)
        cmd.add_argument("--fixed-model", choices=MODELS, help="Fit only this equation")
    sim = cmds.add_parser("simulate", help="Simulate a specified initial condition")
    sim.add_argument("--model", choices=MODELS, required=True)
    sim.add_argument("--k", type=float, required=True)
    sim.add_argument("--damping", type=float, default=0.)
    sim.add_argument("--theta0", type=float, required=True)
    sim.add_argument("--velocity0", type=float, default=0.)
    sim.add_argument("--duration", type=float, default=10.)
    sim.add_argument("--hz", type=float, default=30.)
    bench = cmds.add_parser("benchmark", help="Execute configured synthetic evaluation")
    bench.add_argument("--config", type=Path, default=Path("configs/evaluation.json"))
    for cmd in (gen, video, fit, track, trial, sim, bench):
        cmd.add_argument("--out", type=Path, required=True)
    return p


def read_observations(path: Path) -> list[dict]:
    if path.stat().st_size > 32*1024**2:
        raise ValueError("Observation CSV exceeds 32 MiB.")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"time_s", "theta_rad"}.issubset(reader.fieldnames or []) or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("CSV requires time_s and theta_rad; leave missing angles blank.")
        rows = []
        for i, row in enumerate(reader):
            if i >= 100_000 or row["theta_rad"] is None or row["time_s"] is None or None in row:
                raise ValueError("Malformed CSV row or input exceeds 100,000 observations.")
            value = float(row["theta_rad"]) if row["theta_rad"] else None
            t = float(row["time_s"])
            if not np.isfinite(t) or (rows and t <= rows[-1]["time_s"]) or (value is not None and not np.isfinite(value)):
                raise ValueError("Supply increasing finite times and finite angles or blank measurements.")
            rows.append({"time_s": t, "theta_rad": value})
        if not rows:
            raise ValueError("Input CSV contains no observations.")
        return rows


def _analysis(args: argparse.Namespace, out: Path, *, render_plots: bool) -> dict:
    from .analysis import analyze_rows
    from .calibration import load_calibration
    from .recordings import TrialMetadata, score_annotations, tracking_overlay
    from .vision import track_video
    start = perf_counter()
    trial = TrialMetadata.load(args.metadata) if args.command == "recording" else None
    cfg = load_calibration(trial.calibration if trial else args.calibration)
    if args.command == "fit":
        rows = read_observations(args.input)
        metadata = {"source": "observation_csv", "method": "supplied_angles"}
    else:
        pivot = args.pivot if args.pivot is not None else cfg.pivot_px
        if pivot is None:
            raise ValueError("Supply a measured --pivot X Y or pivot_px in the calibration.")
        if args.meters_per_pixel is not None and cfg.meters_per_pixel is not None:
            raise ValueError("Supply the spatial scale either in the calibration or on the command line.")
        scale = args.meters_per_pixel if args.meters_per_pixel is not None else cfg.meters_per_pixel
        metadata, rows = track_video(args.input, tuple(pivot), method=args.method, max_width=args.max_width,
                                     meters_per_pixel=scale, smoothing=args.smoothing, reliability=True)
    preparation_s = perf_counter()-start
    if trial:
        metadata.update(trial=trial.to_dict(), metadata_sha256=digest(args.metadata))
    elif args.calibration is not None:
        metadata["calibration_file_sha256"] = digest(args.calibration)
    metadata.update(path=str(args.input), sha256=digest(args.input))
    fit_start = perf_counter()
    rows, fit = analyze_rows(rows, metadata, calibration=cfg, fixed_model=args.fixed_model)
    fit["runtime_s"] = {"input_and_tracking": preparation_s, "calibration_fit_assessment": perf_counter()-fit_start}
    if trial:
        if args.annotations:
            fit["annotations"] = score_annotations(args.annotations, rows, fit, metadata)
        fit["overlay"] = tracking_overlay(args.input, out / "overlay.avi", rows, metadata)
    report = export_report(out, metadata, rows, fit, render_plots=render_plots)
    return {"out": str(args.out), "status": report["status"], "reason": report["reason"],
            "scientific_decision": report["scientific_decision"],
            "future_test_status": report["evaluation"]["future_test_status"],
            "future_observed_rmse_rad": report["evaluation"]["future_observed_rmse_rad"],
            "warnings": [*metadata.get("warnings", []), *report["warnings"], *report["evaluation_warnings"]]}


def _execute(args: argparse.Namespace, out: Path, *, render_plots: bool = True) -> dict:
    if args.command == "generate":
        case = scenario(args.profile, args.seed)
        if out.suffix.lower() != ".csv":
            raise ValueError("Use a .csv path for synthetic observations.")
        write_csv(out, case.rows())
        write_json(out.with_suffix(".json"), case.settings)
    elif args.command == "video":
        settings, _ = render_video(out, args.profile, args.seed)
        return {"video": str(args.out), "pivot_px": settings["pivot_px"]}
    elif args.command == "simulate":
        if not np.isfinite([args.duration, args.hz]).all() or min(args.duration, args.hz) <= 0:
            raise ValueError("duration and hz must be positive finite quantities")
        count = args.duration * args.hz
        if count > 100_000 or args.duration * max(math.sqrt(max(args.k, 0)), abs(args.damping)) > 10_000:
            raise ValueError("Requested simulation exceeds the local sample or integration budget. Reduce duration, rate or frequency.")
        t = np.arange(math.ceil(count)) / args.hz
        t = np.append(t[t < args.duration], args.duration)
        if len(t) == 1:
            t = np.array([0., args.duration])
        y = simulate(args.model, t, args.k, args.damping, args.theta0, args.velocity0)
        write_csv(out, ({"time_s": ti, "simulation_rad": yi, "kind": "unvalidated_counterfactual"}
                        for ti, yi in zip(t, y, strict=True)))
    else:
        return _analysis(args, out, render_plots=render_plots)
    return {"out": str(args.out)}


def run(args: argparse.Namespace, *, render_plots: bool = True) -> dict:
    if args.command == "benchmark":
        from .benchmark import benchmark
        return benchmark(args.config, args.out)
    directory = args.command in ("fit", "analyze", "recording")
    with artifact_stage(args.out, directory=directory) as staging:
        return _execute(args, staging, render_plots=render_plots)


def main() -> int:
    import cv2
    args = parser().parse_args()
    try:
        result = run(args)
    except (OSError, ValueError, RuntimeError, csv.Error, cv2.error) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False))
    return 0
