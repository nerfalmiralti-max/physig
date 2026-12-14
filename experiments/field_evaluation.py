"""Run the four fixed arms with identical windows and blinded scoring after inference."""
from collections import Counter, defaultdict
import csv
from itertools import combinations
import math
import os
from statistics import mean, median, stdev
from time import perf_counter, process_time

import cv2
import numpy as np

from backend.measurements import ENGINE_FIELDS, correct_vertical, describe_references
from backend.resources import rss
from experiments.field import observer_metrics, period_metrics
from physiq.analysis import analyze_rows
from physiq.calibration import load_calibration
from physiq.io import write_csv, write_json
from physiq.physics import simulate
from physiq.reporting import digest, environment, future_errors, oscillation_errors
from physiq.scene_quality import TrackingOptions
from physiq.vision import track_video


def describe(numbers):
    values = [v for v in numbers if v is not None]
    return dict(n=len(values), mean=mean(values) if values else None,
                median=median(values) if values else None, sd=stdev(values) if len(values) >= 2 else None)


def angle(mark, vertical=0):
    _, (x, y), (px, py) = mark
    return math.remainder(math.atan2(x-px, y-py) - vertical, math.tau)


def disagreement(observers):
    scores = []
    for (a, left), (b, right) in combinations(observers.items(), 2):
        paired, angles = [], []
        mismatch = 0
        for i in left.keys() & right.keys():
            first, second = left[i], right[i]
            mismatch += int(first[0] != second[0])
            if first[0] == second[0] == "visible":
                paired.append(math.dist(first[1], second[1]))
                angles.append(abs(math.remainder(angle(first)-angle(second), math.tau)))
        scores.append(dict(pair=[a, b], common=len(left.keys() & right.keys()), paired_visible=len(paired),
                           label_disagreements=mismatch, mean_px=mean(paired) if paired else None,
                           mean_abs_rad=mean(angles) if angles else None))
    return scores


def forecast_scores(rows, marks, prediction, vertical):
    indices = [i for i, row in enumerate(rows) if row["segment"] == "future"]
    times = [rows[i]["time_s"] for i in indices]
    ref = [angle(marks[i], vertical) if i in marks and marks[i][0] == "visible" else None for i in indices]
    pred = [prediction[i] for i in indices]
    delta = [math.remainder(p-r, math.tau) if p is not None and r is not None else None
             for p, r in zip(pred, ref, strict=True)]
    pairs = [v for v in delta if v is not None]
    linked = [(a, b) for a, b in zip(delta, delta[1:]) if a is not None and b is not None]
    correlation = None
    if len(linked) >= 3:
        x, y = np.asarray(linked).T
        if min(np.std(x), np.std(y)) > 1e-12:
            correlation = float(np.corrcoef(x, y)[0, 1])
    events = oscillation_errors(times, ref, pred)
    return dict(future_count=len(pairs), visible_future=sum(v is not None for v in ref),
                future_mae_rad=mean(map(abs, pairs)) if pairs else None,
                future_rmse_rad=math.sqrt(mean(e*e for e in pairs)) if pairs else None,
                maximum_abs_rad=max(map(abs, pairs), default=None), bias_rad=mean(pairs) if pairs else None,
                lag_one_pairs=len(linked), lag_one_correlation=correlation,
                matched_crossings=events["matched_crossings"], phase_error_rad=events["phase_error_rad"])


def observer(rows, marks, tolerance, vertical, diagonal):
    usable, distances, failures = {}, [], []
    for i, (status, center, pivot) in marks.items():
        if status == "ambiguous":
            continue
        usable[i] = (*center, *pivot) if center else None
        if center and rows[i]["theta_rad"] is not None:
            distance = math.dist(center, (rows[i]["x_px"], rows[i]["y_px"]))
            distances.append(distance)
            if distance > tolerance:
                failures.append((i, "wrong_center"))
        elif center:
            failures.append((i, "missed_visible"))
        elif rows[i]["theta_rad"] is not None:
            failures.append((i, "accepted_occluded"))
    result = observer_metrics(rows, usable, tolerance, vertical_rad=vertical)
    visible = result["visible"]
    result.update(ambiguous=len(marks)-len(usable), failure_examples=failures[:10],
                  position_median_px=median(distances) if distances else None,
                  position_rmse_px=math.sqrt(mean(x*x for x in distances)) if distances else None,
                  normalized_mean_error=mean(distances)/diagonal if distances else None,
                  localized_fraction=result["localized"]/visible if visible else None,
                  visible_failure_rate=result["false_negative"]/visible if visible else None)
    result.update(forecast_scores(rows, marks, [r["simulation_rad"] for r in rows], vertical))
    return result


