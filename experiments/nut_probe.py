"""Paired synthetic hollow-bob evaluation. Freeze code and weights before locked generation."""

import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

import cv2
import numpy as np

from experiments.tracking_shift_probe import FPS, PIVOT, SIZE, TOLERANCE, diagnose, render
from experiments.vision_v02 import measurement_rows, metrics
from physiq.io import artifact_stage, write_csv, write_json
from physiq.nut import NUT_MODEL_PATH
from physiq.reporting import digest, environment
from physiq.tracker import MODEL_PATH
from physiq.vision import track_video

ARMS = ("learned", "nut", "classical")
REPLAY = ("metal_nut_proxy", "hollow_hex")
PROFILES = ("rotating", "dark_tilt", "blur", "small", "weak", "occlusion", "distractor")
SEEDS = {"development": 402400, "locked": 908500}
SOURCES = [Path(p) for p in ("experiments/nut_probe.py", "experiments/nut_train.py",
                             "experiments/tracking_shift_probe.py", "experiments/vision_v02.py",
                             "physiq/tracker.py", "physiq/vision.py", "physiq/scene_quality.py",
                             "physiq/nut.py")] + [MODEL_PATH, NUT_MODEL_PATH]


def protocol() -> dict:
    return dict(version="nut-v1", source_sha256={p.name: digest(p) for p in SOURCES},
                methods=list(ARMS), profiles=list(PROFILES), seeds=SEEDS, tolerance_px=TOLERANCE)


def draw_nut(wall: np.ndarray, xy: tuple[int, int], radius: int, rotation: float,
             tilt: float, levels: np.ndarray, string: bool) -> np.ndarray:
    """Polygonal proxy. Foreshorten the bob face independently of the center trajectory."""
    frame = wall.copy()
    if string:
        cv2.line(frame, PIVOT, xy, (126, 126, 126), 1, cv2.LINE_AA)
    angles = rotation + np.arange(6)*np.pi/3
    offsets = radius*np.column_stack([tilt*np.cos(angles), np.sin(angles)])
    points = np.int32(np.rint(xy + offsets))
    for j in range(6):
        triangle = np.int32([xy, points[j-1], points[j]])
        cv2.fillConvexPoly(frame, triangle, (int(levels[j]),)*3, cv2.LINE_AA)
    mask = np.zeros(wall.shape[:2], np.uint8)
    cv2.ellipse(mask, xy, (round(.49*radius*tilt), round(.49*radius)), 0., 0., 360., 1, -1)
    frame[mask > 0] = wall[mask > 0]
    return frame


