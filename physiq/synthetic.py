"""Independent synthetic reference trajectories and a separate video renderer."""

import math
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy.special import ellipj, ellipk

from .io import write_csv, write_json


PROFILES = ("linear_small", "ideal_small", "ideal_large", "damped", "strong_damping",
            "noisy", "irregular_missing", "outliers", "short", "forced")
VIDEO_PROFILES = ("light", "dark", "clutter", "occlusion")


@dataclass
class Scenario:
    times: np.ndarray
    truth: np.ndarray
    observed: np.ndarray
    settings: dict

    def rows(self):
        for t, actual, obs in zip(self.times, self.truth, self.observed, strict=True):
            yield {"time_s": float(t), "theta_rad": float(obs) if np.isfinite(obs) else None,
                   "theta_truth_rad": float(actual)}


def reference(model: str, times: np.ndarray, k: float, damping: float, amplitude: float) -> np.ndarray:
    """Release from rest. Dissipative cases use split friction/kick/drift steps."""
    elapsed = np.asarray(times, dtype=float) - times[0]
    if model == "linear":
        return amplitude * np.cos(np.sqrt(k) * elapsed)
    if model == "ideal":
        m = np.sin(amplitude / 2) ** 2
        sn = ellipj(ellipk(m) - np.sqrt(k) * elapsed, m)[0]
        return 2 * np.arcsin(np.sin(amplitude / 2) * sn)
    if model not in ("damped", "forced"):
        raise ValueError(f"Unknown reference model {model}")
    def acceleration(theta: float, t: float) -> float:
        drive = 5.0 * math.cos(1.65 * t) if model == "forced" else 0.
        return -k * math.sin(theta) + drive

    theta, velocity, t = amplitude, 0., 0.
    result = [theta]
    for dt in np.diff(elapsed):
        n = max(1, math.ceil(dt / .002))
        h = dt / n
        decay = math.exp(-damping * h / 2)
        for _ in range(n):
            velocity = velocity * decay + h / 2 * acceleration(theta, t)
            theta += h * velocity
            t += h
            velocity = (velocity + h / 2 * acceleration(theta, t)) * decay
        result.append(theta)
    return np.asarray(result)


def scenario(profile: str, seed: int) -> Scenario:
    if profile not in PROFILES:
        raise ValueError(f"Unknown trajectory profile {profile}")
    rng = np.random.default_rng(seed)
    k = rng.uniform(5.5, 17.)
    amplitude = rng.uniform(.75, 1.3)
    damping = rng.uniform(.10, .30)
    model = "damped"
    if profile in ("linear_small", "ideal_small", "ideal_large"):
        model = "linear" if profile == "linear_small" else "ideal"
        damping = 0.
    if profile.endswith("small"):
        amplitude = rng.uniform(.08, .20)
    if profile == "strong_damping":
        damping = rng.uniform(.45, .70)
    if profile == "forced":
        model = "forced"
    duration = .80 if profile == "short" else 12.
    rate = int(rng.integers(15, 24))
    times = np.arange(int(duration * rate) + 1) / rate
    if profile == "irregular_missing":
        times[1:] += rng.uniform(-.25, .25, size=len(times)-1) / rate
    truth = reference(model, times, k, damping, amplitude)
    sigma = .045 if profile == "noisy" else .006
    observed = truth + rng.normal(0., sigma, len(times))
    if profile == "irregular_missing":
        observed[rng.random(len(times)) < .20] = np.nan
    if profile == "outliers":
        ix = rng.choice(len(times), size=max(1, len(times)//18), replace=False)
        observed[ix] += rng.choice([-1, 1], size=len(ix)) * .65
    settings = {"source": "synthetic", "profile": profile, "seed": seed, "model": model,
                "k_s^-2": k, "damping_s^-1": damping, "theta0_rad": amplitude,
                "velocity0_rad_s": 0., "duration_s": duration, "nominal_hz": rate,
                "noise_sigma_rad": sigma, "reference": "analytic or split-step 2 ms maximum"}
    return Scenario(times, truth, observed, settings)


def render_video(path: Path, profile: str, seed: int) -> tuple[dict, list[dict]]:
    if profile not in VIDEO_PROFILES or path.suffix.lower() != ".avi":
        raise ValueError("Choose a documented video profile and an .avi output for MJPEG")
    rng = np.random.default_rng(seed)
    w, h, rate = 192, 144, 20
    times = np.arange(201) / rate
    k, amplitude = rng.uniform(7., 13.), rng.uniform(.75, 1.05)
    ideal = profile in ("light", "clutter")
    model, damping = ("ideal", 0.) if ideal else ("damped", .18)
    truth = reference(model, times, k, damping, amplitude)
    pivot = (w // 2, 19)
    length, radius = 89, int(rng.integers(6, 10))
    level = 42 if profile == "dark" else 205
    fg = (180, 208, 237) if profile == "dark" else (53, 65, 109)
    y, x = np.mgrid[:h, :w]
    base = level + 12 * x / w - 8 * y / h + rng.normal(0., 1.5, (h, w))
    background = np.repeat(base[:, :, None], 3, axis=2).astype(np.uint8)
    if profile in ("clutter", "occlusion"):
        for _ in range(12):
            a, b = rng.integers([0, 0], [w, h], (2, 2))
            shade = int(rng.integers(150, 199))
            cv2.line(background, tuple(map(int, a)), tuple(map(int, b)), (shade,) * 3, 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), rate, (w, h))
    if not writer.isOpened():
        raise ValueError(f"Cannot create MJPEG video at {path}")
    rows = []
    try:
        for i, (t, theta) in enumerate(zip(times, truth, strict=True)):
            px, py = pivot + length * np.array([np.sin(theta), np.cos(theta)])
            center = (int(round(px)), int(round(py)))
            frame = background.copy()
            cv2.line(frame, pivot, center, (135, 135, 135), 1, cv2.LINE_AA)
            cv2.circle(frame, pivot, 2, (120, 120, 120), -1, cv2.LINE_AA)
            cv2.circle(frame, center, radius, fg, -1, cv2.LINE_AA)
            visible = not (profile == "occlusion" and (53 <= i < 60 or 159 <= i < 169))
            if not visible:
                cx, cy = center
                frame[cy-12:cy+13, cx-12:cx+13] = background[cy-12:cy+13, cx-12:cx+13]
            writer.write(frame)
            rows.append({"frame": i, "time_s": float(t), "theta_truth_rad": float(theta),
                         "x_truth_px": float(px), "y_truth_px": float(py), "visible": visible})
    finally:
        writer.release()
    settings = {"source": "synthetic", "profile": profile, "seed": seed, "model": model,
                "k_s^-2": k, "damping_s^-1": damping, "theta0_rad": amplitude,
                "velocity0_rad_s": 0., "pivot_px": list(pivot), "length_px": length,
                "radius_px": radius, "width_px": w, "height_px": h, "fps": rate, "codec": "MJPG"}
    write_csv(path.with_suffix(".truth.csv"), rows)
    write_json(path.with_suffix(".json"), settings)
    return settings, rows
