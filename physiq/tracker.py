"""Local bob detection with a frozen patch classifier and an explicit classical baseline."""

from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass
import json
from pathlib import Path

import cv2
import numpy as np

from .scene_quality import TrackingOptions, motion_proposals

MODEL_PATH = Path(__file__).resolve().parent / "models" / "bob_svm.json"
RADII = (4, 6, 9, 13, 19, 26)
GRID = np.linspace(-1.8, 1.8, 17, dtype=np.float32)
GX, GY = np.meshgrid(GRID, GRID)
DISTANCE = np.hypot(GX, GY)
OCTANT = (np.floor(np.arctan2(GY, GX) / (np.pi/4) + 8).astype(int)) % 8
RINGS = ((.38, .72), (.72, 1.00), (1.00, 1.29), (1.29, 1.62))
SECTORS = [
    [((DISTANCE > a) & (DISTANCE <= b) & (OCTANT == j)) for j in range(8)]
    for a, b in RINGS
]


@dataclass(frozen=True)
class Detection:
    x: float | None
    y: float | None
    quality: float
    status: str


def _patch_features(patches: np.ndarray) -> np.ndarray:
    """Directional foreground/background contrasts on a 17 by 17 BGR sampling grid."""
    pixels = patches.astype(np.float32)
    core = np.median(pixels[:, DISTANCE < .45], axis=1)
    outer = np.median(pixels[:, DISTANCE > 1.48], axis=1)
    direction = core - outer
    distance = np.linalg.norm(direction, axis=1)
    # Map the background to zero and the core to roughly one, for any hue/polarity.
    axis = direction / np.maximum(distance, 12.)[:, None] ** 2
    projection = np.einsum("nijk,nk->nij", pixels - outer[:, None, None], axis)
    features = [np.minimum(distance / 120, 1.5)]
    for masks in SECTORS:
        means = np.stack([projection[:, mask].mean(axis=1) for mask in masks], axis=1)
        ordered = np.sort(means, axis=1)
        for j in (0, 2, 4, 6, 7):
            features.append(ordered[:, j])
    features.append(projection[:, DISTANCE < .7].std(axis=1))
    features.append(projection[:, DISTANCE > 1.3].std(axis=1))
    return np.ascontiguousarray(np.clip(np.column_stack(features), -3, 3), dtype=np.float32)


def _training_samples(seed: int, count: int) -> tuple[np.ndarray, np.ndarray]:
    """Independent local patch generator. No video, timing, dynamics or benchmark assets."""
    rng = np.random.default_rng(seed)
    patches = np.empty((count, 17, 17, 3), np.uint8)
    labels = np.empty(count, np.int32)
    for i in range(count):
        positive = i % 2 == 0
        labels[i] = 1 if positive else -1
        background = rng.uniform(25, 225, 3)
        color = rng.uniform(5, 250, 3)
        while np.linalg.norm(color - background) < 55:
            color = rng.uniform(5, 250, 3)
        image = (background + GX[..., None]*rng.uniform(-12, 12, 3)
                 + GY[..., None]*rng.uniform(-12, 12, 3))
        angle = rng.uniform(0, 2*np.pi)
        u = GX*np.cos(angle) + GY*np.sin(angle)
        v = GY*np.cos(angle) - GX*np.sin(angle)
        offset_x, offset_y = rng.uniform(-.17, .17, 2)
        radius = rng.uniform(.80, 1.23)
        circular = np.hypot((u-offset_x)*rng.uniform(.9, 1.12), v-offset_y)
        # Signed distance fields give partial coverage at the silhouette boundary.
        if positive:
            signed = radius - circular
            if rng.random() < .72:
                rod = (np.abs(u-offset_x) < rng.uniform(.04, .14)) & (v < 0)
                image[rod] = rng.uniform(20, 235, 3)
        else:
            kind = i//2 % 8
            if kind == 0:
                signed = np.full_like(u, -1.)
            elif kind == 1:
                signed = rng.uniform(.06, .35) - np.abs(u)
            elif kind == 2:
                signed = u - rng.uniform(-.9, .9)
            elif kind == 3:
                signed = np.minimum(rng.uniform(.13, .50)-np.abs(u), 1.35-np.abs(v))
            elif kind == 4:
                signed = radius - np.hypot(u-rng.uniform(.78, 1.48), v)
            elif kind == 5:
                signed = np.maximum(.12-np.abs(u), .12-np.abs(v))
            elif kind == 6:
                signed = rng.choice([rng.uniform(.12, .46), rng.uniform(1.65, 2.5)]) - circular
            else:
                signed = np.minimum(u+.32, v+.32)
        cover = np.clip(.5 + signed/rng.uniform(.12, .33), 0, 1)
        shading = u[..., None]*rng.uniform(-20, 20, 3) + v[..., None]*rng.uniform(-15, 15, 3)
        image += cover[..., None]*(color + shading - image)
        image += rng.normal(0, rng.uniform(.3, 8.), image.shape)
        patches[i] = np.clip(np.rint(image), 0, 255)
    return _patch_features(patches), labels


