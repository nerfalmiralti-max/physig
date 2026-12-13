"""Causal visual evidence for a fixed-camera, single-bob recording."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class TrackingOptions:
    """Matched switches for the v0.2 tracking ablations."""

    temporal_ranking: bool = True
    background_rejection: bool = True
    quality_filter: bool = True
    hybrid_search: bool = False


class CameraMonitor:
    """Compare distributed corners to the first frame in processing coordinates."""

    def __init__(self):
        self.reference = None
        self.corners = None

    def observe(self, frame: np.ndarray) -> tuple[str, float | None, int]:
        # The reference corner set is fixed. New images cannot add missing reference points.
        if self.reference is not None and (self.corners is None or len(self.corners) < 8):
            return "background_unobservable", None, 0
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape
        scale = min(1., 288 / max(w, h))
        if scale < 1:
            gray = cv2.resize(gray, (max(1, round(w*scale)), max(1, round(h*scale))),
                              interpolation=cv2.INTER_AREA)
        if self.reference is None:
            self.reference = gray
            self.corners = cv2.goodFeaturesToTrack(gray, 80, .035, 6, blockSize=5)
            return "reference_frame", None, 0
        options = dict(winSize=(15, 15), maxLevel=2)
        forward, good, _ = cv2.calcOpticalFlowPyrLK(self.reference, gray, self.corners, None, **options)
        backward, back_good, _ = cv2.calcOpticalFlowPyrLK(gray, self.reference, forward, None, **options)
        keep = (good.ravel() > 0) & (back_good.ravel() > 0)
        keep &= np.linalg.norm((backward-self.corners)[:, 0], axis=1) < 1.
        xy = self.corners[:, 0][keep]
        motion = (forward-self.corners)[:, 0][keep]
        if len(xy) < 8:
            return "background_unobservable", None, len(xy)
        median = np.median(motion, axis=0)
        coherent = np.linalg.norm(motion-median, axis=1) <= 1.5
        points = xy[coherent]
        # Require support across the image to avoid calling a moving bob the camera.
        width, height = gray.shape[::-1]
        quadrants = (points[:, 0] >= width/2).astype(int) + 2*(points[:, 1] >= height/2)
        if len(points) < max(8, .6*len(xy)) or len(np.unique(quadrants)) < 3:
            return "background_unobservable", None, len(points)
        displacement = float(np.linalg.norm(np.median(motion[coherent], axis=0))/scale)
        state = "camera_motion" if displacement > max(1.75/scale, .009*min(w, h)) else "stable_background"
        return state, displacement, len(points)


def motion_proposals(frame: np.ndarray, reference: np.ndarray, pivot: tuple[float, float]) -> np.ndarray:
    """Propose compact changes at extra scales when stronger fixed edges dominate DoG peaks."""
    h, w = frame.shape[:2]
    scale = min(1., 256/max(w, h))
    dims = (max(1, round(w*scale)), max(1, round(h*scale)))
    current = cv2.resize(frame, dims, interpolation=cv2.INTER_AREA)
    base = cv2.resize(reference, dims, interpolation=cv2.INTER_AREA)
    delta = current.astype(np.int16)-base
    offset = np.median(delta[::8, ::8], axis=(0, 1))
    change = np.max(np.abs(delta-offset.astype(np.int16)), axis=2)
    mask = (change > 15).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    components, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    extra = []
    for contour in sorted(components, key=cv2.contourArea, reverse=True)[:12]:
        moments = cv2.moments(contour)
        area = moments["m00"]
        r = np.sqrt(area/np.pi)/scale
        if not 3 <= r <= 32:
            continue
        x = (moments["m10"]/area+.5)/scale-.5
        y = (moments["m01"]/area+.5)/scale-.5
        if r < x < w-r and r < y < h-r and np.hypot(x-pivot[0], y-pivot[1]) > 1.9*r:
            extra.append((x, y, r))
    return np.asarray(extra, np.float32).reshape(-1, 3)