def generate(path: Path, profile: str, seed: int) -> list[dict]:
    """Render 81 MJPEG frames. The detector has no access to these parameters or labels."""
    rng = np.random.default_rng(seed)
    width, height = SIZE
    dark = profile == "dark_tilt"
    level = 42 if dark else 202
    gradient = np.linspace(-20, 20, width)[None, :, None]
    wall = np.uint8(level + gradient + rng.normal(0, 2, (height, width, 3)))
    for x, y in rng.integers([0, 0], SIZE, (70, 2)):
        cv2.rectangle(wall, (x, y), (x+3, y+3), (level ^ 64,)*3, -1)
    radius = 4 if profile == "small" else int(rng.integers(9, 14))
    phase = rng.uniform(-np.pi, np.pi)
    amplitude = rng.uniform(.48, .82)
    colors = rng.uniform(30, 235, 6)
    colors[:2] = [20, 253]
    if profile == "distractor":
        wall = draw_nut(wall, (46, 58), radius, phase, 1., colors, False)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, SIZE)
    if not writer.isOpened():
        raise RuntimeError("MJPEG encoder unavailable.")
    truth = []
    offsets = np.linspace(-.021, .021, 7) if profile == "blur" else np.zeros(1)
    try:
        for i in range(81):
            t = i/FPS
            theta = amplitude*np.cos(3*(t+offsets)+phase)
            centers = PIVOT + 100*np.column_stack([np.sin(theta), np.cos(theta)])
            x, y = centers[len(offsets)//2]
            rotation = phase + 1.75*t
            tilt = .8 + .2*np.cos(3*t) if dark else 1.
            levels = np.clip(colors + 45*np.sin(2*rotation+np.arange(6)), 0, 255)
            if profile == "weak":
                levels = level + (x/width-.5)*40 + (levels-128)/12
            samples = [draw_nut(wall, tuple(np.rint(pos).astype(int)), radius, rotation,
                                tilt, levels, profile != "small") for pos in centers]
            frame = np.uint8(np.rint(np.mean(samples, axis=0))) if len(samples) > 1 else samples[0]
            visibility = "visible"
            if profile == "occlusion" and 28 <= i < 42:
                if i < 33:
                    frame[:, round(x):round(x)+4] = 140
                    visibility = "partial"
                else:
                    frame[65:] = 140
                    visibility = "hidden"
            writer.write(frame)
            truth.append(dict(frame_index=i, recorded_time_s=t, x_truth_px=x, y_truth_px=y,
                              theta_truth_rad=theta[len(offsets)//2], visibility=visibility,
                              camera_moved=False))
    finally:
        writer.release()
    return truth


def run(split: str, output: Path, freeze: Path | None) -> None:
    spec = protocol()
    if split == "freeze":
        with artifact_stage(output, directory=False) as dest:
            write_json(dest, spec)
        return
    if split == "locked" and (freeze is None or json.loads(freeze.read_text(encoding="utf-8")) != spec):
        raise ValueError("A matching, pre-existing nut protocol freeze is required.")
    cv2.setNumThreads(1)
    cases = [*REPLAY, *PROFILES] if split == "development" else PROFILES
    scores, clips, misses, states = [], {}, {}, {}
    pooled = {method: [] for method in ARMS}
    with TemporaryDirectory() as tmp:
        for case in cases:
            path = Path(tmp) / f"{case}.avi"
            seed = None if case in REPLAY else SEEDS[split] + PROFILES.index(case)
            if seed is None:
                truth, radius, _ = render(path, case)
            else:
                truth = generate(path, case, seed)
            clips[case] = digest(path)
            states[case] = {}
            for method in ARMS:
                start, cpu = perf_counter(), process_time()
                meta, rows = track_video(path, PIVOT, method=method, reliability=True, max_width=480)
                elapsed, cpu_s = perf_counter()-start, process_time()-cpu
                expected = {"learned": digest(MODEL_PATH), "nut": digest(NUT_MODEL_PATH), "classical": None}
                if meta["model_sha256"] != expected[method] or digest(path) != clips[case]:
                    raise ValueError("Mismatched model or input bytes.")
                records = measurement_rows(rows, truth, TOLERANCE)
                pooled[method].extend(records)
                errors = [r["theta_rad"] - label["theta_truth_rad"]
                          for r, label in zip(rows, truth, strict=True)
                          if r["theta_rad"] is not None and label["visibility"] != "hidden"]
                recovery = None
                if case == "occlusion":
                    recovery = next((i for i, r in enumerate(records[42:]) if r["localized"]), None)
                states[case][method] = dict(Counter(row["status"] for row in rows))
                if method == "learned" and case in REPLAY:
                    misses[case] = diagnose(path, PIVOT, radius, truth, rows, records)
                score = metrics(records)
                scores.append(dict(case=case, seed=seed, method=method, **score,
                                   angle_rmse_rad=float(np.sqrt(np.mean(np.square(errors)))) if errors else None,
                                   recovery_frames=recovery, wall_s=elapsed, cpu_s=cpu_s))
                print(case, method, score["stable_correct"], "/", score["visible"], flush=True)
    if spec != protocol():
        raise ValueError("The protocol changed during this run.")
    with artifact_stage(output, directory=True) as stage:
        write_csv(stage/"scores.csv", scores)
        write_json(stage/"summary.json", dict(
            scope="Synthetic repeated frames. No camera recordings. Accepted visible frames for angle RMSE.",
            split=split, protocol=spec, freeze_sha256=digest(freeze) if split == "locked" else None,
            environment=environment(), clip_sha256=clips, statuses=states, original_misses=misses,
            methods={name: metrics(rows) for name, rows in pooled.items()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["development", "freeze", "locked"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    run(args.split, args.out, args.freeze)
