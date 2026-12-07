"""Seeded evaluation. Generative truth is read only after identification."""

import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np

from .inference import analyze
from .io import write_csv, write_json
from .physics import simulate
from .reporting import digest, environment, future_errors
from .synthetic import render_video, scenario
from .vision import track_video


def tracking_metrics(rows: list[dict], truth: list[dict]) -> dict:
    distances, angular_errors = [], []
    hidden = hidden_detections = visible = 0
    for row, label in zip(rows, truth, strict=True):
        measured = row["theta_rad"] is not None
        if not label["visible"]:
            hidden += 1
            hidden_detections += int(measured)
            continue
        visible += 1
        if measured:
            distances.append(np.hypot(row["x_px"] - label["x_truth_px"], row["y_px"] - label["y_truth_px"]))
            angular_errors.append(row["theta_rad"] - label["theta_truth_rad"])
    angular = np.asarray(angular_errors)
    return {"visible_frames": visible, "accepted_visible_frames": len(distances),
            "hidden_frames": hidden, "accepted_hidden_frames": hidden_detections,
            "missing_visible_fraction": 1 - len(distances) / visible if visible else None,
            "hidden_false_detection_fraction": hidden_detections / hidden if hidden else None,
            "detected_position_error_mean_px": float(np.mean(distances)) if distances else None,
            "angular_rmse_rad": float(np.sqrt(np.mean(angular**2))) if len(angular) else None,
            "angular_mae_rad": float(np.mean(abs(angular))) if len(angular) else None}


def recovery(settings: dict, fit: dict, truth: np.ndarray) -> dict:
    params = fit["parameters"]
    end = fit["split_indices"][1]
    future = future_errors(truth, fit["prediction"], end)
    result = {k.replace("_observed_", "_truth_"): v for k, v in future.items()}
    for name, unit in (("k", "s^-2"), ("damping", "s^-1")):
        actual = settings[name + "_" + unit]
        interval = fit["uncertainty"][name]
        result[name + "_absolute_error"] = abs(params[name] - actual) if name in params else None
        result[name + "_covered"] = interval[0] <= actual <= interval[1] if interval else None
    result["relative_k_error"] = abs(params["k"] / settings["k_s^-2"] - 1) if params else None
    return result


def trajectory_suite(cfg: dict, out: Path) -> list[dict]:
    scores = []
    for profile in cfg["profiles"]:
        for _ in range(cfg["replicates_per_profile"]):
            seed = cfg["trajectory_seed_start"] + len(scores)
            case = scenario(profile, seed)
            start = perf_counter()
            result = analyze(case.times, case.observed)
            elapsed = perf_counter() - start
            score = {"profile": profile, "seed": seed, "true_model": case.settings["model"],
                     "true_k": case.settings["k_s^-2"], "true_damping": case.settings["damping_s^-1"],
                     "status": result["status"], "selected": result["selected_model"],
                     "forecast_model": result["forecast_model"], "n": len(case.times),
                     "missing": int(np.isnan(case.observed).sum()), "fit_s": elapsed,
                     **recovery(case.settings, result, case.truth)}
            scores.append(score)
            write_json(out / "trajectories" / f"{seed}.json", {"settings": case.settings, "score": score,
                       "fit": result, "observations": list(case.rows())})
    write_csv(out / "trajectory_scores.csv", scores)
    return scores


def video_suite(cfg: dict, out: Path) -> list[dict]:
    scores = []
    for i, profile in enumerate(cfg["video_profiles"]):
        seed = cfg["video_seed_start"] + i
        path = out / "videos" / f"{profile}-{seed}.avi"
        settings, truth = render_video(path, profile, seed)
        angles = np.array([r["theta_truth_rad"] for r in truth])
        for method in ("classical", "learned"):
            start = perf_counter()
            meta, rows = track_video(path, tuple(settings["pivot_px"]), method=method)
            tracking_s = perf_counter() - start
            times = np.array([r["time_s"] for r in rows])
            if len(times) != len(truth) or not np.allclose(times, [r["time_s"] for r in truth], atol=.001):
                raise ValueError(f"Evaluation video lost frame/time alignment: {path}")
            observed = [r["theta_rad"] for r in rows]
            tracking = tracking_metrics(rows, truth)
            stem = f"{profile}-{method}"
            write_csv(out / "videos" / f"{stem}.csv", rows)
            modes = [cfg["predefined_model"], None] if method == "learned" else [cfg["predefined_model"]]
            for fixed in modes:
                start = perf_counter()
                fit = analyze(times, observed, fixed_model=fixed)
                fit_s = perf_counter() - start
                end = fit["split_indices"][1]
                diagnostic = None
                # Expose what a forced predefined equation would have predicted even
                # when validation rejected it. Preserve the pipeline's abstention.
                if fixed and fit["candidates"].get(fixed, {}).get("success"):
                    params = fit["candidates"][fixed]["parameters"]
                    pred = simulate(fixed, times, **params)
                    diagnostic = future_errors(angles, pred, end)["future_observed_rmse_rad"]
                arm = f"{method}_{fixed or 'selection'}"
                score = {"profile": profile, "seed": seed, "arm": arm, "true_model": settings["model"],
                         "status": fit["status"], "selected": fit["selected_model"],
                         "forecast_model": fit["forecast_model"], "tracking_s": tracking_s,
                         "tracking_ms_per_frame": 1e3 * tracking_s / len(rows),
                         "fit_s": fit_s, "forced_fixed_future_rmse_rad": diagnostic, **tracking,
                         **recovery(settings, fit, angles)}
                scores.append(score)
                write_json(out / "videos" / f"{profile}-{arm}.json",
                           {"settings": settings, "input_sha256": digest(path), "tracking": meta,
                            "fit": fit, "score": score})
    write_csv(out / "video_scores.csv", scores)
    return scores


