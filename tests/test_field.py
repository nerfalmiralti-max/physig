import csv
import json
import math

import cv2
import numpy as np
import pytest

from physiq.cli import parser, run
from physiq.reporting import digest


def test_blind_packet_and_post_fit_scores_are_bound_to_the_same_recording(tmp_path):
    from experiments.field import prepare, score

    movie = tmp_path / "day1.avi"
    writer = cv2.VideoWriter(str(movie), cv2.VideoWriter_fourcc(*"MJPG"), 20, (96, 80))
    for i in range(6):
        writer.write(np.full((80, 96, 3), 20*i, np.uint8))
    writer.release()
    packet, report = tmp_path / "packet", tmp_path / "report"
    prepare(movie, ["0", "3-5"], packet)
    assert sorted(p.name for p in packet.glob("*.png")) == [
        "0000.png", "0003.png", "0004.png", "0005.png"]
    image = cv2.imdecode(np.frombuffer((packet / "0004.png").read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    original = cv2.VideoCapture(str(movie))
    try:
        for _ in range(5):
            ok, decoded = original.read()
            assert ok
        np.testing.assert_array_equal(image, decoded)
    finally:
        original.release()
    labels = packet / "marks.csv"
    with labels.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [r["frame_index"] for r in rows] == ["0", "3", "4", "5"]
    assert all(not r[k] for r in rows for k in ("visible", "x_px", "y_px", "pivot_x_px", "pivot_y_px"))
    with pytest.raises(ValueError):
        prepare(movie, ["2"], packet)
    with pytest.raises(ValueError):
        prepare(movie, ["6"], tmp_path / "past-end")

    trial = tmp_path / "trial.json"
    trial.write_text(json.dumps(dict(schema_version=1, trial_id="a1", session_id="s1",
        source_kind="synthetic", source_description="blank test frames", split="regression",
        calibration={"pivot_px": [48, 10]})))
    with labels.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "annotator": "test", "visible": "false"})
    args = parser().parse_args(["recording", str(movie), "--metadata", str(trial),
                                "--annotations", str(labels), "--out", str(report)])
    run(args, render_plots=False)
    result = score(report, packet, 4, None)
    assert result["sha256"] == digest(movie)
    assert result["source_kind"] == "synthetic" and result["split"] == "regression"
    assert result["per_annotator"]["test"]["visible_coverage"] is None
    assert result["per_annotator"]["test"]["false_positive"] == 0
    assert result["period"]["estimate_s"] is None
    assert result["runtime_s"]["input_and_tracking"] > 0
    labels.write_text(labels.read_text() + "\n")
    with pytest.raises(ValueError, match="annotation"):
        score(report, packet, 4, None)


def test_pixel_errors_hidden_accepts_and_untracked_future_forecasts_have_distinct_denominators():
    from experiments.field import observer_metrics

    # Frame 0 is hidden. Frame 1 misses the mark, 2 has no detection, 3 is on target.
    rows = [dict(time_s=t, theta_rad=a, x_px=x, y_px=20, simulation_rad=.3,
                 segment="future" if i >= 2 else "validation")
            for i, (t, a, x) in enumerate([(0, 1, 10), (.1, .2, 20), (.2, None, None), (.4, 0., 10)])]
    marks = {0: None, 1: (10, 20, 10, 10), 2: (10, 20, 10, 10), 3: (10, 20, 10, 10)}
    result = observer_metrics(rows, marks, 4)
    assert result["visible_coverage"] == pytest.approx(2/3)
    assert result["false_positive"] == 2 and result["false_negative"] == 2
    assert result["accepted_hidden"] == 1 and result["missed_visible"] == 1
    assert result["mean_position_error_px"] == 5
    assert result["angle_rmse_rad"] == pytest.approx(math.sqrt(.02))
    assert result["future_count"] == 2 and result["future_rmse_rad"] == pytest.approx(.3)
    assert result["recovery_delay_s"] == pytest.approx([.3])
    del marks[2]
    assert observer_metrics(rows, marks, 4)["recovery_delay_s"] == [None]


def test_period_uses_repeated_crossings_in_elapsed_time_and_declines_gaps():
    from experiments.field import period_metrics

    rows = [dict(time_s=i/4, simulation_rad=value)
            for i, value in enumerate([0, 1, 0, -1, 0, 1, 0, -1, 0, 1])]
    assert period_metrics(rows, .98)["error_s"] == pytest.approx(.02)
    assert period_metrics(rows, None)["error_s"] is None
    rows[3]["simulation_rad"] = None
    assert period_metrics(rows, .98)["estimate_s"] is None
    with pytest.raises(ValueError):
        period_metrics(rows, float("nan"))
