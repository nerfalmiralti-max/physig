"""Robust chronological identification of a restricted pendulum model library."""

import math
import warnings as warning_control
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.integrate import ODEintWarning, odeint
from scipy.optimize import least_squares

from .physics import MODELS, simulate


Vector = NDArray[np.float64]
PARAMETERS = ("k", "theta0", "velocity0", "damping")
LOWER = np.array([0.1, -np.pi, -24.0, 0.0])
UPPER = np.array([100.0, np.pi, 24.0, 3.0])
INTERVAL_METHOD = "Approximate 95% conditional robust Wald interval, Bartlett HAC"
MAX_FREQUENCIES = 4096
OMEGA_SPAN = math.sqrt(UPPER[0]) - math.sqrt(LOWER[0])
MAX_PHASE_STEP = 0.5  # radians across the training window per frequency-grid step
K_MEANINGS = {
    "linear": "effective_squared_angular_frequency",
    "ideal": "g_over_L_under_point_pendulum_assumptions",
    "damped": "g_over_L_under_point_pendulum_assumptions",
}


@dataclass
class HarmonicSeed:
    omega: float
    theta0: float
    velocity0: float
    damping: float


def _harmonic_seed(t: Vector, y: Vector) -> HarmonicSeed:
    """Coarse irregular-time harmonic regression with an intercept for initialization."""
    # Limit work of the frequency scan on long recordings. All training residuals
    # still enter the final fit, including the extremes clipped for this scan.
    idx = np.linspace(0, len(t) - 1, min(1000, len(t)), dtype=int)
    sample_t = t[idx]
    sample_y = np.clip(y[idx], *np.quantile(y, [0.035, 0.965]))
    span = t[-1] - t[0]
    n_freq = min(MAX_FREQUENCIES, max(100, 1 + math.ceil(OMEGA_SPAN * span / MAX_PHASE_STEP)))
    frequencies = np.linspace(math.sqrt(LOWER[0]), math.sqrt(UPPER[0]), n_freq)
    best_error = float("inf")
    for omega in frequencies:
        phase = omega * sample_t
        basis = np.column_stack((np.cos(phase), np.sin(phase), np.ones_like(phase)))
        coefficients = np.linalg.lstsq(basis, sample_y, rcond=None)[0]
        error = np.mean((basis @ coefficients - sample_y) ** 2)
        if error < best_error:
            best_error = error
            best_omega = float(omega)
            cos_amp, sin_amp, _ = coefficients
    offsets = t - t[0]
    early = offsets <= 0.4 * span
    late = offsets >= 0.6 * span
    amplitude_first = np.quantile(np.abs(y[early]), 0.85)
    amplitude_last = max(1e-5, np.quantile(np.abs(y[late]), 0.85))
    separation = np.mean(t[late]) - np.mean(t[early])
    decay = 2 * math.log(max(1e-5, amplitude_first / amplitude_last)) / separation
    return HarmonicSeed(best_omega, float(cos_amp), float(best_omega * sin_amp),
                        float(np.clip(decay, 0.01, 2.5)))


def _noise_scale(t: Vector, y: Vector) -> float:
    # Compare each value with a linear interpolation of its two neighbors.
    # The divisor is the standard deviation under unit-variance i.i.d. noise.
    fraction = (t[1:-1] - t[:-2]) / (t[2:] - t[:-2])
    local = y[1:-1] - ((1 - fraction) * y[:-2] + fraction * y[2:])
    normalized = local / np.sqrt(1 + fraction**2 + (1 - fraction)**2)
    return max(0.001, float(1.4826 * np.median(np.abs(normalized - np.median(normalized)))))


def _trajectory_and_jacobian(model: str, t: Vector, p: Vector) -> tuple[Vector, Vector]:
    k, theta0, v0 = p[:3]
    if model == "linear":
        w = math.sqrt(k)
        sine, cosine = np.sin(w * t), np.cos(w * t)
        y = theta0 * cosine + v0 / w * sine
        dk = ((-theta0 * t - v0 / w**2) * sine + v0 * t / w * cosine) / (2 * w)
        return y, np.column_stack((dk, cosine, sine / w))

    c = p[3] if model == "damped" else 0.0

    def rhs(x: Vector, _time: float) -> tuple:
        # For each p, dS/dt = (df/dx) S + df/dp. Pairs store
        # sensitivity of angle and velocity to k, theta0, velocity0, c.
        angle, vel, sk, vk, sa, va, sv, vv, sc, vc = x
        sine = math.sin(angle)
        slope = -k * math.cos(angle)
        return (vel, -k * sine - c * vel,
                vk, slope * sk - c * vk - sine,
                va, slope * sa - c * va,
                vv, slope * sv - c * vv,
                vc, slope * sc - c * vc - vel)

    with warning_control.catch_warnings():
        warning_control.simplefilter("error", ODEintWarning)
        sol = odeint(rhs, (theta0, v0, 0, 0, 1, 0, 0, 1, 0, 0), t,
                     rtol=3e-8, atol=2e-9, mxstep=1000)
    return sol[:, 0], sol[:, 2:2 + 2 * len(p):2]


