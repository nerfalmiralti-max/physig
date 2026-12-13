"""Chronological evaluation and inspectable per-run artifacts."""

import hashlib
import importlib.metadata
import platform
from pathlib import Path

import numpy as np

from .io import write_csv, write_json


def environment() -> dict:
    packages = ("numpy", "scipy", "opencv-python-headless", "matplotlib")
    return {"python": platform.python_version(), "platform": platform.platform(),
            "libraries": {name: importlib.metadata.version(name) for name in packages}}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def future_errors(observed: list, prediction: list, start: int) -> dict:
    obs = np.asarray(observed, dtype=float)[start:]
    pred = np.asarray(prediction, dtype=float)[start:]
    residual = pred - obs
    result = {}
    halves = np.array_split(residual, 2)
    for label, values in zip(("future", "early_future", "late_future"), [residual, *halves], strict=True):
        valid = values[np.isfinite(values)]
        result[label + "_observed_count"] = len(valid)
        result[label + "_observed_rmse_rad"] = float(np.sqrt(np.mean(valid ** 2))) if len(valid) else None
        result[label + "_observed_mae_rad"] = float(np.mean(np.abs(valid))) if len(valid) else None
    return result


def oscillation_errors(times, observed, prediction) -> dict:
    """Signed crossing lag and angular span on paired observations within one horizon."""
    t, obs, pred = (np.asarray(x, dtype=float) for x in (times, observed, prediction))
    paired = np.isfinite(obs) & np.isfinite(pred)
    diff = pred[paired] - obs[paired]
    result = {"maximum_deviation_rad": float(np.max(abs(diff))) if len(diff) else None,
              "phase_error_rad": None, "crossing_lag_drift_s": None, "matched_crossings": 0,
              "amplitude_error_rad": None}
    if len(t) < 4 or paired.sum() < 4:
        return result
    adjacent = paired[:-1] & paired[1:] & (np.diff(t) <= 3*np.median(np.diff(t)))
    def crossings(y):
        i = np.flatnonzero(adjacent & (y[:-1] <= 0) & (y[1:] > 0))
        return t[i] - y[i]*(t[i+1]-t[i])/(y[i+1]-y[i])
    ref, sim = crossings(obs), crossings(pred)
    if len(ref) < 2 or len(sim) < 2:
        return result
    period = float(np.median(np.diff(ref)))
    lag = []
    previous = -1
    for event in ref:
        index = int(np.argmin(abs(sim-event)))
        if index > previous and abs(sim[index]-event) < .25*period:
            lag.append(float(sim[index]-event))
            previous = index
    result["matched_crossings"] = len(lag)
    if len(lag) >= 2:
        result.update(phase_error_rad=float(2*np.pi*np.median(lag)/period),
                      crossing_lag_drift_s=lag[-1]-lag[0],
                      amplitude_error_rad=float((np.ptp(pred[paired])-np.ptp(obs[paired]))/2))
    return result


