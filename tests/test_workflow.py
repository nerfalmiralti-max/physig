import csv
import json
import subprocess
import sys

import numpy as np


def cli(*args):
    return subprocess.run([sys.executable, "-m", "physiq", *map(str, args)],
                          text=True, capture_output=True)


def test_synthetic_csv_is_reproducible_and_fit_excludes_truth(tmp_path):
    first, second = tmp_path / "one.csv", tmp_path / "two.csv"
    for path in (first, second):
        run = cli("generate", "--profile", "irregular_missing", "--seed", 21, "--out", path)
        assert run.returncode == 0, run.stderr
    assert first.read_bytes() == second.read_bytes()
    with first.open() as f:
        rows = list(csv.DictReader(f))
    times = np.array([float(row["time_s"]) for row in rows])
    assert np.ptp(np.diff(times)) > 0.001
    assert any(row["theta_rad"] == "" for row in rows)
    assert all(row["theta_truth_rad"] for row in rows)
    for row in rows:
        row["theta_truth_rad"] = "DO NOT FIT THIS COLUMN"
    with second.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    run = cli("fit", second, "--out", tmp_path / "report")
    assert run.returncode == 0, run.stderr
    report = json.loads((tmp_path / "report/report.json").read_text())
    assert report["forecast_model"] in ("linear", "ideal", "damped")
    assert report["evaluation"]["future_observed_rmse_rad"] < 0.08
    assert (tmp_path / "report/diagnostics.png").stat().st_size > 1000


def test_independent_reference_matches_small_amplitude_period():
    from physiq.synthetic import reference
    times = np.array([0., np.pi / 4, np.pi / 2, np.pi])
    for model in ("linear", "ideal", "damped"):
        angles = reference(model, times, 4., 0., 0.005)
        np.testing.assert_allclose(angles, [0.005, 0., -0.005, 0.005], atol=1e-7)


def test_video_truth_and_simulation_exports(tmp_path):
    movie = tmp_path / "case.avi"
    run = cli("video", "--profile", "light", "--seed", 15, "--out", movie)
    assert run.returncode == 0, run.stderr
    meta = json.loads(movie.with_suffix(".json").read_text())
    run = cli("analyze", movie, "--pivot", *meta["pivot_px"], "--out", tmp_path / "video_report")
    assert run.returncode == 0, run.stderr
    report = json.loads((tmp_path / "video_report/report.json").read_text())
    assert report["input"]["method"] == "learned"
    assert report["evaluation"]["future_observed_count"] > 0
    prediction = tmp_path / "changed.csv"
    run = cli("simulate", "--model", "damped", "--k", "10", "--damping", ".2",
              "--theta0", ".5", "--out", prediction)
    assert run.returncode == 0, run.stderr
    with prediction.open() as f:
        row = next(csv.DictReader(f))
    assert float(row["simulation_rad"]) == 0.5
    assert row["kind"] == "unvalidated_counterfactual"


def test_evaluation_uses_only_finite_paired_errors_in_each_horizon():
    from physiq.reporting import future_errors
    errors = future_errors([90., 80., 3., None, 5., 7.], [0., 0., 1., 6., 5., 3.], 2)
    assert errors["future_observed_count"] == 3
    np.testing.assert_allclose(errors["future_observed_rmse_rad"], np.sqrt(20 / 3))
    assert errors["early_future_observed_rmse_rad"] == 2
    np.testing.assert_allclose(errors["late_future_observed_rmse_rad"], np.sqrt(8))


def test_video_scoring_keeps_misses_and_false_detections_separate():
    from physiq.benchmark import tracking_metrics
    truth = [{"x_truth_px": 0., "y_truth_px": 0., "theta_truth_rad": 0., "visible": v}
             for v in (True, True, False)]
    rows = [{"x_px": x, "y_px": y, "theta_rad": a} for x, y, a in
            [(3., 4., .2), (None, None, None), (1., 1., .7)]]
    metrics = tracking_metrics(rows, truth)
    assert metrics["detected_position_error_mean_px"] == 5.
    assert metrics["missing_visible_fraction"] == .5
    assert metrics["hidden_false_detection_fraction"] == 1.
    assert metrics["angular_mae_rad"] == .2