def _intervals(jac: Vector, r: Vector, scale: float, p: Vector, mask: NDArray) -> dict:
    n, count = jac.shape
    lags = min(len(mask) - 1, max(1, int(np.ceil(n ** (1 / 3)))))
    result = {"method": INTERVAL_METHOD, "k": None, "damping": None, "hac_lags": lags,
              "sensitivity_condition": None}
    weights = 1 / np.sqrt(1 + (r / scale) ** 2)
    weighted_jac = jac * (weights ** 1.5)[:, None]
    column_norm = np.linalg.norm(weighted_jac, axis=0)
    if np.min(column_norm) <= 1e-12:
        return result
    condition = np.linalg.cond(weighted_jac / column_norm)
    if np.isfinite(condition):
        result["sensitivity_condition"] = float(condition)
    if not np.isfinite(condition) or condition > 1e7:
        return result
    bread = np.linalg.pinv(weighted_jac.T @ weighted_jac, hermitian=True)
    scores = np.zeros((len(mask), count))
    scores[mask] = jac * (r * weights)[:, None]
    meat = scores.T @ scores
    for lag in range(1, lags + 1):
        cross = scores[lag:].T @ scores[:-lag]
        meat += (1 - lag / (lags + 1)) * (cross + cross.T)
    cov = (n / (n - count)) * bread @ meat @ bread.T
    for j in (0, 3):
        if j >= count:
            continue
        variance = cov[j, j]
        if not np.isfinite(variance) or variance < 0:
            continue
        radius = 1.96 * math.sqrt(variance)
        result[PARAMETERS[j]] = [float(max(LOWER[j], p[j] - radius)),
                                 float(min(UPPER[j], p[j] + radius))]
    return result


def _fit(
    model: str, t: Vector, y: Vector, train_end: int, val_end: int,
    seed: HarmonicSeed, scale: float,
) -> dict:
    t_train = t[:train_end]
    measured = np.isfinite(y[:train_end])
    observed = y[:train_end][measured]
    count = 4 if model == "damped" else 3
    lower, upper = LOWER[:count], UPPER[:count]
    cached_p = None
    cached_y = cached_jac = None

    def evaluate(p: Vector) -> tuple[Vector, Vector]:
        nonlocal cached_p, cached_y, cached_jac
        if cached_p is None or not np.array_equal(cached_p, p):
            traj, jac = _trajectory_and_jacobian(model, t_train, p)
            cached_p = p.copy()
            cached_y, cached_jac = traj[measured] - observed, jac[measured]
        return cached_y, cached_jac

    omega = seed.omega
    amplitude = min(2.7, np.hypot(seed.theta0, seed.velocity0 / omega))
    correction = (1 - amplitude**2 / 16) ** -2 if model != "linear" else 1.0
    base_k = omega**2 * correction
    # The damped sine regressor understates early amplitude. A second start
    # tries the observed early envelope and a nearby frequency for every model.
    starts = [
        [base_k, seed.theta0, seed.velocity0, seed.damping],
        [base_k * 1.12, 1.18 * seed.theta0, 1.18 * seed.velocity0, 0.5 * seed.damping],
    ]
    fits = []
    for start in starts:
        initial = np.clip(start[:count], lower + 1e-8, upper - 1e-8)
        try:
            fit = least_squares(
                lambda p: evaluate(p)[0].copy(), initial, jac=lambda p: evaluate(p)[1].copy(),
                bounds=(lower, upper), loss="soft_l1", f_scale=scale, x_scale="jac",
                ftol=5e-8, xtol=5e-8, gtol=5e-8, max_nfev=65,
            )
        except (ValueError, RuntimeError, ODEintWarning, FloatingPointError):
            continue
        if fit.success and np.isfinite(fit.cost):
            fits.append(fit)
    if not fits:
        return {"success": False, "reason": "No initialization converged."}

    fit = min(fits, key=lambda trial: trial.cost)
    p = fit.x
    params = dict(zip(PARAMETERS, map(float, p)))
    params.setdefault("damping", 0.0)
    predicted = simulate(model, t[:val_end], **params)
    valid = np.isfinite(y[train_end:val_end])
    validation_r = (predicted[train_end:] - y[train_end:val_end])[valid]
    residual, jac = evaluate(p)
    intervals = _intervals(jac, residual, scale, p, measured)
    complete_r = np.full(train_end, np.nan)
    complete_r[measured] = residual
    pairs = measured[:-1] & measured[1:]
    lag1 = None
    if np.sum(pairs) > 3:
        left, right = complete_r[:-1][pairs], complete_r[1:][pairs]
        if min(np.std(left), np.std(right)) > 1e-9:
            lag1 = float(np.corrcoef(left, right)[0, 1])
    return {
        "success": True, "parameters": params, "uncertainty": intervals,
        "train_rmse": float(np.sqrt(np.mean(residual**2))),
        "validation_rmse": float(np.sqrt(np.mean(validation_r**2))),
        "train_median_abs": float(np.median(np.abs(residual))),
        "validation_median_abs": float(np.median(np.abs(validation_r))),
        "train_residual_lag1": lag1, "train_soft_l1_cost": float(fit.cost),
        "converged_starts": len(fits), "nfev": fit.nfev, "termination": str(fit.message),
        "active_bounds": [name for name, flag in zip(PARAMETERS, fit.active_mask) if flag],
    }