def export_report(out: Path, metadata: dict, rows: list[dict], fit: dict, *, render_plots: bool = True) -> dict:
    times = [row["time_s"] for row in rows]
    angles = [row["theta_rad"] for row in rows]
    prediction = fit["prediction"]
    train_end, val_end = fit["split_indices"]
    metrics = future_errors(angles, prediction, val_end)
    metrics["future_oscillation"] = oscillation_errors(times[val_end:], angles[val_end:], prediction[val_end:])
    report = {k: v for k, v in fit.items() if k != "prediction"}
    report.update(input=metadata, evaluation=metrics, environment=environment(),
                  series_file="trajectory.csv", angle_unit="rad", time_unit="s")
    report["evaluation_warnings"] = []
    future_error = metrics["future_observed_rmse_rad"]
    expected = len(rows) - val_end
    paired = metrics["future_observed_count"]
    metrics["future_frame_count"] = expected
    metrics["future_coverage_fraction"] = paired / expected if expected else None
    if not fit["forecast_model"]:
        test_status = "no_forecast"
    elif future_error is None:
        test_status = "unobserved"
        report["evaluation_warnings"].append("No paired future predictions and observations.")
    elif future_error > .08:
        test_status = "above_target"
        report["evaluation_warnings"].append("Future observed RMSE exceeds the 0.08 rad diagnostic reference.")
    else:
        test_status = "partial" if paired < expected else "within_target"
    if 0 < paired < expected:
        report["evaluation_warnings"].append(f"Observed future error covers {paired} of {expected} frames.")
    metrics["future_test_status"] = test_status
    series = []
    for i, (row, pred) in enumerate(zip(rows, prediction, strict=True)):
        segment = "train" if i < train_end else "validation" if i < val_end else "future"
        residual = pred - row["theta_rad"] if pred is not None and row["theta_rad"] is not None else None
        series.append({**row, "segment": segment, "simulation_rad": pred, "residual_rad": residual})
    write_csv(out / "trajectory.csv", series)
    report["artifact_sha256"] = {"trajectory.csv": digest(out / "trajectory.csv")}
    if not render_plots:
        write_json(out / "report.json", report)
        return report
    from matplotlib.figure import Figure

    fig = Figure(figsize=(9, 8), layout="constrained")
    ax, resid, scores = fig.subplots(3, 1, gridspec_kw={"height_ratios": [2, 1, 1]})
    if rows and "theta_raw_rad" in rows[0]:
        ax.scatter(times, [r["theta_raw_rad"] for r in rows], s=5, color="#c69e67", label="Raw image angles")
    ax.scatter(times, angles, s=7, color="#49556a", label="Processed measurements")
    if fit["forecast_model"]:
        ax.plot(times, prediction, color="#b7442c", lw=1.4, label=fit["forecast_model"] + " simulation")
    ax.legend(loc="upper right")
    ax.set_ylabel("Angle (rad)")
    resid.scatter(times, [r["residual_rad"] for r in series], s=6, color="#455e78")
    resid.axhline(0, color="black", lw=.7)
    resid.set(xlabel="Time (s)", ylabel="Simulation − observed (rad)")
    for panel in (ax, resid):
        if times:
            for index, color in ((train_end, "#b2becb"), (val_end, "#ae7954")):
                if index < len(times):
                    panel.axvline(times[index], color=color, ls="--", lw=1)
            if val_end < len(times):
                panel.axvspan(times[val_end], times[-1], color="#f7ebd7", alpha=.6, zorder=0)
    fits = {name: item for name, item in fit["candidates"].items() if item.get("success")}
    scores.bar(list(fits), [item["validation_rmse"] for item in fits.values()], color="#465d73")
    scores.set(xlabel="Candidate equation", ylabel="Validation RMSE (rad)")
    fig.suptitle(f"Pendulum identification · {fit['status']}")
    fig.savefig(out / "diagnostics.png", dpi=120)
    report["artifact_sha256"]["diagnostics.png"] = digest(out / "diagnostics.png")
    if "calibration" in fit:
        sensitivity = Figure(figsize=(8, 3.6), layout="constrained")
        k_panel, c_panel = sensitivity.subplots(1, 2)
        clock = (fit["calibration"].get("clock_sensitivity") or {}).get("point_ranges") or {}
        for key, panel, unit in (("k", k_panel, "s⁻²"), ("damping", c_panel, "s⁻¹")):
            ranges = (("v0.1 conditional HAC", fit["uncertainty"].get(key)),
                      ("Admissible block refits", fit["reliability"]["intervals"].get(key)),
                      ("Clock sensitivity", clock.get(key)))
            for j, (_, limits) in enumerate(ranges):
                if limits is not None:
                    panel.plot(limits, [j,j], "o-", lw=2, ms=4, color="#365d78")
                else:
                    panel.text(.02, j, "Unavailable", transform=panel.get_yaxis_transform(), va="center")
            panel.set(yticks=range(3), yticklabels=[label for label, _ in ranges], ylim=(-.6,2.6),
                      xlabel=f"{key} ({unit})")
            panel.grid(axis="x", alpha=.2)
        sensitivity.suptitle("Parameter intervals and clock sensitivity")
        sensitivity.savefig(out / "calibration-sensitivity.png", dpi=120)
        report["artifact_sha256"]["calibration-sensitivity.png"] = digest(out / "calibration-sensitivity.png")
    write_json(out / "report.json", report)
    return report
