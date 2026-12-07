"""Training-only block refits and pre-forecast checks of pendulum model adequacy."""

from collections.abc import Sequence

import numpy as np
from numpy.typing import ArrayLike
from scipy.integrate import ODEintWarning
from scipy.optimize import least_squares
from scipy.stats import t as student_t

from .inference import LOWER, PARAMETERS, UPPER, _noise_scale, _trajectory_and_jacobian


METHOD = "Contiguous delete-group jackknife with Student-t scaling and admissible-model envelope"
GROUP_COUNT = 8


def _refit(t, y, model, initial, mask, scale, loss="soft_l1"):
    """Keep the full time grid and original IVP origin when training values are masked."""
    cached_param = residual = jacobian = None

    def evaluate(p):
        nonlocal cached_param, residual, jacobian
        if cached_param is None or not np.array_equal(p, cached_param):
            trajectory, sensitivities = _trajectory_and_jacobian(model, t, p)
            residual = trajectory[mask] - y[mask]
            jacobian = sensitivities[mask]
            cached_param = p.copy()
        return residual, jacobian

    count = len(initial)
    fit = least_squares(lambda p: evaluate(p)[0].copy(), initial,
                        jac=lambda p: evaluate(p)[1].copy(), bounds=(LOWER[:count], UPPER[:count]),
                        loss=loss, f_scale=scale, x_scale="jac", max_nfev=45,
                        ftol=5e-8, xtol=5e-8, gtol=5e-8)
    if not fit.success or not np.all(np.isfinite(fit.x)):
        raise ValueError("Subset optimization did not converge.")
    return fit


