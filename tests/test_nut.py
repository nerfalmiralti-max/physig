"""Synthetic, development-only regression cases for the optional hollow-bob detector."""

import json

import numpy as np
import pytest

from experiments.tracking_shift_probe import PIVOT, background, draw, render
from experiments.vision_v02 import measurement_rows, metrics
from physiq.vision import track_video


def test_metal_proxy_localizes_the_center_instead_of_a_facet(tmp_path):
    path = tmp_path / "metal_nut_proxy.avi"
    truth, _, pivot = render(path, "metal_nut_proxy")
    meta, rows = track_video(path, pivot, method="nut", reliability=True)
    scores = metrics(measurement_rows(rows, truth, 4))
    assert scores["stable_correct"] >= 90
    assert scores["false_positive"] <= 2
    assert meta["model_sha256"]
    assert all(row["svm_margin"] > 0 for row in rows if row["status"] == "ok")


def test_nut_requires_positive_learned_evidence_and_abstains_when_hidden():
    from physiq.nut import NutDetector

    wall = background("plain_wall")
    detector = NutDetector()
    for x in [62, 70, 78, 86]:
        frame = draw(wall, (x, 106), "metal_nut_proxy", 10)
        seen = detector.detect(frame, PIVOT)
        assert seen.status == "ok"
        assert np.hypot(seen.x-x, seen.y-106) <= 2
    missing = detector.detect(wall, PIVOT)
    assert missing.x is missing.y is None
    assert missing.status != "ok"
    assert detector.detect(frame, PIVOT).status == "ok"
    detector.weights.fill(0)
    detector.bias = -1.
    refused = detector.detect(frame, PIVOT)
    assert refused.x is refused.y is None
    assert refused.status == "unreliable"


def test_nut_rejects_malformed_artifact(tmp_path):
    from physiq.nut import NutDetector, NUT_MODEL_PATH

    model = json.loads(NUT_MODEL_PATH.read_text(encoding="utf-8"))
    model["weights"][0] = float("nan")
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(model), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid"):
        NutDetector(path)

def test_nut_does_not_confirm_clutter_when_rim_lacks_contrast(tmp_path):
    from experiments.nut_probe import PROFILES, SEEDS, generate

    path = tmp_path / "faint.avi"
    truth = generate(path, "weak", SEEDS["development"] + PROFILES.index("weak"))
    _, rows = track_video(path, PIVOT, method="nut", reliability=True)
    assert metrics(measurement_rows(rows, truth, 4))["false_positive"] == 0
