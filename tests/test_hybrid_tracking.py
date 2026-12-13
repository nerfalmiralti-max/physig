"""End-to-end and detector-level checks for the versioned search paths."""
import hashlib
from pathlib import Path

import cv2
import numpy as np

from physiq.scene_quality import TrackingOptions
from physiq.tracker import BobDetector
from physiq.vision import track_video

ROOT = Path(__file__).resolve().parents[1]


def test_nut_is_explicit_and_records_its_own_classifier():
    meta, rows = track_video(ROOT/'frontend/public/sample.webm', (96, 19), method='nut', reliability=True)
    expected = hashlib.sha256((ROOT/'physiq/models/nut_v1.json').read_bytes()).hexdigest()
    assert meta['model_sha256'] == expected and meta['method'] == 'nut'
    assert len(rows) == 201 and rows[-1]['time_s'] == 10.


def test_hybrid_reacquires_after_occlusion_without_inventing_centres():
    detector = BobDetector(options=TrackingOptions(hybrid_search=True))
    results = []
    for i, x in enumerate([130, 147, 164, 181, 198, 215, None, None, 338, 356]):
        frame = np.full((640, 480, 3), 210, np.uint8)
        if x is not None:
            cv2.circle(frame, (x, 315), 13, (39, 60, 130), -1, cv2.LINE_AA)
        detected = detector.detect(frame, (240, 70), i/30)
        results.append(detected)
        if x is None:
            assert detected.x is None and detected.y is None
        else:
            assert detected.status == 'ok' and abs(detected.x-x) < 1 and abs(detected.y-315) < 1
    assert detector.local_searches > 0 and detector.full_searches >= 3


def test_hybrid_falls_back_to_full_frame_at_a_large_innovation():
    detector = BobDetector(options=TrackingOptions(hybrid_search=True))
    for i, x in enumerate([100, 115, 130, 145, 160, 175, 364]):
        frame = np.full((640, 480, 3), 210, np.uint8)
        cv2.circle(frame, (x, 330), 14, (35, 59, 130), -1, cv2.LINE_AA)
        found = detector.detect(frame, (240, 70), i/30)
    assert abs(found.x-364) < 1
    assert detector.recoveries >= 1