def _jackknife(t, y, model, candidate, scale):
    # Equal-size contiguous groups of observed scores. Missing frames remain on the ODE grid.
    observed = np.isfinite(y)
    indices = np.flatnonzero(observed)
    count = 4 if model == "damped" else 3
    estimate = np.array([candidate["parameters"][key] for key in PARAMETERS[:count]])
    groups = min(GROUP_COUNT, len(indices) // 4)
    result = {"k": None, "damping": None, "group_count": groups, "completed_blocks": 0,
              "conditional_on_model": model, "reason": None, "k_unit": "s^-2", "damping_unit": "s^-1"}
    if groups < 5:
        result["reason"] = "At least five contiguous groups of four observations are required."
        return result
    estimates = []
    for block in np.array_split(indices, groups):
        keep = observed.copy()
        keep[block] = False
        try:
            trial = _refit(t, y, model, estimate, keep, scale)
        except (RuntimeError, ValueError, FloatingPointError, np.linalg.LinAlgError, ODEintWarning):
            result["reason"] = "A delete-block refit failed."
            return result
        estimates.append(trial.x)
        result["completed_blocks"] += 1
    # Differences in group size are at most one observed timestamp.
    estimates = np.asarray(estimates)
    se = np.sqrt((groups - 1) / groups * np.sum((estimates - estimates.mean(axis=0))**2, axis=0))
    halfwidth = student_t.ppf(.975, groups - 1) * se
    for index in (0, 3):
        if index >= count:
            continue
        key = PARAMETERS[index]
        # A local interval at an active bound can be misleading. Report unavailability.
        if key in candidate["active_bounds"] or not np.isfinite(halfwidth[index]):
            result["reason"] = "At least one parameter is on a fitting bound or has undefined uncertainty."
            continue
        result[key] = [float(max(LOWER[index], estimate[index] - halfwidth[index])),
                       float(min(UPPER[index], estimate[index] + halfwidth[index]))]
    return result


def _residual_diagnostics(t, y, train_end, prediction):
    residual = prediction - y
    train = residual[:train_end]
    adjacent = np.isfinite(train[:-1]) & np.isfinite(train[1:])
    differences = np.diff(train)[adjacent]
    finite_train = np.isfinite(train)
    if len(differences) >= 6:
        innovation = np.median(np.abs(differences - np.median(differences))) * 1.4826 / np.sqrt(2)
    else:
        innovation = _noise_scale(t[:train_end][finite_train], y[:train_end][finite_train])
    amplitude = float(np.ptp(np.quantile(y[:train_end][finite_train], [.1, .9])) / 2)
    limit = float(max(.020, .045 * amplitude, 5.5 * innovation))
    # A run of signed residuals over several frames measures local directional error.
    width = max(5, round(.32 / np.median(np.diff(t[:train_end]))))
    peak = 0.
    for segment in (train, residual[train_end:]):
        for chunk in np.array_split(segment, max(1, len(segment) // width)):
            valid = chunk[np.isfinite(chunk)]
            if len(valid) >= 4:
                peak = max(peak, abs(float(np.median(valid))))
    validation = residual[train_end:]
    val_error = float(np.nanmedian(np.abs(validation)))
    val_limit = float(max(.026, .075 * amplitude, 4.0 * innovation))
    return {"peak_block_median_abs_rad": peak, "block_threshold_rad": limit,
            "validation_median_abs_rad": val_error, "validation_threshold_rad": val_limit,
            "training_innovation_scale_rad": float(innovation), "block_width_frames": width,
            "exceeds_threshold": peak > limit or val_error > val_limit}


def _envelope(names: Sequence[str], intervals: dict, parameter: str):
    parts = []
    for model in names:
        if parameter == "damping" and model != "damped":
            parts.append([0., 0.])
        elif (pair := intervals[model][parameter]) is not None:
            parts.append(pair)
        else:
            return None
    if not parts or (parameter == "damping" and "damped" not in names):
        return None
    return [min(p[0] for p in parts), max(p[1] for p in parts)]


def assess(times: ArrayLike, angles: ArrayLike, fit: dict) -> dict:
    """Assess an unmodified analyze() result on the matching observations, in seconds/radians.

    A withheld forecast may still be scored by the caller after physical abstention.
    Future angles are never used to choose a state, threshold or parameter interval.
    """
    t, y = np.asarray(times, dtype=float), np.asarray(angles, dtype=float)
    if (t.ndim != 1 or y.shape != t.shape or not np.all(np.isfinite(t))
            or np.any(np.diff(t) <= 0) or np.any(np.isinf(y))):
        raise ValueError("Expected equal-length chronological finite timestamps and angles with optional missing values.")
    train_end, val_end = fit["split_indices"]
    if [train_end, val_end] != [3 * len(t) // 5, 4 * len(t) // 5]:
        raise ValueError("The fit and observations must have the same chronological split.")
    result = {"state": "insufficient_observations", "reason": fit["reason"],
              "admissible_models": [], "selected_model": None, "method": METHOD,
              "intervals": {"k": None, "damping": None}, "conditional_intervals": {},
              "diagnostics": {}, "warnings": list(fit["warnings"]), "parameter_interval_status": "unavailable"}
    forecast = fit["forecast_model"]
    if not forecast:
        result["state"] = {"model_mismatch": "unsupported_dynamics_suspected",
                           "fit_failed": "optimization_failure"}.get(fit["status"], "insufficient_observations")
        return result

    t, y = t[:val_end] - t[0], y[:val_end]
    accepted = []
    for name in fit["admissible_models"]:
        candidate = fit["candidates"][name]
        keys = PARAMETERS if name == "damped" else PARAMETERS[:3]
        parameters = np.array([candidate["parameters"][key] for key in keys])
        prediction = _trajectory_and_jacobian(name, t, parameters)[0]
        diagnostics = _residual_diagnostics(t, y, train_end, prediction)
        result["diagnostics"][name] = diagnostics
        if not diagnostics["exceeds_threshold"]:
            accepted.append(name)
    if not accepted:
        result.update(state="unsupported_dynamics_suspected",
                      reason="All admissible equations have structured residuals or excessive validation error. "
                             "Unmodelled motion and measurement or calibration errors are possible.")
        return result
    result["admissible_models"] = accepted
    if len(fit["candidates"]) == 1:
        result.update(state="conditional_fixed_model", reason="A single equation was supplied for fitting.")
    elif len(accepted) > 1 or not fit["comparison_complete"]:
        result.update(state="ambiguous_models", reason="Several equations remain admissible or the comparison is incomplete.")
    else:
        result.update(state="supported_model", selected_model=accepted[0],
                      reason="One fitted candidate met the comparison and residual criteria.")
    train = np.isfinite(y[:train_end])
    scale = _noise_scale(t[:train_end][train], y[:train_end][train])
    per_model = {name: _jackknife(t[:train_end], y[:train_end], name, fit["candidates"][name], scale)
                 for name in accepted}
    result["conditional_intervals"] = per_model
    result["intervals"] = {key: _envelope(accepted, per_model, key) for key in ("k", "damping")}
    if result["intervals"]["k"] is not None:
        result["parameter_interval_status"] = "conditional_on_clock_geometry_and_admissible_models"
    if len(accepted) > 1:
        result["warnings"].append("The envelope spans candidate coefficients. Linear effective frequency squared "
                                  "and nonlinear g/L have different physical interpretations.")
    return result