def analyze(times: ArrayLike, angles: ArrayLike, *, fixed_model: str | None = None) -> dict[str, Any]:
    """Fit on the first 60% of timestamps, compare on the next 20%, predict the future."""
    if fixed_model is not None and fixed_model not in MODELS:
        raise ValueError(f"Unknown pendulum model {fixed_model!r}.")
    t, y = np.asarray(times, dtype=float), np.asarray(angles, dtype=float)
    if t.ndim != 1 or y.ndim != 1 or len(t) != len(y):
        raise ValueError("Supply one angle per timestamp as equally sized vectors.")
    if not np.all(np.isfinite(t)) or np.any(t[1:] <= t[:-1]):
        raise ValueError("Timestamps must be finite and strictly increasing.")
    n = len(t)
    train_end, val_end = 3 * n // 5, 4 * n // 5
    result = {
        "status": "insufficient_data", "selected_model": None, "forecast_model": None,
        "parameters": {}, "prediction": [None] * n, "split_indices": [train_end, val_end],
        "candidates": {}, "warnings": [], "reason": None, "admissible_models": [],
        "comparison_complete": False, "admissible_k_point_range": None, "k_meaning": None,
        "uncertainty": {"method": INTERVAL_METHOD, "k": None, "damping": None, "hac_lags": None,
                        "conditional_on_model": None},
    }

    def decline(reason: str, status: str = "insufficient_data") -> dict:
        result.update(status=status, reason=reason)
        result["warnings"].append(reason)
        return result

    train = np.isfinite(y[:train_end])
    if train.sum() < 16 or np.isfinite(y[train_end:val_end]).sum() < 5:
        return decline("At least 16 training and 5 validation observations are required.")
    with np.errstate(over="ignore"):
        t = t - t[0]
    if not np.all(np.isfinite(t)):
        return decline("Timestamp span exceeds the supported numerical range. Use seconds.")
    steps = np.diff(t)
    frame_step = float(np.median(steps[:train_end - 1]))
    if frame_step > np.pi / (3 * math.sqrt(LOWER[0])):
        return decline("Sampling cannot resolve the frequency search range. Check timestamp units (seconds).")
    gap_limit = max(2.0, 15 * frame_step)
    if np.max(steps) > gap_limit:
        return decline("Large timestamp gap. Use a contiguous recording with timestamps in seconds.")
    t_obs, y_obs = t[:train_end][train], y[:train_end][train]
    gaps = np.diff(np.r_[t[0], t_obs, t[train_end - 1]])
    if gaps.max() > gap_limit:
        return decline("Long gap in training measurements. Use a contiguous observed oscillation.")
    if t_obs[-1] - t_obs[0] > (MAX_FREQUENCIES - 1) * MAX_PHASE_STEP / OMEGA_SPAN:
        return decline("Training duration exceeds the resolved frequency-grid budget. Analyze a shorter clip.")
    spread = float(np.diff(np.quantile(y_obs, [0.1, 0.9])).item() / 2)
    scale = _noise_scale(t_obs, y_obs)
    if spread < max(0.012, 1.7 * scale):
        return decline("Insufficient angular excitation relative to measurement variation.")
    seed = _harmonic_seed(t_obs, y_obs)
    cycles = seed.omega * (t_obs[-1] - t_obs[0]) / (2 * np.pi)
    if cycles < 0.95 or seed.omega * np.median(np.diff(t_obs)) > np.pi / 3:
        return decline("The training window does not resolve an oscillation with sufficient samples.")
    names = [fixed_model] if fixed_model else MODELS
    candidates = result["candidates"]
    for model in names:
        try:
            candidates[model] = _fit(model, t, y, train_end, val_end, seed, scale)
        except (ValueError, RuntimeError, np.linalg.LinAlgError, ODEintWarning):
            candidates[model] = {"success": False, "reason": "Integration or sensitivity calculation failed."}
        candidates[model]["k_meaning"] = K_MEANINGS[model]
        if candidates[model]["success"]:
            candidates[model]["uncertainty"]["conditional_on_model"] = model
    fits = [name for name in names if candidates[name]["success"]]
    result["comparison_complete"] = len(fits) == len(names)
    if not fits:
        return decline("No candidate produced a converged fit and validation prediction.", "fit_failed")

    # The damped family contains the ideal one at c=0. Retain the extra
    # coefficient only if its interval and validation improvement support it.
    tolerance = max(0.0015, 0.22 * scale)
    if "damped" in fits and "ideal" in fits:
        interval = candidates["damped"]["uncertainty"]["damping"]
        gain = candidates["ideal"]["validation_median_abs"] - candidates["damped"]["validation_median_abs"]
        if interval is None or interval[0] <= 1e-6 or gain <= tolerance:
            fits.remove("damped")
    fits.sort(key=lambda name: candidates[name]["validation_median_abs"])
    best = fits[0]
    fit = candidates[best]
    mismatch_tolerance = max(0.03, 0.30 * spread, 3.5 * scale)
    if max(fit["train_median_abs"], fit["validation_median_abs"]) > mismatch_tolerance:
        return decline("No supported equation achieved adequate training and validation agreement.",
                       "model_mismatch")
    if fit["uncertainty"]["k"] is None or "k" in fit["active_bounds"]:
        return decline("Restoring coefficient is ill-conditioned or at an optimization bound.")
    admissible = [name for name in fits if
                  candidates[name]["validation_median_abs"] <= fit["validation_median_abs"] + tolerance
                  and candidates[name]["train_median_abs"] <= mismatch_tolerance
                  and candidates[name]["validation_median_abs"] <= mismatch_tolerance
                  and candidates[name]["uncertainty"]["k"] is not None
                  and "k" not in candidates[name]["active_bounds"]]
    if not result["comparison_complete"]:
        status = "ambiguous"
        reason = "A requested competing model failed to fit. Only a conditional forecast is available."
        result["warnings"].append(reason)
    elif len(admissible) > 1:
        status = "ambiguous"
        reason = "Validation errors of competing equations are within the angular resolution margin."
        result["warnings"].append(reason)
    else:
        status = "ok"
        reason = ("A fixed equation was requested." if fixed_model else
                  "This equation had the lowest validation median absolute error among supported fits.")
    if fit["train_residual_lag1"] is not None and abs(fit["train_residual_lag1"]) > 0.65:
        result["warnings"].append("Strong lag-one training residual dependence; intervals may understate uncertainty.")
    if fit["converged_starts"] < 2:
        result["warnings"].append("Only one initialization converged for the forecast model.")
    if fit["active_bounds"]:
        result["warnings"].append("A fitted coefficient is on a bound; local uncertainty may be unreliable.")
    k_values = [candidates[name]["parameters"]["k"] for name in admissible]
    forecast = simulate(best, t, **fit["parameters"])
    result.update(status=status, reason=reason, selected_model=best if status == "ok" else None,
                  forecast_model=best, parameters=fit["parameters"], uncertainty=fit["uncertainty"],
                  prediction=forecast.tolist(), admissible_models=admissible,
                  k_meaning=K_MEANINGS[best], admissible_k_point_range=[min(k_values), max(k_values)])
    return result
