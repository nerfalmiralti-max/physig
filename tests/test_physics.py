"""Independent reference cases and scientific failure modes."""

import json

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.special import ellipj, ellipk


def ideal_reference(times, amplitude, k):
    # Elliptic-function solution for a libration released from rest.
    m = np.sin(amplitude / 2) ** 2
    sn = ellipj(ellipk(m) - np.sqrt(k) * times, m)[0]
    return 2 * np.arcsin(np.sin(amplitude / 2) * sn)


def test_linear_solver_matches_closed_form_at_irregular_absolute_times():
    from physiq.physics import simulate

    t = np.array([20.0, 20.15, 20.72, 21.1, 23.8])
    expected = 0.6 * np.cos(3 * (t - 20)) - 0.3 * np.sin(3 * (t - 20))
    np.testing.assert_allclose(simulate("linear", t, 9, 0, 0.6, -0.9), expected, atol=1e-7)


def test_nonlinear_period_and_phase_match_elliptic_solution():
    from physiq.physics import simulate

    t = np.linspace(0, 11, 203)
    observed = simulate("ideal", t, 11, 0, 1.6, 0)
    np.testing.assert_allclose(observed, ideal_reference(t, 1.6, 11), atol=2e-7)


@pytest.mark.parametrize("times,k,c", [([1, 0], 1, 0), ([0, 1], 0, 0), ([0, 1], 1, -1)])
def test_simulator_rejects_nonphysical_parameters_or_times(times, k, c):
    from physiq.physics import simulate

    with pytest.raises(ValueError):
        simulate("damped", times, k, c, 1, 0)


def test_small_angle_models_are_ambiguous_and_forecast_without_separate_g_and_l():
    from physiq.inference import analyze

    t = np.arange(0, 10, 0.05)
    y = 0.09 * np.cos(2.8 * t)
    result = analyze(t, y)
    assert result["status"] == "ambiguous"
    assert result["selected_model"] is None
    assert result["forecast_model"] in {"linear", "ideal"}
    assert set(result["admissible_models"]) == {"linear", "ideal"}
    assert result["uncertainty"]["conditional_on_model"] == result["forecast_model"]
    assert result["candidates"]["linear"]["k_meaning"] == "effective_squared_angular_frequency"
    assert result["candidates"]["ideal"]["k_meaning"] == "g_over_L_under_point_pendulum_assumptions"
    values = [result["candidates"][m]["parameters"]["k"] for m in result["admissible_models"]]
    assert result["admissible_k_point_range"] == [min(values), max(values)]
    assert result["parameters"]["k"] == pytest.approx(2.8**2, rel=0.005)
    assert set(result["parameters"]) == {"k", "damping", "theta0", "velocity0"}
    assert np.max(np.abs(result["prediction"][-40:] - y[-40:])) < 0.003
    json.dumps(result, allow_nan=False)


def test_incomplete_candidate_comparison_only_provides_conditional_forecast(monkeypatch):
    from physiq import inference

    original = inference._fit
    def without_damped(model, *args):
        if model == "damped":
            raise RuntimeError("Integration failure")
        return original(model, *args)

    monkeypatch.setattr(inference, "_fit", without_damped)
    t = np.linspace(0, 12, 211)
    result = inference.analyze(t, ideal_reference(t, 1.65, 8.0))
    assert result["status"] == "ambiguous"
    assert result["selected_model"] is None
    assert result["comparison_complete"] is False
    assert result["forecast_model"] == "ideal"
    assert result["admissible_models"] == ["ideal"]
    assert result["warnings"]


@pytest.mark.parametrize("fault", ["gap", "milliseconds", "leading_dropout"])
def test_unsupported_timebase_declines_before_frequency_scan(fault, monkeypatch):
    from physiq import inference

    t = np.arange(240) / 20
    y = np.cos(3 * t)
    if fault == "gap":
        t[105:] += 25
    elif fault == "milliseconds":
        t = 1000 * t
    else:
        y[:70] = np.nan

    def unexpected_scan(*_):
        pytest.fail("Invalid timebase reached the frequency grid")

    monkeypatch.setattr(inference, "_harmonic_seed", unexpected_scan)
    result = inference.analyze(t, y)
    assert result["status"] == "insufficient_data"
    assert result["warnings"]
    assert result["candidates"] == {}


def test_ideal_large_angle_selected_by_independent_reference():
    from physiq.inference import analyze

    t = np.linspace(0, 12, 211)
    result = analyze(t, ideal_reference(t, 1.65, 8.0))
    assert result["selected_model"] == "ideal"
    assert result["parameters"]["k"] == pytest.approx(8.0, rel=0.005)