def memory():
    try:
        value = rss(os.getpid())
        return value / (1024**2) if value else None
    except (OSError, ValueError, AttributeError):
        return None


def uncertainty(fit, measurements):
    interval = fit["reliability"]["intervals"]["k"]
    calibration = fit["calibration"]
    reference = measurements.get("gravity_reference")
    gravity = calibration["derived"]["gravity_m_s2"]
    truth = None
    if (gravity and reference and gravity["reference_origin"] == "measured"
            and fit["selected_model"] in ("ideal", "damped")):
        truth = reference["value_m_s2"] / measurements["length_m"]
    return dict(interval=interval, width=interval[1]-interval[0] if interval else None,
                independent_k=truth, covered=bool(interval[0] <= truth <= interval[1])
                if interval and truth is not None else None,
                gravity=gravity, gravity_comparison=calibration.get("gravity_comparison"),
                coordinate_sensitivity=calibration["coordinate_sensitivity"],
                clock_sensitivity=calibration["clock_sensitivity"])


def run_arm(path, record, info, observers, settings, arm, output):
    source = record["metadata"]
    measurements = source["measurements"]
    vertical = measurements.get("vertical_rad", 0)
    cfg = load_calibration({k: v for k, v in measurements.items() if k in ENGINE_FIELDS})
    options = settings["arms"][arm]
    memory_start = memory()
    wall, cpu = perf_counter(), process_time()
    meta, rows = track_video(path, tuple(source["pivot_px"]), method=options["method"],
                             max_width=settings["max_width"], smoothing=settings["smoothing"],
                             meters_per_pixel=cfg.meters_per_pixel, reliability=settings["reliability"],
                             tracking_options=TrackingOptions(hybrid_search=options["hybrid_search"]))
    tracking_s = perf_counter()-wall
    if (len(rows) != info["decoded_frame_count"] or meta["width"] != info["width"]
            or meta["height"] != info["height"] or any(
                abs(rows[i]["time_s"]-t) > 1e-8 or rows[i]["time_source"] != src
                for i, t, src in zip(info["frames"], info["times_s"], info["time_sources"], strict=True))):
        raise ValueError("Decoded recording and blind packet differ.")
    if "vertical_rad" in measurements:
        correct_vertical(rows, vertical)
    rows, fit = analyze_rows(rows, meta, calibration=cfg)
    describe_references(rows, fit, measurements)
    runtime = dict(wall_s=perf_counter()-wall, cpu_s=process_time()-cpu, tracking_s=tracking_s,
                   rss_before_mib=memory_start, rss_after_mib=memory())
    runtime["cpu_core_equivalents"] = runtime["cpu_s"]/runtime["wall_s"]
    train_end, future = fit["split_indices"]
    times = [r["time_s"] for r in rows]
    angles = [r["theta_rad"] for r in rows]
    for i, r in enumerate(rows):
        r.update(segment="train" if i < train_end else "validation" if i < future else "future",
                 simulation_rad=fit["prediction"][i])
    # Scientific choices are fixed. No observer positions or independent period were supplied to fitting.
    metrics = {who: observer(rows, marks, settings["tolerance_px"], vertical,
                             math.hypot(info["width"], info["height"])) for who, marks in observers.items()}
    candidates = {}
    for name in settings["candidates"]:
        candidate = fit["candidates"].get(name)
        if not candidate or not candidate["success"]:
            candidates[name] = {"forecast": False}
            continue
        prediction = simulate(name, times, **candidate["parameters"]).tolist()
        candidates[name] = dict(forecast=True, admissible=name in fit["reliability"]["admissible_models"],
                                parameters=candidate["parameters"],
                                observed=future_errors(angles, prediction, future),
                                observers={who: forecast_scores(rows, marks, prediction, vertical)
                                           for who, marks in observers.items()})
    decision = fit["scientific_decision"]
    state = decision["model_status"]
    outcome = {"supported_model": "accept", "ambiguous_models": "ambiguous",
               "insufficient_observations": "insufficient_observations", "unsupported_dynamics_suspected": "reject",
               "optimization_failure": "optimization_failure"}[state]
    physical = decision["physical_interpretation"]
    physical_outcome = ("accept" if physical == "conditional_on_reference_and_geometry" else
                        "ambiguous" if physical == "hypothesis_conditional" else "reject")
    status = state
    if not any(t is not None for t in angles):
        status = "tracking_failure"
    if status in {"tracking_failure", "optimization_failure", "insufficient_observations"}:
        # An unusable input does not demonstrate recognition of unsupported dynamics.
        outcome = physical_outcome = status
    period = period_metrics(rows, source["period_s"])
    period["reference_bound_s"] = source["period_bound_s"]
    series = output / f"{source['trial_id']}-{arm}.csv"
    write_csv(series, rows)
    return dict(status=status, decision=decision, forecast_model=fit["forecast_model"],
                selected=decision["model"], parameters=fit["parameters"], runtime=runtime,
                search=meta.get("search"), model_sha256=meta["model_sha256"],
                series_file=series.name, series_sha256=digest(series),
                model_outcome=outcome, physical_outcome=physical_outcome,
                warnings=meta["warnings"]+fit["warnings"]+fit["calibration"]["warnings"],
                splits=fit["split_indices"], frames=len(rows), missing=angles.count(None),
                observed=future_errors(angles, fit["prediction"], future), observers=metrics,
                candidates=candidates, period=period, uncertainty=uncertainty(fit, measurements),
                diagnostics=fit["reliability"]["diagnostics"], vertical_measured="vertical_rad" in measurements)


