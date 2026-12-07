"""Trial provenance, blinded reference marks and a frame-indexed tracking overlay."""

import csv
import json
import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from itertools import combinations
from pathlib import Path

import cv2
import numpy as np

from .reporting import digest


@dataclass(frozen=True)
class TrialMetadata:
    schema_version: int
    trial_id: str
    session_id: str
    source_kind: str
    split: str
    source_description: str
    calibration: dict

    @classmethod
    def load(cls, path: Path) -> "TrialMetadata":
        if path.stat().st_size > 65536:
            raise ValueError("Trial metadata must fit in 64 KiB.")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Use the fields in configs/trial-template.json.")
        for key in ("trial_id", "session_id", "source_description"):
            if not isinstance(data[key], str) or not data[key].strip():
                raise ValueError(f"Trial {key} must contain text.")
        if type(data["schema_version"]) is not int or data["schema_version"] != 1:
            raise ValueError("Unsupported trial metadata schema_version.")
        if data["source_kind"] not in ("physical_recording", "synthetic"):
            raise ValueError("Declare source_kind as physical_recording or synthetic.")
        if data["split"] not in ("development", "training", "validation", "locked_evaluation", "regression"):
            raise ValueError("Declare a documented dataset split.")
        if not isinstance(data["calibration"], dict):
            raise ValueError("Trial calibration must be a JSON object.")
        return cls(**data)

    def to_dict(self) -> dict:
        return asdict(self)


def _point(label: dict, x: str, y: str, width: int, height: int):
    if not label.get(x) and not label.get(y):
        return None
    try:
        px, py = float(label[x]), float(label[y])
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError(f"Supply both finite pixel coordinates {x} and {y}.") from exc
    if not (0 <= px < width and 0 <= py < height):
        raise ValueError("Annotation coordinates must lie inside the decoded source frame.")
    return px, py


def score_annotations(path: Path, rows: list[dict], fit: dict, metadata: dict) -> dict:
    """Score after fitting. Each assessor uses independently supplied coordinates."""
    if path.stat().st_size > 8 * 1024**2:
        raise ValueError("Annotation CSV exceeds 8 MiB.")
    marks = defaultdict(dict)
    references = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"annotator", "frame_index", "visible", "x_px", "y_px"}
        if not required.issubset(reader.fieldnames or ()) or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("Annotation CSV needs unique headers including annotator, frame_index, visible, x_px, y_px.")
        for label in reader:
            who = (label["annotator"] or "").strip()
            try:
                i = int(label["frame_index"])
            except (ValueError, TypeError) as exc:
                raise ValueError("Annotation frame_index must be an integer.") from exc
            if not who or not 0 <= i < len(rows) or (who in marks and i in marks[who]):
                raise ValueError("Each named annotator may label a decoded frame once.")
            visible = (label["visible"] or "").strip().lower()
            if visible not in ("true", "false"):
                raise ValueError("Use true/false for annotation visibility.")
            center = _point(label, "x_px", "y_px", metadata["width"], metadata["height"])
            if (visible == "true") != (center is not None):
                raise ValueError("Visible marks need a center; fully occluded marks have blank coordinates.")
            pivot = _point(label, "pivot_x_px", "pivot_y_px", metadata["width"], metadata["height"])
            marks[who][i] = center, pivot
            if center:
                references[i].append(center)
    if not marks:
        raise ValueError("No independent reference labels were supplied.")
    by_assessor = {}
    for who, labels in marks.items():
        distances, errors = [], []
        visible = hidden_accepts = 0
        for i, (center, pivot) in labels.items():
            row = rows[i]
            if center is None:
                hidden_accepts += int(row["theta_rad"] is not None)
                continue
            visible += 1
            if row["theta_rad"] is not None:
                distances.append(math.dist(center, (row["x_px"], row["y_px"])))
            pred = fit["prediction"][i]
            if pivot and i >= fit["split_indices"][1] and pred is not None and center != pivot:
                theta = math.atan2(center[0]-pivot[0], center[1]-pivot[1])
                errors.append(math.remainder(pred-theta, 2*math.pi))
        by_assessor[who] = {"labels": len(labels), "visible": visible, "accepted_visible": len(distances),
            "accepted_hidden": hidden_accepts, "mean_position_error_px": float(np.mean(distances)) if distances else None,
            "future_forecast_count": len(errors),
            "future_annotation_rmse_rad": float(np.sqrt(np.mean(np.square(errors)))) if errors else None}
    paired = [math.dist(a,b) for pts in references.values() for a,b in combinations(pts, 2)]
    return {"sha256": digest(path), "labeled_frames": len(set().union(*(set(group) for group in marks.values()))),
            "per_annotator": by_assessor, "paired_visible_marks": len(paired),
            "mean_interannotator_distance_px": float(np.mean(paired)) if paired else None}


def tracking_overlay(source: Path, target: Path, rows: list[dict], metadata: dict) -> dict:
    """A second sequential decode for display only. The CSV retains original sample times."""
    cap = cv2.VideoCapture(str(source))
    w, h = metadata["width"], metadata["height"]
    scale = min(1., 960/max(w, h))
    size = tuple(max(2, round(v*scale/2)*2) for v in (w, h))
    fps = metadata.get("fps") or 25.
    fps = min(120., max(1., fps))
    writer = cv2.VideoWriter(str(target), cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    try:
        if not cap.isOpened() or not writer.isOpened():
            raise ValueError("Could not create the local MJPEG overlay.")
        sx, sy = size[0]/w, size[1]/h
        def pixel(x, y):
            return int(round(x*sx)), int(round(y*sy))
        for i, row in enumerate(rows):
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f"Overlay decoding stopped at frame {i}.")
            frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            cv2.drawMarker(frame, pixel(*metadata["pivot_px"]), (255, 200, 50), cv2.MARKER_CROSS, 9, 1)
            if row["x_px"] is not None:
                color = (70, 225, 75) if row["theta_rad"] is not None else (20, 120, 245)
                cv2.circle(frame, pixel(row["x_px"], row["y_px"]), 6, color, 2)
            cv2.putText(frame, f"{i}  {row['time_s']:.2f}s  {row['status']}", (3, 13),
                        cv2.FONT_HERSHEY_SIMPLEX, .35, (20, 70, 240), 1, cv2.LINE_AA)
            writer.write(frame)
    finally:
        cap.release()
        writer.release()
    return {"file": target.name, "frame_count": len(rows), "display_fps": fps,
            "timing": "constant-rate frame-index preview; use trajectory.csv for physical time",
            "sha256": digest(target)}
