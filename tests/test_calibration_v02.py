"""Independent time-scaling, image geometry and metrology contract checks."""

import copy
import json
import math

import numpy as np
import pytest

from physiq.calibration import apply_calibration, interpret_calibration, load_calibration
from physiq.inference import analyze


def reference_clock(bound=.02):
    return {"recorded_duration_s": 10.5, "reference_duration_s": 10.,
            "reference": "independent event timer", "relative_bound": bound}


def test_elapsed_clock_preserves_readings_and_audits_broken_decoder_and_header():
    rows = [dict(time_s=20 + t, theta_rad=None, time_source=source,
                 decoder_timestamp_ms=ms, decoder_pts_fps_ticks=tick)
            for t, ms, tick, source in zip(
                [0, .05, .10, .15, .40], [0., 50., 50., 43., None],
                [0, 1, 1, None, 8], ["decoder_timestamp"] * 2 + ["fps_approximation"] * 3)]
    original = copy.deepcopy(rows)
    cfg = load_calibration({"clock": reference_clock()})
    calibrated, meta = apply_calibration(rows, cfg, {"fps": 30})
    assert rows == original
    assert [r["recorded_time_s"] for r in calibrated] == [r["time_s"] for r in rows]
    assert calibrated[-1]["time_s"] == pytest.approx(.4 / 1.05)
    timing = meta["timing"]
    assert timing["decoder_timestamp_ms"]["duplicates"] == 1
    assert timing["decoder_timestamp_ms"]["backward_steps"] == 1
    assert timing["decoder_timestamp_ms"]["missing"] == 1
    assert timing["decoder_pts_fps_ticks"]["duplicates"] == 1
    assert timing["fallback_frames"] == 3
    assert timing["normalized_gap_steps"] == 1
    assert timing["nominal_fps_inconsistent"] is True


@pytest.mark.parametrize("data", [
    {"clock": {**reference_clock(), "reference": ""}},
    {"clock": {**reference_clock(), "recorded_duration_s": 0}},
    {"clock": reference_clock(1.)}, {"length_m": True}, {"length_m": float("inf")},
    {"length_bound_m": .01}, {"position_bound_px": -.01},
    {"reference_distance_px": 400}, {"unknown_key": 5}, {"geometry": "almost good"},
    {"length_m": .5, "length_bound_m": .6}, {"pivot_px": [0, False]},
    {"meters_per_pixel": .1, "reference_distance_m": 1, "reference_distance_px": 10},
])
def test_rejects_invalid_measurements(data):
    with pytest.raises(ValueError):
        load_calibration(data)


def test_spatial_reference_bounds_angles_missing_data_and_projection_warning():
    cfg = load_calibration({"pivot_px": [20, 30], "position_bound_px": 1, "pivot_bound_px": 2,
                            "reference_distance_m": 1., "reference_distance_px": 50,
                            "reference_distance_bound_m": .02, "reference_distance_bound_px": 1})
    rows = [dict(time_s=i, x_px=x, y_px=y, theta_rad=a) for i, (x, y, a)
            in enumerate([(14, 38, math.atan2(-6, 8))] * 6 + [(None, None, None)])]
    converted, meta = apply_calibration(rows, cfg, {})
    first = converted[0]
    assert first["x_m"] == pytest.approx(-.12)
    assert first["y_m"] == pytest.approx(.16)
    assert first["image_angle_bound_rad"] == pytest.approx(math.asin(.3))
    assert first["x_m_low"] == pytest.approx(-9 * 1.02 / 49)
    assert first["x_m_high"] == pytest.approx(-3 * .98 / 51)
    assert converted[-1]["image_angle_bound_rad"] is None
    assert meta["geometry"]["state"] == "unverified"
    assert meta["spatial"]["scale_range_m_per_px"] == pytest.approx([.98/51, 1.02/49])


def test_clock_transform_uncertainty_and_physical_interpretation_do_not_use_future_angles():
    t = np.arange(240) / 20
    theta = .6 * np.cos(3*t)
    raw = [dict(time_s=float(1.05 * ti), theta_rad=float(angle)) for ti, angle in zip(t, theta)]
    cfg = load_calibration({"clock": reference_clock(), "geometry": "frontoparallel_assumed",
                            "length_m": 1., "length_source": "measured", "length_bound_m": .01})
    rows, meta = apply_calibration(raw, cfg, {})
    fit = analyze([r["time_s"] for r in rows], theta, fixed_model="linear")
    report = interpret_calibration(fit, rows, cfg, meta)
    expected_k = fit["parameters"]["k"]
    assert expected_k == pytest.approx(9, rel=1e-6)
    assert report["clock_sensitivity"]["point_ranges"]["k"] == pytest.approx(
        [expected_k/1.02**2, expected_k/.98**2])
    assert report["clock_sensitivity"]["fixed_elapsed_forecast"]["max_endpoint_shift_rad"] > .05
    assert report["derived"]["gravity_m_s2"] is None
    assert report["geometry"]["state"] == "frontoparallel_assumed"
    for row in rows[fit["split_indices"][1]:]:
        row["theta_rad"] = 2.9
    assert interpret_calibration(fit, rows, cfg, meta) == report
    json.dumps(report, allow_nan=False)