def compare(path, record, observers, info, settings, output):
    m = record["metadata"]
    arms = {}
    previous = cv2.getNumThreads()
    cv2.setNumThreads(settings["threads"])
    try:
        for name in settings["arms"]:
            try:
                arms[name] = run_arm(path, record, info, observers, settings, name, output)
            except (ValueError, RuntimeError, OSError, ArithmeticError, cv2.error) as exc:
                arms[name] = dict(status="software_failure", failure=type(exc).__name__, detail=str(exc)[:300])
    finally:
        cv2.setNumThreads(previous)
    return dict(trial_id=m["trial_id"], session_id=m["session_id"], source_sha256=record["file_sha256"],
                truth=m["truth"], condition=m["condition"], bob=m["bob"], light=m["light"],
                target_cm=m["target_cm"], target_deg=m["target_deg"], release=m["measurements"]["release_method"],
                initial_angle_rad=m["measurements"].get("initial_angle_rad"), disagreement=disagreement(observers),
                arms=arms)


def arm_values(arm):
    result = {"status": arm["status"], "model_outcome": arm.get("model_outcome", "software_failure"),
              "physical_outcome": arm.get("physical_outcome", "software_failure")}
    if arm["status"] == "software_failure":
        return result
    result.update(selected=arm["selected"], wall_s=arm["runtime"]["wall_s"], cpu_s=arm["runtime"]["cpu_s"],
                  forecast=bool(arm["forecast_model"]), k=arm["parameters"].get("k"),
                  velocity0=arm["parameters"].get("velocity0"), period_s=arm["period"]["estimate_s"],
                  period_error_s=arm["period"]["error_s"], missing_fraction=arm["missing"]/arm["frames"],
                  interval_width=arm["uncertainty"]["width"], covered=arm["uncertainty"]["covered"],
                  tracked_forecast_rmse=arm["observed"]["future_observed_rmse_rad"])
    for key in ("visible_coverage", "localized_fraction", "future_rmse_rad", "future_mae_rad",
                "mean_position_error_px", "position_median_px", "maximum_abs_rad", "phase_error_rad",
                "angle_rmse_rad", "position_rmse_px", "visible_failure_rate", "normalized_mean_error"):
        result[key] = describe(observer[key] for observer in arm["observers"].values())["mean"]
    return result


