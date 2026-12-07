"""Initial-value simulations of three planar pendulum hypotheses, in SI time."""

import math

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.integrate import solve_ivp


MODELS = ("linear", "ideal", "damped")


def simulate(
    model: str,
    times: ArrayLike,
    k: float,
    damping: float,
    theta0: float,
    velocity0: float,
) -> NDArray[np.float64]:
    """Return angle in radians. Initial conditions apply at the first supplied time."""
    t = np.asarray(times, dtype=float)
    if model not in MODELS:
        raise ValueError(f"Unknown pendulum model {model!r}.")
    if t.ndim != 1 or not len(t) or not np.all(np.isfinite(t)) or np.any(np.diff(t) <= 0):
        raise ValueError("Simulation times must be finite and strictly increasing.")
    if not np.all(np.isfinite([k, damping, theta0, velocity0])) or k <= 0 or damping < 0:
        raise ValueError("Finite parameters, positive k and nonnegative damping are required.")
    if model != "damped" and damping != 0:
        raise ValueError("An undamped model requires damping=0.")
    if len(t) == 1:
        return np.array([theta0], dtype=float)

    def rhs(_time: float, state: NDArray[np.float64]) -> tuple[float, float]:
        theta, velocity = state
        restoring = theta if model == "linear" else math.sin(theta)
        return velocity, -k * restoring - damping * velocity

    elapsed = t - t[0]
    sol = solve_ivp(rhs, (0, elapsed[-1]), (theta0, velocity0), t_eval=elapsed,
                    method="DOP853", rtol=2e-9, atol=1e-10)
    if not sol.success:
        raise RuntimeError(sol.message)
    return sol.y[0]
