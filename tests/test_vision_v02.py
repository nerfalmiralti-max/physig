import cv2
import numpy as np
import pytest

from physiq.tracker import BobDetector
from physiq.vision import track_video


def desk_frames():
    rng = np.random.default_rng(309)
    wall = np.full((120, 160, 3), 172, np.uint8)
    for x, y in rng.integers([3, 3], [157, 117], size=(150, 2)):
        cv2.rectangle(wall, (x, y), (x + 2, y + 4), (112, 130, 120), -1)
    for x in [49, 53, 57, 61, 65, 69, 73, 77, 81, 85]:
        frame = wall.copy()
        cv2.circle(frame, (x, 82), 7, (44, 52, 79), -1, cv2.LINE_AA)
        yield frame


def clip(path, frames):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 20, (160, 120))
    assert writer.isOpened()
    for frame in frames:
        writer.write(frame)
    writer.release()


def test_camera_translation_blocks_angles_and_prefix_is_causal(tmp_path):
    points = list(desk_frames())
    transform = np.float32([[1, 0, 6], [0, 1, -3]])
    tail = [cv2.warpAffine(frame, transform, (160, 120)) for frame in points[6:]]
    short, long = tmp_path / "short.avi", tmp_path / "long.avi"
    clip(short, points[:6])
    clip(long, points[:6] + tail)
    _, prefix = track_video(short, (80, 12), reliability=True)
    _, full = track_video(long, (80, 12), reliability=True)
    assert prefix == full[:6]
    assert full[3]["camera_state"] == "stable_background"
    assert full[3]["theta_rad"] is not None
    assert full[3]["svm_margin"] > 0
    assert full[3]["consecutive_accepted_frames"] >= 1
    assert full[7]["camera_state"] == full[7]["status"] == "camera_motion"
    assert full[7]["camera_displacement_px"] == pytest.approx(np.hypot(6, 3), abs=.7)
    assert full[7]["theta_rad"] is None
    assert full[7]["consecutive_accepted_frames"] == 0


def test_textureless_background_and_visibility_are_distinct(tmp_path):
    wall = np.full((120, 160, 3), 180, np.uint8)
    points = []
    for x in [94, 90, 86, 82, None, None, 70, 67]:
        frame = wall.copy()
        if x:
            cv2.circle(frame, (x, 81), 7, (23, 62, 82), -1, cv2.LINE_AA)
        points.append(frame)
    path = tmp_path / "occlusion.avi"
    clip(path, points)
    _, rows = track_video(path, (80, 11), reliability=True)
    assert rows[3]["camera_state"] == "background_unobservable"
    assert rows[3]["theta_rad"] is not None
    assert all(r["observation_state"] == "missing_or_occluded" for r in rows[4:6])
    assert rows[6]["x_px"] == pytest.approx(70, abs=2)


def test_new_motion_proposals_still_require_a_positive_svm():
    from physiq.scene_quality import TrackingOptions

    detector = BobDetector(options=TrackingOptions())
    detector.weights.fill(0)
    detector.bias = -1
    for frame in desk_frames():
        result = detector.detect(frame, (80, 12))
        assert result.x is None and result.y is None


def test_different_appearance_at_predicted_position_is_not_the_hidden_bob():
    from physiq.scene_quality import TrackingOptions
    tracker = BobDetector(options=TrackingOptions())
    for i in range(10):
        frame = np.full((120, 160, 3), 155, np.uint8)
        pos = (44+4*i, 85)
        shade = (33, 48, 68) if i < 9 else (242, 228, 214)
        cv2.circle(frame, pos, 7, shade, -1, cv2.LINE_AA)
        found = tracker.detect(frame, (80, 12), i/20)
        if i == 8:
            assert found.x == pytest.approx(76, abs=1)
    assert found.x is None


def test_evaluation_counts_wrong_positions_as_both_false_positive_and_miss():
    from experiments.vision_v02 import measurement_rows, metrics
    truth, rows = [], []
    for i, (visibility, x) in enumerate([("visible", 1.), ("partial", 8.), ("hidden", 0.), ("visible", None)]):
        truth.append(dict(frame_index=i, recorded_time_s=i, x_truth_px=0, y_truth_px=0,
                          visibility=visibility, camera_moved=False))
        rows.append(dict(frame_index=i, time_s=i, theta_rad=None if x is None else .01,
                         x_px=x, y_px=0., status="missing" if x is None else "ok"))
    scores = metrics(measurement_rows(rows, truth, 4.))
    assert scores["visible"] == 3 and scores["accepted"] == 3
    assert scores["false_positive"] == scores["false_negative"] == 2
    assert scores["localization_precision"] == scores["localization_recall"] == 1/3
    assert scores["hidden_false_detection_fraction"] == 1