def test_robust_damped_fit_with_irregular_sampling_gaps_and_outliers():
    from physiq.inference import analyze

    rng = np.random.default_rng(41)
    t = np.r_[0, np.cumsum(rng.uniform(0.036, 0.052, 239))]
    clean = solve_ivp(
        lambda _, x: (x[1], -8.4 * np.sin(x[0]) - 0.23 * x[1]),
        (0, t[-1]), (1.15, -0.4), t_eval=t, method="Radau", rtol=1e-10, atol=1e-11
    ).y[0]
    y = clean + rng.normal(0, 0.012, len(t))
    y[::17] = np.nan
    y[9::29] += 0.5
    result = analyze(t, y)
    assert result["status"] == "ok"
    assert result["selected_model"] == "damped"
    assert result["parameters"]["k"] == pytest.approx(8.4, rel=0.025)
    assert result["parameters"]["damping"] == pytest.approx(0.23, abs=0.025)
    assert np.sqrt(np.mean((result["prediction"][-48:] - clean[-48:]) ** 2)) < 0.025
    for key in ("k", "damping"):
        lo, hi = result["uncertainty"][key]
        assert lo < result["parameters"][key] < hi
    assert result["uncertainty"]["hac_lags"] > 0
    json.dumps(result, allow_nan=False)


def test_held_out_data_cannot_change_model_parameters_or_predictions():
    from physiq.inference import analyze

    t = np.linspace(0, 11, 180)
    y = ideal_reference(t, 1.5, 8.0)
    base = analyze(t, y)
    assert base["split_indices"] == [108, 144]
    y[144:] = np.nan
    future_hidden = analyze(t, y)
    for key in ("status", "parameters", "selected_model", "prediction", "uncertainty", "candidates"):
        assert future_hidden[key] == base[key]
    y[108:144] += 0.5
    validation_changed = analyze(t, y)
    for name, fit in base["candidates"].items():
        assert fit["parameters"] == validation_changed["candidates"][name]["parameters"]


@pytest.mark.parametrize("duration, amplitude", [(0.4, 1.2), (8.0, 0.0005)])
def test_short_window_and_low_excitation_decline_identification(duration, amplitude):
    from physiq.inference import analyze

    t = np.linspace(0, duration, 100)
    result = analyze(t, amplitude * np.cos(3 * t))
    assert result["status"] == "insufficient_data"
    assert result["selected_model"] is None
    assert result["warnings"]
    json.dumps(result, allow_nan=False)


def test_constant_offset_outside_the_model_family_is_reported():
    from physiq.inference import analyze

    t = np.linspace(0, 10, 200)
    result = analyze(t, 0.9 + 0.5 * np.cos(3 * t))
    assert result["status"] == "model_mismatch"
    assert result["selected_model"] is None


def test_fixed_model_uses_only_requested_equation_and_keeps_interval_semantics():
    from physiq.inference import analyze

    t = np.linspace(0, 8, 140)
    result = analyze(t, 0.3 * np.cos(3 * t), fixed_model="linear")
    assert set(result["candidates"]) == {"linear"}
    assert result["selected_model"] == "linear"
    assert result["uncertainty"]["damping"] is None


def test_missing_validation_declines_selection():
    from physiq.inference import analyze

    t = np.linspace(0, 8, 140)
    y = np.cos(3 * t)
    y[84:112] = np.nan
    result = analyze(t, y)
    assert result["status"] == "insufficient_data"
    assert result["prediction"] == [None] * len(t)
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("model", ["linear", "ideal", "damped"])
def test_trajectory_sensitivities_match_independent_simulated_perturbations(model):
    from physiq.inference import _trajectory_and_jacobian
    from physiq.physics import simulate

    t = np.linspace(0, 7, 89)
    p = np.array([9.7, 0.85, -0.65, 0.16]) if model == "damped" else np.array([9.7, 0.85, -0.65])
    _, observed = _trajectory_and_jacobian(model, t, p)
    def independently_integrate(values):
        return simulate(model, t, values[0], values[3] if len(values) == 4 else 0., values[1], values[2])

    for j in range(len(p)):
        step = np.zeros_like(p)
        step[j] = 1e-4
        central = (independently_integrate(p + step) - independently_integrate(p - step)) / (2e-4)
        np.testing.assert_allclose(observed[:, j], central, atol=2e-5, rtol=3e-5)