def numeric(rows, key):
    return describe(row.get(key) for row in rows)


def paired_summary(sessions, differences):
    """Equal weighting by session for resampling. Keep unmatched trials in overall counts."""
    data = defaultdict(list)
    for session, value in zip(sessions, differences, strict=True):
        if value is not None:
            data[session.casefold()].append(value)
    averages = [mean(group) for group in data.values()]
    interval = None
    if len(averages) >= 10:
        rng = np.random.default_rng(4141)
        sample = rng.choice(averages, size=(2000, len(averages)), replace=True)
        interval = np.quantile(sample.mean(axis=1), [.025, .975]).tolist()
    return {**describe(differences), "sessions": len(averages), "session_mean_ci95": interval,
            "session_mean": mean(averages) if averages else None}


METRICS = ("visible_coverage", "localized_fraction", "visible_failure_rate", "position_rmse_px", "angle_rmse_rad",
           "mean_position_error_px", "position_median_px", "maximum_abs_rad", "phase_error_rad",
           "normalized_mean_error", "future_rmse_rad", "future_mae_rad", "tracked_forecast_rmse", "wall_s",
           "cpu_s", "period_s", "period_error_s", "k", "velocity0", "missing_fraction", "interval_width")


def aggregate(trials, arms):
    totals, pairs = {}, {}
    rows = {arm: [arm_values(t["arms"][arm]) for t in trials] for arm in arms}
    for arm, values in rows.items():
        scored = [v for v in values if v.get("covered") is not None]
        outcomes = {}
        for name in ("model_outcome", "physical_outcome"):
            outcomes[name] = {truth: dict(Counter(v[name] for t, v in zip(trials, values, strict=True)
                                                  if t["truth"] == truth))
                              for truth in ("supported", "unsupported", "uncertain")}
        physical = outcomes["physical_outcome"]
        totals[arm] = dict(trials=len(trials), states=dict(Counter(v["status"] for v in values)),
                           outcomes=outcomes, forecasts=sum(bool(v.get("forecast")) for v in values),
                           correct_acceptances=physical["supported"].get("accept", 0),
                           false_acceptances=physical["unsupported"].get("accept", 0),
                           correct_rejections=physical["unsupported"].get("reject", 0),
                           false_rejections=physical["supported"].get("reject", 0),
                           selected_models=dict(Counter(v["selected"] for v in values if v.get("selected"))),
                           interval_issued=sum(v.get("interval_width") is not None for v in values),
                           reference_pairs=len(scored), interval_hits=sum(v["covered"] for v in scored),
                           metrics={k: numeric(values, k) for k in METRICS})
    for other in ("global", "classical", "nut"):
        matched = list(zip(rows["hybrid"], rows[other], strict=True))
        sessions = [t["session_id"] for t in trials]
        pairs["hybrid-"+other] = {key: paired_summary(sessions, [
            a[key]-b[key] if a.get(key) is not None and b.get(key) is not None else None for a, b in matched])
                                  for key in METRICS}
    return dict(trials=len(trials), sessions=len({t["session_id"].casefold() for t in trials}),
                arms=totals, pairs=pairs)


