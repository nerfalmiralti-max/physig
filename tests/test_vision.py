import json

import cv2
import numpy as np
import pytest

from physiq.tracker import BobDetector, ClassicalDetector, MODEL_PATH
from physiq.vision import TrajectoryBuilder, VideoClock, track_video


def scene(position, shade, bright):
    """Independent fixture with gradient, line clutter and optional occlusion."""
    frame = np.full((112, 144, 3), bright, np.uint8)
    frame[:, 90:] = np.clip(bright + 10, 0, 255)
    cv2.line(frame, (3, 80), (30, 84), (80, 100, 90), 2)
    cv2.circle(frame, (68, 12), 3, (50, 55, 58), -1)
    if position:
        cv2.line(frame, (68, 12), position, (115, 120, 110), 1, cv2.LINE_AA)
        cv2.circle(frame, position, 7, shade, -1, cv2.LINE_AA)
    return frame


@pytest.mark.parametrize("shade,background", [
    ((35, 40, 30), 180), ((190, 192, 200), 55), ((30, 80, 220), 145),
])
def test_frozen_model_finds_unseen_static_bob(shade, background, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    detector = BobDetector()
    center = (95, 77)
    detection = detector.detect(scene(center, shade, background), (68, 12))
    assert detection.status == "ok"
    assert np.linalg.norm(np.array([detection.x, detection.y]) - center) <= 2
    assert 0 <= detection.quality <= 1


def test_blank_frame_has_no_localization():
    output = BobDetector().detect(np.full((90, 120, 3), 90, np.uint8), (55, 10))
    assert output.x is None and output.y is None
    assert output.status != "ok"


def test_classifier_decision_actually_controls_acceptance(tmp_path):
    frame = scene((80, 76), (45, 60, 30), 200)
    assert ClassicalDetector().detect(frame, (68, 12)).status == "ok"
    artifact = json.loads(MODEL_PATH.read_text(encoding="utf8"))
    artifact.update(weights=[0.] * 23, bias=-1.)
    path = tmp_path / "reject-all.json"
    path.write_text(json.dumps(artifact), encoding="utf8")
    out = BobDetector(path).detect(frame, (68, 12))
    assert out.x is None and out.status == "unreliable"


def test_identical_separated_candidates_marked_ambiguous():
    frame = np.full((120, 160, 3), 180, np.uint8)
    for point in [(40, 68), (120, 68)]:
        cv2.circle(frame, point, 8, (40, 40, 40), -1, cv2.LINE_AA)
    out = BobDetector().detect(frame, (80, 10))
    assert out.status == "ambiguous" and out.x is None


def test_moving_bob_with_stationary_decoy_disappears_and_returns():
    detector = BobDetector()
    positions = [56, 60, 64, 68, 72, 76, None, None, None, 79, 76, 73]
    results = []
    for x in positions:
        frame = scene((x, 78) if x else None, (25, 45, 75), 190)
        cv2.circle(frame, (109, 73), 5, (80, 75, 85), -1, cv2.LINE_AA)
        results.append(detector.detect(frame, (68, 12)))
    assert [r.x for r in results[3:6]] == pytest.approx(positions[3:6], abs=2.)
    assert all(r.x is None and r.status != "ok" for r in results[6:9])
    assert [r.x for r in results[9:]] == pytest.approx(positions[9:], abs=2.)


def test_slow_oscillation_and_pause_at_turning_point():
    detector = BobDetector()
    positions = [78, 78, 79, 79, 80, 80, 81, 81, 82, 82, 82, 82, 81, 80, 79, 78]
    estimates = []
    for x in positions:
        frame = scene((x, 78), (35, 40, 70), 190)
        estimates.append(detector.detect(frame, (68, 12)).x)
    assert estimates == pytest.approx(positions, abs=1.5)


def test_stationary_scene_noise_eventually_yields_unconfirmed_motion():
    detector = BobDetector()
    rng = np.random.default_rng(321)
    clean = scene((90, 78), (35, 40, 70), 190).astype(np.int16)
    outcomes = []
    for _ in range(14):
        frame = np.clip(clean + rng.integers(-2, 3, size=clean.shape), 0, 255).astype(np.uint8)
        outcomes.append(detector.detect(frame, (68, 12)))
    assert outcomes[0].status == "ok"
    assert all(r.x is None for r in outcomes[-4:])


def test_calibration_smoothing_unwrapping_and_missing_values():
    from physiq.tracker import Detection

    builder = TrajectoryBuilder((100.0, 80.0), 0.002, 2)
    def add(t, deg, radius=40):
        a = np.deg2rad(deg)
        return builder.add(t, Detection(100 + radius*np.sin(a), 80 + radius*np.cos(a), .9, "ok"))
    first = add(0, 170)
    second = add(.2, -170)
    assert first["theta_raw_rad"] == pytest.approx(np.deg2rad(170))
    assert second["theta_raw_rad"] == pytest.approx(np.deg2rad(-170))
    assert second["theta_rad"] == pytest.approx(np.pi)
    assert second["x_m"] == pytest.approx(.08*np.sin(np.deg2rad(-170)))
    assert second["y_m"] == pytest.approx(.08*np.cos(np.deg2rad(-170)))
    missing = builder.add(.3, Detection(None, None, 0., "missing"))
    assert missing["theta_rad"] is None and missing["x_m"] is None
    for i in range(4):
        add(.4 + .05*i, -170)
    rejected = add(.7, -170, radius=90)
    assert rejected["theta_raw_rad"] is not None and rejected["theta_rad"] is None
    assert rejected["status"] == "radial_outlier"


def test_clock_keeps_irregular_decoder_times_and_labels_fallback():
    clock = VideoClock(30.)
    result = [clock.advance(v) for v in [125., 157., 211., 211., 280.]]
    assert [r[0] for r in result] == pytest.approx([0., .032, .086, .086 + 1/30, .155])
    assert result[3][1] == "fps_approximation"
    assert result[2][1] == "decoder_timestamp"
    clock = VideoClock(None)
    clock.advance(0)
    with pytest.raises(ValueError, match="timestamp"):
        clock.advance(0)


def test_clock_uses_pts_when_backend_position_is_stale():
    clock = VideoClock(25)
    assert clock.advance(0, 7) == (0., "decoder_timestamp")
    actual, source = clock.advance(0, 10)
    assert actual == pytest.approx(.12)
    assert source == "decoder_pts"


def test_video_roundtrip_native_pixels_and_missing(tmp_path):
    path = tmp_path / "independent.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 20, (144, 112))
    assert writer.isOpened()
    for p in [(84, 80), (82, 80), None, (78, 82), (76, 82)]:
        writer.write(scene(p, (25, 50, 70), 200))
    writer.release()
    meta, rows = track_video(path, (68, 12), max_width=108, meters_per_pixel=.003)
    assert meta["width"] == 144 and meta["processing_width"] == 108
    assert len(rows) == 5
    assert [r["time_s"] for r in rows] == pytest.approx(np.arange(5)/20)
    assert rows[2]["theta_rad"] is None
    assert rows[0]["x_px"] == pytest.approx(84, abs=2)
    assert rows[0]["theta_rad"] == pytest.approx(np.arctan2(16, 68), abs=.035)
    assert rows[-1]["y_m"] == pytest.approx(70*.003, abs=.006)
    with pytest.raises(ValueError, match="pivot"):
        track_video(path, (200, 12))


def test_io_rejects_corruption_and_missing_path(tmp_path):
    path = tmp_path / "bad.mp4"
    with pytest.raises(FileNotFoundError):
        track_video(path, (10, 10))
    path.write_bytes(b"not a video")
    with pytest.raises(ValueError, match="decode|open"):
        track_video(path, (10, 10))


@pytest.mark.parametrize("ext", ["mp4", "mov"])
def test_mpeg4_containers_and_variable_radius_warning(ext, tmp_path):
    path = tmp_path / ("color." + ext)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 24, (144, 112))
    if not writer.isOpened():
        pytest.skip(f"MPEG-4 Part 2 encoder unavailable in {ext} on this backend")
    for y in [56, 58, 60, 67, 73, 79, 83, 86]:
        writer.write(scene((78, y), (35, 65, 195), 170))
    writer.release()
    meta, rows = track_video(path, (68, 12))
    assert meta["decoded_frame_count"] == 8
    assert meta["observed_radius"]["count"] == 8
    assert meta["observed_radius"]["relative_p90_p10_span"] > .2
    assert any("perspective" in s for s in meta["warnings"])
    assert sum(r["status"] == "radial_outlier" for r in rows) >= 1
    assert [r["x_px"] for r in rows] == pytest.approx([78.]*8, abs=2)


def test_file_size_checked_before_decoder(tmp_path, monkeypatch):
    from physiq import vision

    monkeypatch.setattr(vision, "MAX_FILE_BYTES", 16)
    path = tmp_path / "sample.avi"
    path.write_bytes(bytes(17))
    monkeypatch.setattr(cv2, "VideoCapture", lambda *_: pytest.fail("opened oversized input"))
    with pytest.raises(ValueError, match="size"):
        track_video(path, (2, 2))


def test_working_size_requires_explicit_reduction_and_duration_is_bounded(tmp_path, monkeypatch):
    from physiq import vision

    path = tmp_path / "short.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (144, 112))
    assert writer.isOpened()
    for _ in range(4):
        writer.write(scene((81, 75), (55, 60, 65), 205))
    writer.release()
    monkeypatch.setattr(vision, "MAX_WORK_PIXELS", 100*100)
    with pytest.raises(ValueError, match="--max-width"):
        track_video(path, (68, 12))
    meta, rows = track_video(path, (68, 12), max_width=100)
    assert meta["processing_width"] == 100 and len(rows) == 4
    monkeypatch.setattr(vision, "MAX_DURATION_S", .15)
    with pytest.raises(ValueError, match="duration"):
        track_video(path, (68, 12), max_width=100)