def test_separate_gravity_and_length_require_qualified_external_information():
    fit = {"status": "ok", "forecast_model": "ideal", "parameters": {
        "k": 10., "damping": 0., "theta0": .5, "velocity0": 0.},
        "uncertainty": {"k": [9.9, 10.1], "damping": None}, "split_indices": [4, 5]}
    raw = [{"time_s": i*.1, "theta_rad": .4} for i in range(6)]
    def run(**kwargs):
        cfg = load_calibration(kwargs)
        rows, meta = apply_calibration(raw, cfg, {})
        return interpret_calibration(fit, rows, cfg, meta)["derived"]
    base = dict(clock=reference_clock(0), geometry="frontoparallel_assumed")
    assert run(length_m=1.)["gravity_m_s2"] is None
    valid = run(**base, length_m=.8, length_bound_m=.02, length_source="measured")
    assert valid["gravity_m_s2"]["value"] == pytest.approx(8.)
    assert valid["gravity_m_s2"]["range"] == pytest.approx([9.9*.78, 10.1*.82])
    derived_l = run(**base, gravity_m_s2=9.81, gravity_source="assumed", gravity_bound_m_s2=.01)
    assert derived_l["length_m"]["value"] == pytest.approx(.981)
    assert derived_l["length_m"]["reference_origin"] == "assumed"
    assert run(**{**base, "geometry": "violated"}, length_m=.8)["gravity_m_s2"] is None
    fit["status"] = "ambiguous"
    assert run(**base, length_m=.8, length_source="measured")["gravity_m_s2"] is None


def test_unknown_bounds_stay_unknown_and_concentric_image_translation_preserves_angles():
    raw = [dict(x_px=4., y_px=3., time_s=0., theta_rad=math.atan2(4, 3))]
    cfg = load_calibration({"pivot_px": [0, 0], "pivot_bound_px": .5, "meters_per_pixel": .02})
    rows, meta = apply_calibration(raw, cfg, {})
    assert rows[0]["pivot_angle_bound_rad"] == pytest.approx(math.asin(.1))
    assert rows[0]["image_angle_bound_rad"] is None
    assert rows[0]["x_m_low"] is None
    assert meta["time_state"] == "temporal_calibration_unverified"
    assert meta["spatial"]["scale_range_m_per_px"] is None
    shifted = [{**raw[0], "x_px": 19., "y_px": 20.}]
    shifted_rows, _ = apply_calibration(shifted, cfg, {"pivot_px": [15, 17]})
    assert rows[0]["radius_px"] == shifted_rows[0]["radius_px"]


@pytest.mark.parametrize("broken", [[0, 0, .1], [0, .12, .11], [0, float("nan"), .2]])
def test_corrupt_normalized_times_fail_before_fitting(broken):
    with pytest.raises(ValueError, match="timestamps"):
        apply_calibration([{"time_s": v, "theta_rad": 0.} for v in broken], load_calibration(None))


def test_reported_reference_pair_configuration_can_be_replayed():
    cfg = load_calibration({"reference_distance_m": .4, "reference_distance_px": 80})
    rows, meta = apply_calibration([{"time_s": 0., "theta_rad": None}], cfg)
    report = interpret_calibration({"forecast_model": None, "parameters": {}}, rows, cfg, meta)
    assert load_calibration(report["configuration"]) == cfg


def test_coherent_pixel_error_refits_ignore_held_out_positions_and_preserve_abstentions():
    t = np.arange(241)/20
    y = .48*np.cos(3*t)
    raw = [dict(time_s=float(ts), theta_rad=float(theta), x_px=100*math.sin(theta), y_px=100*math.cos(theta))
           for ts, theta in zip(t, y, strict=True)]
    cfg = load_calibration({"pivot_px": [0, 0], "pivot_bound_px": 1, "position_bound_px": 0.4})
    rows, meta = apply_calibration(raw, cfg)
    fit = analyze(t, y, fixed_model="linear")
    result = interpret_calibration(fit, rows, cfg, meta)
    scenarios = result["coordinate_sensitivity"]["scenarios"]
    assert len(scenarios) == 4
    assert any(r["max_future_shift_rad"] is not None and r["max_future_shift_rad"] > .001 for r in scenarios)
    for row in rows[fit["split_indices"][1]:]:
        row.update(x_px=None, y_px=None, theta_rad=None)
    assert interpret_calibration(fit, rows, cfg, meta) == result


def test_declared_known_geometry_failure_precedes_radius_flag_and_large_disks_have_no_angle_bound():
    cfg = load_calibration({"pivot_px": [0, 0], "geometry": "violated", "pivot_bound_px": 2})
    raw = [dict(time_s=i, x_px=0, y_px=1 + i, theta_rad=0) for i in range(12)]
    rows, meta = apply_calibration(raw, cfg)
    assert rows[0]["pivot_angle_bound_rad"] is None
    assert meta["geometry"]["state"] == "violated"
