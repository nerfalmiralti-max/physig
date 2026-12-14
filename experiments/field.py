"""Prepare unmarked frames, then score blinded references after a PHYSIQ recording run."""

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import mean, median

import cv2

from physiq.io import artifact_stage, write_csv, write_json
from physiq.reporting import digest
from physiq.vision import MAX_DURATION_S, MAX_FILE_BYTES, MAX_FRAMES, MAX_SOURCE_PIXELS, VideoClock


def prepare(video: Path, frames: list[str], out: Path) -> None:
    """Decode in order, without loading a model, calibration, overlay or predictions."""
    selected = set()
    for item in frames:
        first, _, last = item.partition("-")
        start, stop = int(first), int(last or first)
        if not 0 <= start <= stop < MAX_FRAMES:
            raise ValueError("Use zero-based frame numbers or inclusive ranges within the frame budget.")
        selected.update(range(start, stop + 1))
    if not selected or video.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Select at least one frame from a local recording within the file budget.")

    with artifact_stage(out, directory=True) as stage:
        cap = cv2.VideoCapture(str(video))
        size, count = None, 0
        times, sources, hashes = [], [], []
        try:
            if not cap.isOpened():
                raise ValueError("Could not open the blind source.")
            clock = VideoClock(cap.get(cv2.CAP_PROP_FPS))
            pts = cap.getBackendName() == "FFMPEG" and hasattr(cv2, "CAP_PROP_PTS")
            while True:
                ok, image = cap.read()
                if not ok:
                    break
                h, w = image.shape[:2]
                if w*h > MAX_SOURCE_PIXELS or count >= MAX_FRAMES or (size and size != (w, h)):
                    raise ValueError("Video exceeds the frame budget or changes size.")
                size = w, h
                time_s, source = clock.advance(cap.get(cv2.CAP_PROP_POS_MSEC),
                                               cap.get(cv2.CAP_PROP_PTS) if pts else None)
                if time_s > MAX_DURATION_S + 1e-6:
                    raise ValueError("Video exceeds the engine time budget.")
                if count in selected:
                    ok, data = cv2.imencode(".png", image)
                    if not ok:
                        raise ValueError("Cannot save a reference frame.")
                    path = stage / f"{count:04}.png"
                    path.write_bytes(bytes(data))
                    hashes.append(digest(path))
                    times.append(time_s)
                    sources.append(source)
                count += 1
        finally:
            cap.release()
        if max(selected) >= count:
            raise ValueError(f"Requested frame outside the {count} decoded frames.")
        write_csv(stage / "marks.csv", (dict(annotator="", frame_index=i, visible="", x_px="", y_px="",
                                             pivot_x_px="", pivot_y_px="", event="") for i in sorted(selected)))
        write_json(stage / "packet.json", dict(sha256=digest(video), width=w, height=h,
                                               decoded_frame_count=count, frames=sorted(selected),
                                               times_s=times, time_sources=sources, png_sha256=hashes))


def period_metrics(rows: list[dict], reference_s: float | None) -> dict:
    """Compare the conditional simulation with a separately timed period."""
    if reference_s is not None and (not math.isfinite(reference_s) or reference_s <= 0):
        raise ValueError("Reference period must be finite and positive.")
    steps = [b["time_s"] - a["time_s"] for a, b in zip(rows, rows[1:])]
    crossings = []
    if (steps and min(steps) > 0 and max(steps) <= 3*median(steps)
            and all(r["simulation_rad"] is not None for r in rows)):
        for a, b, dt in zip(rows, rows[1:], steps):
            x, y = a["simulation_rad"], b["simulation_rad"]
            if x <= 0 < y:
                crossings.append(a["time_s"] - x*dt/(y-x))
    periods = [b-a for a, b in zip(crossings, crossings[1:])]
    estimate = median(periods) if periods else None
    error = estimate-reference_s if estimate is not None and reference_s is not None else None
    return dict(estimate_s=estimate, cycles=len(periods), reference_s=reference_s, error_s=error)


