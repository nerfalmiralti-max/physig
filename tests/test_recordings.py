import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

from physiq.cli import main, read_observations


def invoke(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["physiq", *map(str, args)])
    return main()


def test_generate_preserves_existing_sidecar_and_input(tmp_path, monkeypatch):
    path = tmp_path / "experiment.csv"
    sidecar = path.with_suffix(".json")
    sidecar.write_bytes(b"previous evidence")
    assert invoke(monkeypatch, "generate", "--out", path) == 2
    assert sidecar.read_bytes() == b"previous evidence"
    assert not path.exists()


def test_fit_rejects_reusing_nonempty_run_directory(tmp_path, monkeypatch):
    path = tmp_path / "observations.csv"
    assert invoke(monkeypatch, "generate", "--out", path) == 0
    out = tmp_path / "trial"
    out.mkdir()
    (out / "report.json").write_bytes(b"historical record")
    assert invoke(monkeypatch, "fit", path, "--out", out) == 2
    assert (out / "report.json").read_bytes() == b"historical record"


@pytest.mark.parametrize("content", ["time_s,time_s,theta_rad\n0,1,.4\n",
                                     "time_s,theta_rad\n0\n", "time_s,theta_rad\ninf,.1\n"])
def test_csv_rejects_ambiguous_or_invalid_measurements(tmp_path, content):
    path = tmp_path / "bad.csv"
    path.write_text(content)
    with pytest.raises(ValueError):
        read_observations(path)


def test_real_workflow_with_separate_synthetic_reference(tmp_path, monkeypatch):
    movie = tmp_path / "test.avi"
    assert invoke(monkeypatch, "video", "--profile", "dark", "--out", movie) == 0
    manifest = tmp_path / "trial.json"
    manifest.write_text(json.dumps({"schema_version": 1, "trial_id": "integration-21",
        "session_id": "independent-render", "source_kind": "synthetic", "split": "regression",
        "source_description": "generated MJPEG video", "calibration": {"pivot_px": [96, 19],
        "clock": {"recorded_duration_s": 10., "reference_duration_s": 10., "reference": "test clock",
                  "relative_bound": .01}, "geometry": "frontoparallel_assumed"}}))
    with movie.with_suffix(".truth.csv").open() as f:
        truth = list(csv.DictReader(f))
    labels = tmp_path / "labels.csv"
    with labels.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["annotator", "frame_index", "visible", "x_px", "y_px", "pivot_x_px", "pivot_y_px"])
        for i in (10, 110, 180, 195):
            writer.writerow(["synthetic_reference", i, "true", truth[i]["x_truth_px"], truth[i]["y_truth_px"], 96, 19])
    out = tmp_path / "trial-report"
    assert invoke(monkeypatch, "recording", movie, "--metadata", manifest, "--annotations", labels, "--out", out) == 0
    result = json.loads((out / "report.json").read_text())
    assert result["input"]["trial"]["source_kind"] == "synthetic"
    assert result["annotations"]["labeled_frames"] == 4
    assert result["annotations"]["per_annotator"]["synthetic_reference"]["future_forecast_count"] == 2
    assert result["scientific_decision"]["clock"] == "externally_referenced"
    assert result["calibration"] and result["reliability"]["state"]
    assert result["evaluation"]["future_observed_count"] > 0
    clip = cv2.VideoCapture(str(out / "overlay.avi"))
    try:
        assert clip.isOpened() and int(clip.get(cv2.CAP_PROP_FRAME_COUNT)) == len(truth)
    finally:
        clip.release()
    assert (out / "calibration-sensitivity.png").is_file()


def test_phase_error_uses_matched_positive_crossings_without_bridging_missing_frames():
    from physiq.reporting import oscillation_errors
    t = np.arange(0, 8.01, .025)
    ref = np.sin(np.pi*t)
    pred = .8*np.sin(np.pi*(t-.1))
    scores = oscillation_errors(t, ref, pred)
    assert scores["phase_error_rad"] == pytest.approx(np.pi*.1, abs=1e-6)
    assert scores["amplitude_error_rad"] == pytest.approx(-.2, abs=.005)
    assert scores["maximum_deviation_rad"] >= .3
    ref[:] = np.nan
    assert oscillation_errors(t, ref, pred)["phase_error_rad"] is None


def test_assumed_clock_never_confers_external_reference_status():
    from physiq.analysis import analyze_rows
    t = np.arange(180)/20
    rows = [{"time_s": ti, "theta_rad": .5*np.cos(3*ti)} for ti in t]
    _, fit = analyze_rows(rows, {}, fixed_model="linear", calibration={
        "geometry": "frontoparallel_assumed", "clock": {"recorded_duration_s": 10,
        "reference_duration_s": 10, "reference": "assumed playback speed", "source": "assumed"}})
    assert fit["scientific_decision"]["clock"] == "clock_scale_assumed"
    assert fit["scientific_decision"]["physical_interpretation"] == "recorded_time_scale_only"