def train_model(output: Path, seed: int = 47011, count: int = 4800) -> None:
    import scipy
    from scipy.optimize import minimize

    if count < 64:
        raise ValueError("Train on at least 64 synthetic patches.")
    features, labels = _training_samples(seed, count)
    features = np.column_stack([features, np.ones(count)])
    def objective(parameters: np.ndarray) -> tuple[float, np.ndarray]:
        gap = np.maximum(0., 1. - labels*(features @ parameters))
        penalty = parameters.copy()
        penalty[-1] = 0.  # Intercept is free.
        loss = gap @ gap / count + .001*(penalty @ penalty)
        gradient = -2./count * (features.T @ (labels*gap)) + .002*penalty
        return float(loss), gradient

    fit = minimize(objective, np.zeros(features.shape[1]), method="L-BFGS-B", jac=True,
                   options={"maxiter": 1200, "ftol": 1e-13, "gtol": 1e-8})
    if not fit.success or not np.isfinite(fit.x).all():
        raise RuntimeError(f"Patch SVM training failed: {fit.message}")
    record = dict(schema=1, model="linear patch SVM", train_seed=seed, train_count=count,
                  opencv=cv2.__version__, numpy=np.__version__, scipy=scipy.__version__,
                  weights=fit.x[:-1].tolist(), bias=float(fit.x[-1]))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _candidates(frame: np.ndarray, pivot: tuple[float, float], radii=RADII) -> np.ndarray:
    """Difference-of-Gaussians extrema propose locations; the SVM decides bob likeness."""
    h, w = frame.shape[:2]
    result = []
    for radius in radii:
        ratio = 4/radius
        sw, sh = round(w*ratio), round(h*ratio)
        if min(sw, sh) < 16:
            continue
        image = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
        inner = cv2.GaussianBlur(image, (0, 0), 2)
        outer = cv2.GaussianBlur(image, (0, 0), 5)
        difference = cv2.absdiff(inner, outer)
        strength = np.maximum(np.maximum(difference[..., 0], difference[..., 1]), difference[..., 2])
        peaks = (strength == cv2.dilate(strength, np.ones((7, 7), np.uint8))) & (strength > 6)
        y, x = np.nonzero(peaks)
        if not len(x):
            continue
        interior = (x > 0) & (y > 0) & (x < sw-1) & (y < sh-1)
        x, y = x[interior], y[interior]
        # A quadratic fit to each peak removes coarse-grid phase bias before the
        # SVM compares distant objects, including physically identical distractors.
        peak = strength[y, x]
        def peak_offset(before: np.ndarray, after: np.ndarray) -> np.ndarray:
            curvature = 2*peak-before-after
            return np.clip((after-before)/(2*np.maximum(curvature, 1e-6)), -.5, .5)
        dx = peak_offset(strength[y, x-1], strength[y, x+1])
        dy = peak_offset(strength[y-1, x], strength[y+1, x])
        x_full = (x + dx + .5)*w/sw - .5
        y_full = (y + dy + .5)*h/sh - .5
        keep = ((np.hypot(x_full-pivot[0], y_full-pivot[1]) > 1.9*radius)
                & (x_full > radius) & (x_full < w-radius)
                & (y_full > radius) & (y_full < h-radius))
        ids = np.flatnonzero(keep)
        best = ids[np.argsort(strength[y[ids], x[ids]], kind="stable")[-16:]]
        result.extend((x_full[j], y_full[j], radius) for j in best)
    return np.asarray(result, np.float32).reshape(-1, 3)


def _patches(frame: np.ndarray, proposals: np.ndarray) -> np.ndarray:
    x, y, r = proposals.T[:, :, None, None]
    xx = (x + r*GX).reshape(-1, 17)
    yy = (y + r*GY).reshape(-1, 17)
    return cv2.remap(frame, xx, yy, cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REPLICATE).reshape(-1, 17, 17, 3)


def _refine(frame: np.ndarray, center: np.ndarray) -> tuple[float, float]:
    x, y, radius = center
    h, w = frame.shape[:2]
    x0, y0 = max(0, int(x-1.65*radius)), max(0, int(y-1.65*radius))
    x1, y1 = min(w, int(x+1.65*radius)+1), min(h, int(y+1.65*radius)+1)
    xx, yy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
    distance = np.hypot(xx-x, yy-y)/radius
    colors = frame[y0:y1, x0:x1].astype(np.float32)
    background = np.median(colors[distance >= 1.4], axis=0)
    direction = np.median(colors[distance <= .5], axis=0)-background
    contrast = (colors-background) @ direction / max(1., float(direction @ direction))
    weights = np.clip((contrast-.18)/.64, 0., 1.)*(distance <= 1.28)
    total = weights.sum()
    if total <= 0:
        return float(x), float(y)
    return float((weights*xx).sum()/total), float((weights*yy).sum()/total)


