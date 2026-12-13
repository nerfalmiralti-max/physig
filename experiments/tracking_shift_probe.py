"""Paired exploratory synthetic tracking probes. Run from the repository root with --out DIR."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from scipy.integrate import solve_ivp

from experiments.vision_v02 import measurement_rows, metrics
from physiq.analysis import analyze_rows
from physiq.io import artifact_stage, write_csv, write_json
from physiq.reporting import digest, environment, future_errors
from physiq.scene_quality import motion_proposals
from physiq.tracker import BobDetector, MODEL_PATH, _candidates, _patch_features, _patches
from physiq.vision import track_video

SIZE = (224, 164)
PIVOT = (112, 20)
LENGTH = 100
FPS = 20
FRAMES = 101
TOLERANCE = 4  # Same native-pixel criterion as the v0.2 tracking protocol.
CASES = (
    "dark_disk", "bright_on_dark", "weak_contrast", "plain_wall", "clutter", "uneven_light",
    "motion_blur", "partial", "hidden", "camera_step", "camera_step_plain", "small_angle",
    "large_angle", "tiny_disk", "large_disk", "solid_hex", "hollow_hex", "metal_nut_proxy",
    "pivot_offset", "foreshortened",
)


def background(case: str) -> np.ndarray:
    width, height = SIZE
    level = 48 if case == "bright_on_dark" else 196
    wall = np.full((height, width, 3), level, np.uint8)
    if case not in ("plain_wall", "camera_step_plain"):
        rng = np.random.default_rng(92133)
        for x, y in rng.integers([0, 0], SIZE, size=(120, 2)):
            cv2.rectangle(wall, (x, y), (x+3, y+3), (level ^ 64,) * 3, -1)
    if case == "clutter":
        for point in [(23, 50), (80, 105), (156, 120), (198, 80)]:
            cv2.circle(wall, point, 9, (37,) * 3, -1, cv2.LINE_AA)
    return wall


def draw(wall: np.ndarray, center: tuple[int, int], case: str, radius: int) -> np.ndarray:
    frame = wall.copy()
    cv2.line(frame, PIVOT, center, (135,) * 3, 1, cv2.LINE_AA)
    cv2.circle(frame, PIVOT, 3, (110,) * 3, -1, cv2.LINE_AA)
    if case in ("solid_hex", "hollow_hex", "metal_nut_proxy"):
        angles = np.arange(6) * (np.pi / 3)
        vertices = np.int32(np.rint(center + radius * np.column_stack((np.cos(angles), np.sin(angles)))))
        cv2.fillConvexPoly(frame, vertices, (37,) * 3, cv2.LINE_AA)
        if case == "metal_nut_proxy":
            # Six fixed facet intensities approximate reflections, without simulating material optics.
            for i, value in enumerate((70, 108, 55, 190, 246, 100)):
                triangle = np.int32([center, vertices[i-1], vertices[i]])
                cv2.fillConvexPoly(frame, triangle, (value,) * 3, cv2.LINE_AA)
        if case != "solid_hex":
            x, y = center
            yy, xx = np.mgrid[:SIZE[1], :SIZE[0]]
            hole = (xx-x)**2 + (yy-y)**2 <= 5**2
            frame[hole] = wall[hole]
    else:
        level = {"bright_on_dark": 238, "weak_contrast": 189}.get(case, 37)
        cv2.circle(frame, center, radius, (level,) * 3, -1, cv2.LINE_AA)
    return frame


def render(path: Path, case: str) -> tuple[list[dict], int, tuple[int, int]]:
    """Independent ideal pendulum, released from rest. Integrate blur symmetrically about exposure time."""
    amplitude = {"small_angle": .06, "large_angle": 1.32}.get(case, .77)
    radius = {"tiny_disk": 2, "large_disk": 23}.get(case, 10)
    pivot = (130, 20) if case == "pivot_offset" else PIVOT
    times = np.arange(FRAMES) / FPS
    trajectory = solve_ivp(lambda t, q: (q[1], -9*np.sin(q[0])), (0., times[-1]+.025),
                           [amplitude, 0.], method="DOP853", dense_output=True, rtol=1e-11, atol=1e-12)
    if not trajectory.success:
        raise RuntimeError(trajectory.message)
    offsets = np.linspace(-.024, .024, 9) if case == "motion_blur" else np.array([0.])
    wall = background(case)
    truth = []
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, SIZE)
    if not writer.isOpened():
        raise RuntimeError("The MJPEG encoder is unavailable.")
    try:
        for i, t in enumerate(times):
            theta = trajectory.sol(np.abs(t + offsets))[0]
            sx = .72 if case == "foreshortened" else 1.
            xy = PIVOT + LENGTH * np.column_stack((sx*np.sin(theta), np.cos(theta)))
            samples = [draw(wall, tuple(np.rint(pos).astype(int)), case, radius) for pos in xy]
            frame = samples[0] if len(samples) == 1 else np.uint8(np.rint(np.mean(samples, axis=0)))
            middle = len(samples)//2
            x, y = xy[middle]
            visibility = "visible"
            if case == "partial":
                # A narrow stationary foreground strip cannot fully hide the disk.
                frame[:, 107:117] = 154
                if 107-radius <= round(x) <= 116+radius:
                    visibility = "partial"
            if case == "hidden" and 41 <= i < 56:
                frame[68:] = 154
                visibility = "hidden"
            if case == "uneven_light":
                gain = np.linspace(.22, 1.18, SIZE[0])[None, :, None]
                frame = np.uint8(np.clip(frame*gain, 0, 255))
            moved = case in ("camera_step", "camera_step_plain") and 30 <= i < 65
            if moved:
                frame = cv2.warpAffine(frame, np.float32([[1, 0, 7], [0, 1, -3]]), SIZE,
                                       borderMode=cv2.BORDER_REPLICATE)
                x, y = x+7, y-3
            writer.write(frame)
            truth.append(dict(frame_index=i, recorded_time_s=t, camera_moved=moved,
                              x_truth_px=x, y_truth_px=y, theta_truth_rad=theta[middle], visibility=visibility))
    finally:
        writer.release()
    return truth, radius, pivot


def diagnose(path: Path, pivot: tuple[int, int], radius: int, truth: list[dict], rows: list[dict],
             records: list[dict]) -> dict:
    """Replay missed visible frames after fitting. Truth-centered patches never enter the tracker."""
    detector = BobDetector()
    counts = Counter()
    cap = cv2.VideoCapture(str(path))
    try:
        for i, (label, row, score) in enumerate(zip(truth, rows, records, strict=True)):
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError("Diagnostic replay lost a frame.")
            if i == 0:
                reference = frame
            if score["localized"] or not score["visible"] or score["camera_rejected"]:
                continue
            center = [label["x_truth_px"], label["y_truth_px"]]
            proposals = _candidates(frame, pivot)
            if i:
                proposals = np.vstack((proposals, motion_proposals(frame, reference, pivot)))
            near = proposals[np.linalg.norm(proposals[:, :2]-center, axis=1) <= TOLERANCE]
            patches = _patches(frame, np.vstack((near, np.float32([*center, radius]))))
            margins = _patch_features(patches) @ detector.weights + detector.bias
            counts["misses_replayed"] += 1
            counts["truth_patch_positive"] += int(margins[-1] > 0)
            if not len(near):
                counts["no_near_proposal"] += 1
            elif not (margins[:-1] > 0).any():
                counts["no_near_positive"] += 1
            else:
                counts["positive_but_missed"] += 1
                counts["downstream_" + row["status"]] += 1
    finally:
        cap.release()
    return dict(counts)


def probe(out: Path) -> None:
    cv2.setNumThreads(1)
    scores, diagnostics, clips = [], {}, {}
    sources = [Path(__file__), Path("experiments/vision_v02.py"), *sorted(Path("physiq").glob("*.py"))]
    with TemporaryDirectory() as tmp:
        for case in CASES:
            path = Path(tmp) / f"{case}.avi"
            truth, radius, pivot = render(path, case)
            clips[case] = digest(path)
            print(case, flush=True)
            for method in ("learned", "classical"):
                meta, rows = track_video(path, pivot, method=method, reliability=True, max_width=480)
                _, fit = analyze_rows(rows, meta)
                records = measurement_rows(rows, truth, TOLERANCE)
                values = metrics(records)
                errors = [r["theta_rad"] - label["theta_truth_rad"] for r, label in zip(rows, truth, strict=True)
                          if r["theta_rad"] is not None and label["visibility"] != "hidden"]
                future = future_errors([label["theta_truth_rad"] for label in truth],
                                       fit["prediction"], fit["split_indices"][1])
                scores.append(dict(case=case, method=method, **{k: values[k] for k in (
                    "stable_visible", "stable_correct", "accepted_visible", "false_positive",
                    "accepted_position_mean_px", "partial_visible", "partial_localized", "hidden",
                    "accepted_hidden", "moved", "moved_rejected", "incorrectly_camera_rejected")},
                    moved_accepted=sum(r["accepted"] and r["camera_moved"] for r in records),
                    angle_rmse_rad=float(np.sqrt(np.mean(np.square(errors)))) if errors else None,
                    geometry=fit["scientific_decision"]["geometry"], decision=fit["reliability"]["state"],
                    forecast=fit["forecast_model"], future_truth_rmse_rad=future["future_observed_rmse_rad"]))
                diagnostics.setdefault(case, {})[method] = meta["status_counts"]
                if method == "learned":
                    diagnostics[case]["camera"] = meta["camera_state_counts"]
                    diagnostics[case]["misses"] = diagnose(path, pivot, radius, truth, rows, records)
    summary = {}
    for method in ("learned", "classical"):
        group = [r for r in scores if r["method"] == method]
        summary[method] = {key: sum(r[key] for r in group) for key in (
            "stable_visible", "stable_correct", "partial_visible", "partial_localized",
            "hidden", "accepted_hidden", "moved", "moved_rejected", "moved_accepted")}
        summary[method]["decisions"] = dict(Counter(r["decision"] for r in group))
    with artifact_stage(out, directory=True) as stage:
        write_csv(stage/"scores.csv", scores)
        write_json(stage/"diagnostics.json", diagnostics)
        write_json(stage/"summary.json", dict(
            scope="Exploratory synthetic probes. One scene per condition, dependent frames. No real footage.",
            protocol="Both methods share reliability checks. Stable denominators exclude hidden and moved frames.",
            scoring="Angle RMSE uses accepted visible frames. Future truth RMSE includes every forecast timestamp.",
            diagnostics="Miss replay excludes hidden and camera-rejected frames. Only proposal centers within tolerance count.",
            dimensions=SIZE, frames_per_clip=FRAMES, fps=FPS, codec="MJPG", true_k_s_minus_2=9,
            tolerance_px=TOLERANCE, methods=summary, environment=environment(), model_sha256=digest(MODEL_PATH),
            source_sha256={p.name: digest(p) for p in sources}, clip_sha256=clips))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    probe(parser.parse_args().out)