def median(rows: list[dict], key: str) -> float | None:
    values = [r[key] for r in rows if r[key] is not None]
    return float(np.median(values)) if values else None


def summarize(cfg: dict, cases: list[dict], videos: list[dict]) -> dict:
    applicable = [r for r in cases if r["profile"] not in ("forced", "short")]
    decisions = [r for r in applicable if r["selected"] is not None]
    correct = sum(r["selected"] == r["true_model"] for r in decisions)
    learned = [r for r in videos if r["arm"] == "learned_selection"]
    visible = sum(r["visible_frames"] for r in learned)
    accepted = sum(r["accepted_visible_frames"] for r in learned)
    total_px = sum((r["detected_position_error_mean_px"] or 0) * r["accepted_visible_frames"] for r in learned)
    goals = {
        "median_relative_k_error_max": median(applicable, "relative_k_error"),
        "median_future_truth_rmse_rad_max": median(applicable, "future_truth_rmse_rad"),
        "learned_mean_detected_position_error_px_max": total_px / accepted if accepted else None,
        "learned_missing_visible_fraction_max": 1 - accepted / visible if visible else None,
    }
    targets = {key: {"target": cfg["targets"][key], "measured": value,
                     "met": value is not None and value <= cfg["targets"][key]} for key, value in goals.items()}
    intervals = {}
    for name in ("k", "damping"):
        key = name + "_covered"
        available = [r[key] for r in applicable if r[key] is not None]
        intervals[name] = {"covered": sum(available), "issued": len(available), "eligible": len(applicable)}
    return {
        "trajectory_cases": len(cases), "video_cases": len(learned), "video_arms_run": len(videos),
        "status_counts": dict(Counter(r["status"] for r in cases)),
        "long_in_library": len(applicable), "forecasts_long_in_library": sum(r["forecast_model"] is not None for r in applicable),
        "selected_long_in_library": len(decisions), "correct_long_in_library": correct,
        "accuracy_with_abstentions_as_misses": correct / len(applicable) if applicable else None,
        "accuracy_conditional_on_selection": correct / len(decisions) if decisions else None,
        "conditional_interval_coverage": intervals, "tracking_accepted_visible": accepted,
        "tracking_visible": visible, "targets": targets,
        "trajectory_median_fit_s": median(cases, "fit_s"),
        "video_arms": {name: {
            "cases": len(group), "forecasts": sum(r["forecast_model"] is not None for r in group),
            "median_future_truth_rmse_rad": median(group, "future_truth_rmse_rad"),
            "median_forced_fixed_future_rmse_rad": median(group, "forced_fixed_future_rmse_rad"),
            "median_tracking_ms_per_frame": median(group, "tracking_ms_per_frame")}
            for name in sorted({r["arm"] for r in videos})
            if (group := [r for r in videos if r["arm"] == name])},
    }


def benchmark(config: Path, out: Path) -> dict:
    cfg = json.loads(config.read_text(encoding="utf8"))
    if not cfg["profiles"] or not cfg["video_profiles"] or cfg["replicates_per_profile"] < 1:
        raise ValueError("Specify at least one trajectory profile, replicate and video.")
    if out.exists() and any(out.iterdir()):
        raise ValueError("Choose an empty benchmark output directory to preserve existing run evidence.")
    write_json(out / "manifest.json", {"config": cfg, "config_sha256": digest(config),
               "environment": environment(), "source_sha256": {
                   p.name: digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))}})
    cases = trajectory_suite(cfg, out)
    videos = video_suite(cfg, out)
    summary = summarize(cfg, cases, videos)
    write_json(out / "summary.json", summary)
    return summary