class StationaryScene:
    """Past views of a fixed scene at the start and a different bob position."""

    def __init__(self):
        self.first: np.ndarray | None = None
        self.other: np.ndarray | None = None
        self.origin: tuple[float, float] | None = None
        self.farthest = 0.
        self.frames = 0

    def begin(self, frame: np.ndarray) -> None:
        self.frames += 1
        if self.first is None:
            self.first = frame.copy()

    def changed(self, patches: np.ndarray, positions: np.ndarray) -> np.ndarray:
        changed = np.zeros(len(positions), dtype=bool)
        for reference in (self.first, self.other):
            if reference is None:
                continue
            delta = patches.astype(np.int16) - _patches(reference, positions).astype(np.int16)
            # Subtract the surrounding color change to tolerate global brightness offsets.
            exterior = DISTANCE > 1.48
            offset = np.median(delta[:, exterior], axis=1)
            residual = np.abs(delta - offset[:, None, None]).max(axis=3)
            signal = np.percentile(residual[:, DISTANCE <= 1.23], 90, axis=1)
            noise = np.percentile(residual[:, exterior], 90, axis=1)
            changed |= signal > np.maximum(8., 2*noise)
        return changed

    def remember(self, frame: np.ndarray, center: tuple[float, float]) -> None:
        if self.origin is None:
            self.origin = center
        distance = float(np.hypot(center[0]-self.origin[0], center[1]-self.origin[1]))
        if distance > self.farthest + 1.:
            self.farthest = distance
            self.other = frame.copy()


