"""Experimental hollow-bob SVM. The standard disk model is independent."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from .scene_quality import TrackingOptions
from .tracker import DISTANCE, OCTANT, Detection, StationaryScene, _patches

NUT_MODEL_PATH = Path(__file__).resolve().parent / "models" / "nut_v1.json"
MIN_MARGIN = 1.5  # Frozen on development clips after testing low-contrast clutter.
RADII = (4, 6, 8, 10, 13, 17, 22, 28)
BANDS = ((.0, .34), (.34, .57), (.57, .82), (.82, 1.04), (1.04, 1.35), (1.35, 1.7))
MASKS = np.array([((DISTANCE >= lo) & (DISTANCE < hi) & (OCTANT == j)).ravel()
                  for lo, hi in BANDS for j in range(8)], dtype=np.float32)
MASKS /= MASKS.sum(axis=1, keepdims=True)


def features(gray: np.ndarray) -> np.ndarray:
    """Absolute luminance contrast tolerates bright and dark facets on the same rim."""
    wall = np.median(gray[:, DISTANCE > 1.45], axis=1).astype(np.float32)
    contrast = np.abs(gray.astype(np.float32) - wall[:, None, None]).reshape(len(gray), -1)
    # A capped signal limits isolated highlights. Retain both weak and strong sectors.
    signal = contrast / (contrast + 32.)
    sectors = (signal @ MASKS.T).reshape(len(gray), len(BANDS), 8)
    return np.sort(sectors, axis=2)[:, :, [0, 2, 4, 6, 7]].reshape(len(gray), -1)


def candidates(gray: np.ndarray, pivot: tuple[float, float]) -> np.ndarray:
    """Center a square annulus on compact edges, suppressing cores and distant clutter."""
    height, width = gray.shape
    kernel = np.ones((3, 3), np.uint8)
    gradient = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, kernel)
    gradient = np.minimum(gradient, 60).astype(np.float32)

    def mean(radius: float) -> np.ndarray:
        side = 2*round(radius) + 1
        return cv2.blur(gradient, (side, side))

    result = []
    for r in RADII:
        if min(height, width) <= 2*r:
            continue
        response = mean(1.04*r) - .25*mean(.28*r) - .75*mean(1.62*r)
        peaks = response == cv2.dilate(response, np.ones((7, 7), np.uint8))
        y, x = np.nonzero(peaks & (response > 5.))
        indices = np.flatnonzero((x > r) & (x < width-r) & (y > r) & (y < height-r)
                                 & (np.hypot(x-pivot[0], y-pivot[1]) > 1.9*r))
        best = indices[np.argsort(response[y[indices], x[indices]], kind="stable")[-8:]]
        result.extend((x[i], y[i], r) for i in best)
    return np.asarray(result, dtype=np.float32).reshape(-1, 3)


class NutDetector:
    """Causal detector for annular targets in a single fixed-camera scene."""

    def __init__(self, model_path: Path = NUT_MODEL_PATH, *, options: TrackingOptions | None = None):
        record = json.loads(model_path.read_text(encoding="utf-8"))
        self.weights = np.asarray(record["weights"], dtype=np.float32)
        self.bias = float(record["bias"])
        if (record.get("schema") != "nut-v1" or self.weights.shape != (len(BANDS)*5,)
                or not np.isfinite(self.weights).all() or not np.isfinite(self.bias)):
            raise ValueError(f"Invalid nut SVM artifact: {model_path}")
        self.previous: tuple[float, float] | None = None
        self.options = options or TrackingOptions()
        self.scene = StationaryScene()

    def detect(self, frame: np.ndarray, pivot: tuple[float, float], time_s: float | None = None) -> Detection:
        self.scene.begin(frame)
        positions = candidates(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), pivot)
        if not len(positions):
            self.previous = None
            return Detection(None, None, 0., "missing")
        patches = _patches(frame, positions)
        gray = cv2.cvtColor(patches.reshape(-1, 17, 3), cv2.COLOR_BGR2GRAY).reshape(-1, 17, 17)
        margins = features(gray) @ self.weights + self.bias
        allowed = margins > MIN_MARGIN
        if not allowed.any():
            self.previous = None
            return Detection(None, None, 0., "unreliable")
        if self.scene.frames > 1 and self.options.background_rejection:
            moving = self.scene.changed(patches[allowed], positions[allowed])
            if moving.any():
                allowed[allowed] = moving
            elif self.scene.frames > 3 or self.previous is None:
                self.previous = None
                return Detection(None, None, 0., "unconfirmed_motion")
        rank = np.where(allowed, margins, -np.inf)
        if self.previous is not None and self.options.temporal_ranking:
            distance = np.linalg.norm(positions[:, :2]-self.previous, axis=1)
            rank -= np.minimum(distance/max(8., .12*min(frame.shape[:2])), 3.)
        best = int(rank.argmax())
        x, y, radius = positions[best]
        far = np.hypot(positions[:, 0]-x, positions[:, 1]-y) > 2*radius
        if rank[best] - rank[far].max(initial=-np.inf) < .25:
            self.previous = None
            return Detection(None, None, 0., "ambiguous")
        # Neighboring scales may sample opposite sides of the hole. Fuse only
        # overlapping, accepted centers, weighted by their own learned margins.
        near = allowed & (np.hypot(positions[:, 0]-x, positions[:, 1]-y) <= .35*radius)
        center = np.average(positions[near, :2], weights=margins[near], axis=0)
        self.previous = float(center[0]), float(center[1])
        self.scene.remember(frame, self.previous)
        margin = float(margins[best])
        return Detection(*self.previous, margin/(1+margin), "ok")