def observer_metrics(rows: list[dict], marks: dict, tolerance_px: float, *, vertical_rad: float = 0) -> dict:
    """Only explicitly labeled frames contribute. A wrong center is both a false alarm and a miss."""
    if not math.isfinite(tolerance_px) or tolerance_px <= 0:
        raise ValueError("Localization tolerance must be finite and positive.")
    distances, angles, future, recovery = [], [], [], []
    visible = hidden_accepts = localized = 0
    start = None
    for i, mark in sorted(marks.items()):
        row = rows[i]
        if start is not None and (i-1 not in marks or mark is None):
            start = None  # the last unresolved episode remains censored
        if mark is None:
            hidden_accepts += int(row["theta_rad"] is not None)
            continue
        if i-1 in marks and marks[i-1] is None:
            start = row["time_s"]
            recovery.append(None)
        visible += 1
        x, y, px, py = mark
        if (x, y) == (px, py):
            raise ValueError("The reference pivot and center must be distinct.")
        ref = math.atan2(x-px, y-py) - vertical_rad
        if row["theta_rad"] is not None:
            error = math.dist((x, y), (row["x_px"], row["y_px"]))
            distances.append(error)
            angles.append(math.remainder(row["theta_rad"] - ref, math.tau))
            if error <= tolerance_px:
                localized += 1
                if start is not None:
                    recovery[-1] = row["time_s"] - start
                    start = None
        if row["segment"] == "future" and row["simulation_rad"] is not None:
            future.append(math.remainder(row["simulation_rad"] - ref, math.tau))

    accepted = len(distances)
    result = dict(visible=visible, hidden=len(marks)-visible, accepted_hidden=hidden_accepts,
                  accepted_visible=accepted, missed_visible=visible-accepted,
                  visible_coverage=accepted/visible if visible else None, localized=localized,
                  false_positive=accepted-localized+hidden_accepts, false_negative=visible-localized,
                  mean_position_error_px=mean(distances) if distances else None, recovery_delay_s=recovery)
    for name, errors in (("angle", angles), ("future", future)):
        result[name+"_count"] = len(errors)
        result[name+"_rmse_rad"] = math.sqrt(mean(v*v for v in errors)) if errors else None
        result[name+"_mae_rad"] = mean(map(abs, errors)) if errors else None
    return result


def score(folder: Path, packet: Path, tolerance_px: float, period_s: float | None) -> dict:
    report = json.loads((folder / "report.json").read_text(encoding="utf8"))
    source = report["input"]
    manifest = json.loads((packet / "packet.json").read_text(encoding="utf8"))
    labels, trajectory = packet / "marks.csv", folder / "trajectory.csv"
    if any(manifest[k] != source[k] for k in ("sha256", "width", "height", "decoded_frame_count")):
        raise ValueError("Reference packet and recording differ.")
    if digest(trajectory) != report["artifact_sha256"]["trajectory.csv"]:
        raise ValueError("The trajectory differs from the report.")
    # The recording CLI has already checked frame bounds, visibility, unique labels and image coordinates.
    if digest(labels) != report.get("annotations", {}).get("sha256"):
        raise ValueError("Run recording with the same annotation CSV before scoring.")
    with trajectory.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for i, row in enumerate(rows):
        if int(row["frame_index"]) != i:
            raise ValueError("Frame numbering changed.")
        for key in ("x_px", "y_px", "theta_rad", "time_s", "simulation_rad"):
            row[key] = float(row[key]) if row[key] else None
    groups = defaultdict(dict)
    with labels.open(encoding="utf-8-sig", newline="") as stream:
        for label in csv.DictReader(stream):
            point = None
            if label["visible"].strip().lower() == "true":
                if not (label.get("pivot_x_px") and label.get("pivot_y_px")):
                    raise ValueError("Every visible label needs an independent reference pivot.")
                point = tuple(float(label[k]) for k in ("x_px", "y_px", "pivot_x_px", "pivot_y_px"))
            groups[label["annotator"].strip()][int(label["frame_index"])] = point
    if any(sorted(marks) != manifest["frames"] for marks in groups.values()):
        raise ValueError("Each annotator must complete the preselected frame set.")
    return {**{key: source["trial"][key] for key in ("session_id", "trial_id", "source_kind", "split")},
            "sha256": source["sha256"], "method": source["method"], "model_sha256": source["model_sha256"],
            "report_sha256": digest(folder / "report.json"), "annotation_sha256": digest(labels),
            "tolerance_px": tolerance_px, "decision": report["scientific_decision"],
            "runtime_s": report["runtime_s"], "period": period_metrics(rows, period_s),
            "per_annotator": {who: observer_metrics(rows, marks, tolerance_px) for who, marks in groups.items()}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("video", type=Path)
    prep.add_argument("--frames", nargs="+", required=True, help="Frame numbers or ranges, e.g. 0 4 31-55")
    evaluate = commands.add_parser("score")
    evaluate.add_argument("report_folder", type=Path)
    evaluate.add_argument("--packet", required=True, type=Path)
    evaluate.add_argument("--tolerance-px", type=float, required=True)
    evaluate.add_argument("--period-s", type=float, help="Independent reference period in seconds")
    for cmd in (prep, evaluate):
        cmd.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(args.video, args.frames, args.out)
        else:
            result = score(args.report_folder, args.packet, args.tolerance_px, args.period_s)
            with artifact_stage(args.out, directory=False) as path:
                write_json(path, result)
    except (ValueError, OSError, csv.Error, cv2.error, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