def release_repeatability(trials, arms, folder):
    groups = defaultdict(list)
    for trial in trials:
        cell = tuple(trial[k] for k in ("session_id", "condition", "target_cm", "target_deg", "bob", "light", "truth"))
        groups[(cell[0].casefold(), *cell[1:])].append(trial)
    results = []
    for key, members in groups.items():
        summaries = {}
        for release in ("manual", "automatic"):
            group = [m for m in members if m["release"] == release]
            if not group:
                continue
            stats = aggregate(group, arms)
            stats["initial_angle_rad"] = numeric(group, "initial_angle_rad")
            for arm in arms:
                trajectories = []
                for trial in group:
                    record = trial["arms"][arm]
                    if record["status"] == "software_failure":
                        continue
                    with (folder / record["series_file"]).open(encoding="utf8", newline="") as stream:
                        series = list(csv.DictReader(stream))
                    trajectories.append([(float(r["time_s"]), float(r["theta_rad"]) if r["theta_rad"] else None)
                                         for r in series])
                comparisons = []
                for left, right in combinations(trajectories, 2):
                    # Align by elapsed time. Restrict comparisons to measurements, never interpolate through gaps.
                    lookup = dict(right)
                    diffs = [math.remainder(value-lookup[t], math.tau)
                             for t, value in left if value is not None and lookup.get(t) is not None]
                    if diffs:
                        comparisons.append(dict(paired_frames=len(diffs),
                                                rmse_rad=math.sqrt(mean(d*d for d in diffs))))
                stats["arms"][arm]["trajectory_pairs"] = comparisons
            summaries[release] = stats
        results.append(dict(cell=list(key), by_release=summaries, matched=len(summaries) == 2))
    return results


def plot(destination, summary, split):
    from matplotlib.figure import Figure
    names = list(summary["arms"])
    fig = Figure(figsize=(9, 3.7), layout="constrained")
    axes = fig.subplots(1, 2)
    fig.suptitle(f"PHYSIQ  /  {split.upper()}    ·    {summary['trials']} trial(s), {summary['sessions']} session(s)",
                 fontsize=13, fontweight="bold")
    for ax, (key, label) in zip(axes, [("localized_fraction", "Visible centers within tolerance (%)"),
                                       ("future_rmse_rad", "Held-out RMSE vs. reference (rad)")], strict=True):
        vals = [summary["arms"][name]["metrics"][key] for name in names]
        scale = 100 if key == "localized_fraction" else 1
        widths = [(v["mean"] or 0)*scale for v in vals]
        ax.barh(range(len(names)), widths, color=["#604699", "#066e69", "#9a5c15", "#475569"], height=.53)
        ax.set_yticks(range(len(names)), [f"{name}   n={v['n']}" for name, v in zip(names, vals, strict=True)])
        ax.set_xlabel(label)
        ax.set_xlim(0, 115 if scale == 100 else (max(widths) or 1)*1.5)
        ax.spines[["right", "top"]].set_visible(False)
        for i, width in enumerate(widths):
            ax.text(width, i, f" {width:.3g}" if vals[i]["n"] else " unavailable", va="center")
    fig.savefig(destination, format="svg")


def publish(output, trials, manifest, expected):
    from experiments.field_study import configuration
    settings = manifest["config"]
    arms = list(settings["arms"])
    split = manifest["split"]
    summary = aggregate(trials, arms)
    conditions = defaultdict(list)
    for trial in trials:
        conditions[tuple(trial[k] for k in ("condition", "truth", "target_cm", "target_deg", "bob", "light",
                                             "release"))].append(trial)
    strata = [dict(cell=list(key), summary=aggregate(group, arms)) for key, group in conditions.items()]
    rows = [dict(trial_id=t["trial_id"], session=t["session_id"], truth=t["truth"], arm=a, **arm_values(t["arms"][a]))
            for t in trials for a in arms]
    fields = dict.fromkeys(k for r in rows for k in r)
    write_csv(output / "comparison.csv", ({**fields, **r} for r in rows))
    plot(output / "comparison.svg", summary, split)
    report = dict(manifest_sha256=expected, split=split, settings=settings,
                  run_revision=configuration(settings["tolerance_px"])["revision"], environment=environment(),
                  summary=summary, by_condition=strata, trials=trials)
    if split == "release-comparison":
        report["matched_releases"] = release_repeatability(trials, arms, output)
    report["files"] = {p.name: digest(p) for p in sorted(output.iterdir())}
    write_json(output / "report.json", report)
