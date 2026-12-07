"""Scientific decisions and delete-block intervals on independent analytic cases."""

import json

import numpy as np
import pytest

from physiq.inference import analyze


def test_low_amplitude_keeps_ambiguity_and_uses_every_admissible_interval():
    from physiq.reliability import assess

    t = np.arange(0, 8, 1/24) + 17
    y = 0.16 * np.cos(3 * (t - t[0])) + np.random.default_rng(711).normal(0, .003, len(t))
    fit = analyze(t, y)
    result = assess(t, y, fit)
    assert result["state"] == "ambiguous_models" and result["selected_model"] is None
    assert {"linear", "ideal"} <= set(result["admissible_models"])
    low, high = result["intervals"]["k"]
    assert low < 9 < high
    for name in result["admissible_models"]:
        interval = result["conditional_intervals"][name]["k"]
        assert low <= interval[0] <= interval[1] <= high
    json.dumps(result, allow_nan=False)


def test_future_and_absolute_origin_cannot_change_scientific_assessment():
    from physiq.reliability import assess

    t = np.arange(0, 8, 1/24) + 420
    y = (0.8 * np.cos(3 * (t-t[0]))).tolist()
    y[1::17] = [None] * len(y[1::17])
    fit = analyze(t, y, fixed_model="linear")
    result = assess(t, y, fit)
    assert result["state"] == "conditional_fixed_model"
    assert result["conditional_intervals"]["linear"]["completed_blocks"] == 8
    end = fit["split_indices"][1]
    y[end:] = [25] * (len(y)-end)
    assert result == assess(t, y, analyze(t, y, fixed_model="linear"))


def test_validation_disturbance_blocks_physical_interpretation_even_with_a_forecast():
    from physiq.reliability import assess

    t = np.arange(0, 9, 1/24)
    y = 0.75 * np.cos(3*t)
    y[3*len(t)//5:4*len(t)//5] += 0.14
    fit = analyze(t, y)
    assert fit["forecast_model"]
    result = assess(t, y, fit)
    assert result["state"] == "unsupported_dynamics_suspected"
    assert result["intervals"]["k"] is None
    assert result["reason"] and fit["forecast_model"]


def test_short_and_missing_yield_explained_abstention():
    from physiq.reliability import assess

    t = np.arange(12)/24
    y = [None] * len(t)
    result = assess(t, y, analyze(t, y))
    assert result["state"] == "insufficient_observations"
    assert result["reason"] and result["intervals"] == {"k": None, "damping": None}
    with pytest.raises(ValueError):
        assess(t[::-1], y, analyze(t, y))


def test_delete_group_intervals_obey_the_known_clock_transformation():
    from physiq.reliability import assess

    rng = np.random.default_rng(733)
    t = np.arange(0, 9, 1/24)
    y = .9*np.cos(3*t+.4) + rng.normal(0,.012,len(t))
    y[9:16] = np.nan
    nominal = assess(t, y, analyze(t,y,fixed_model="linear"))
    ratio = 1.06
    stretched = assess(400 + ratio*t, y, analyze(400 + ratio*t,y,fixed_model="linear"))
    np.testing.assert_allclose(stretched["intervals"]["k"], np.asarray(nominal["intervals"]["k"])/ratio**2,
                               atol=2e-5, rtol=1e-6)


def test_locked_evaluation_requires_matching_manifest_before_creating_artifacts(tmp_path):
    from experiments.reliability_v02 import ROOT, run

    missing = tmp_path / "run"
    with pytest.raises(ValueError, match="matching development manifest"):
        run(ROOT/"configs/reliability_v02.json","locked",missing,None)
    lock = tmp_path / "lock.json"
    lock.write_text('{"frozen_signature":{"configuration":"different"}}', encoding="utf8")
    with pytest.raises(ValueError, match="matching development manifest"):
        run(ROOT/"configs/reliability_v02.json","locked",missing,lock)
    assert not missing.exists()