class BobDetector:
    def __init__(self, model_path: Path = MODEL_PATH, *, options: TrackingOptions | None = None):
        record = json.loads(model_path.read_text(encoding="utf-8"))
        self.weights = np.asarray(record["weights"], dtype=np.float32)
        self.bias = float(record["bias"])
        if (record["schema"] != 1 or self.weights.shape != (23,)
                or not np.isfinite(self.weights).all() or not np.isfinite(self.bias)):
            raise ValueError(f"Invalid bob SVM artifact: {model_path}")
        self.previous: tuple[float, float] | None = None
        self.scene = StationaryScene()
        self.options = options
        self.velocity: np.ndarray | None = None
        self.last_time: float | None = None
        self.contrasts: deque[np.ndarray] = deque(maxlen=9)
        self.radius = None
        self.local_searches = self.full_searches = self.recoveries = 0

    def _local(self, frame, pivot, time_s):
        """Search around an image-space prediction. Every proposed patch is scored on the full image."""
        dt = time_s - self.last_time
        cx, cy = np.asarray(self.previous) + self.velocity * dt
        radius = self.radius
        half = max(48, int(4 * radius))
        h, w = frame.shape[:2]
        x0, x1 = max(0, round(cx)-half), min(w, round(cx)+half)
        y0, y1 = max(0, round(cy)-half), min(h, round(cy)+half)
        if x1-x0 < half or y1-y0 < half:
            return None
        scales = tuple(r for r in RADII if .61 * radius <= r <= 1.56 * radius)
        proposals = _candidates(frame[y0:y1, x0:x1], (pivot[0]-x0, pivot[1]-y0), scales)
        if not len(proposals):
            return None
        proposals[:, 0] += x0
        proposals[:, 1] += y0
        # Reject peaks near the crop boundary where truncated support can shift a maximum.
        inner = np.maximum(abs(proposals[:, 0]-cx), abs(proposals[:, 1]-cy)) < half*.55
        if not inner.any():
            return None
        return self._select(frame, proposals[inner], time_s, local=True)

    def _score(self, features):
        return features @ self.weights + self.bias

    def detect(self, frame: np.ndarray, pivot: tuple[float, float], time_s: float | None = None) -> Detection:
        self.scene.begin(frame)
        if (self.options and self.options.hybrid_search and self.options.temporal_ranking
                and frame.shape[0] * frame.shape[1] >= 100_000
                and self.scene.frames > 3 and self.scene.frames % 24 != 0
                and self.previous is not None and self.velocity is not None
                and time_s is not None and 0 < time_s-self.last_time <= .10):
            self.local_searches += 1
            previous = self.previous
            local = self._local(frame, pivot, time_s)
            if local is not None and local.status == "ok":
                return local
            # Recheck the very same frame with the original global detector and history.
            self.previous = previous
            self.recoveries += 1
        self.full_searches += 1
        proposals = _candidates(frame, pivot)
        if self.options and self.scene.frames > 1:
            extra = motion_proposals(frame, self.scene.first, pivot)
            proposals = np.vstack((proposals.reshape(-1, 3), extra))
        return self._select(frame, proposals, time_s, local=False)

    def _select(self, frame, proposals, time_s, *, local):
        if not len(proposals):
            self.previous = None
            return Detection(None, None, 0., "missing")
        patches = _patches(frame, proposals)
        margins = self._score(_patch_features(patches))
        allowed = margins > 0
        contrast = None
        if self.options and self.options.quality_filter:
            core = np.median(patches[:, 6:11:2, 6:11:2], axis=(1, 2))
            outer = np.median(patches[:, ::8, ::8][:, (0, 0, 0, 1, 1, 2, 2, 2),
                                                        (0, 1, 2, 0, 2, 0, 1, 2)], axis=1)
            contrast = core-outer
            if len(self.contrasts) >= 4:
                reference = np.median(self.contrasts, axis=0)
                reference_norm = np.linalg.norm(reference)
                strength = np.linalg.norm(contrast, axis=1)
                if reference_norm >= 20:
                    consistent = (contrast @ reference > .55*strength*reference_norm)
                    consistent &= (strength >= .45*reference_norm) & (strength <= 2.25*reference_norm)
                    if allowed.any() and not (allowed & consistent).any():
                        self.previous = None
                        return Detection(None, None, 0., "appearance_mismatch")
                    allowed &= consistent
        if self.scene.frames > 1 and allowed.any() and (not self.options or self.options.background_rejection):
            moving = self.scene.changed(patches[allowed], proposals[allowed])
            if moving.any():
                allowed[allowed] = moving
            elif self.scene.frames > 3 or self.previous is None:
                self.previous = None
                return Detection(None, None, 0., "unconfirmed_motion")
        rank = margins.copy()
        if self.previous is not None and (not self.options or self.options.temporal_ranking):
            center = self.previous
            if self.options and self.velocity is not None and self.last_time is not None and time_s is not None:
                step = min(.10, max(0., time_s-self.last_time))
                center = np.asarray(center) + self.velocity*step
            distance = np.linalg.norm(proposals[:, :2]-center, axis=1)
            rank -= np.minimum(distance / max(8., .12*min(frame.shape[:2])), 3.)
        # A negative margin is always rejected regardless of temporal proximity.
        rank[~allowed] = -np.inf
        idx = int(rank.argmax())
        if not np.isfinite(rank[idx]):
            self.previous = None
            return Detection(None, None, 0., "unreliable")
        separation = np.linalg.norm(proposals[:, :2] - proposals[idx, :2], axis=1)
        rival = rank[separation > 2*proposals[idx, 2]].max(initial=-np.inf)
        if rank[idx] - rival < .25:
            self.previous = None
            return Detection(None, None, 0., "ambiguous")
        if local and margins[idx] < .25:
            return None
        pos = _refine(frame, proposals[idx])
        self.radius = float(proposals[idx, 2])
        if contrast is not None and self.scene.frames > 3:
            self.contrasts.append(contrast[idx])
        if self.options:
            self.velocity = None if (self.previous is None or self.last_time is None or time_s is None
                                     or not 0 < time_s-self.last_time <= .15) else (
                np.asarray(pos)-self.previous)/(time_s-self.last_time)
            self.last_time = time_s
        self.previous = pos
        self.scene.remember(frame, pos)
        margin = float(margins[idx])
        return Detection(*pos, margin/(1+margin), "ok")


class ClassicalDetector:
    """Conventional grayscale Otsu segmentation, both polarities, circular contours."""

    def detect(self, frame: np.ndarray, pivot: tuple[float, float]) -> Detection:
        mono = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        _, binary = cv2.threshold(mono, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        best = Detection(None, None, 0., "missing")
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        for mask in (binary, cv2.bitwise_not(binary)):
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                area, perimeter = cv2.contourArea(contour), cv2.arcLength(contour, True)
                if not 20 <= area <= np.pi*30**2 or perimeter <= 0:
                    continue
                circularity = min(1., 4*np.pi*area/perimeter**2)
                if circularity < max(.55, best.quality):
                    continue
                m = cv2.moments(contour)
                x, y = m["m10"]/m["m00"], m["m01"]/m["m00"]
                if np.hypot(x-pivot[0], y-pivot[1]) > 1.9*np.sqrt(area/np.pi):
                    best = Detection(x, y, float(circularity), "ok")
        return best


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train PHYSIQ's local bob patch SVM.")
    parser.add_argument("--output", type=Path, default=MODEL_PATH)
    parser.add_argument("--seed", type=int, default=47011)
    parser.add_argument("--count", type=int, default=4800)
    args = parser.parse_args()
    train_model(args.output, args.seed, args.count)
