"""Stream video frames and reconstruct a causal, explicitly calibrated angle history."""

from __future__ import annotations

from collections import Counter, deque
import hashlib
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .tracker import BobDetector, ClassicalDetector, Detection, MODEL_PATH
from .scene_quality import CameraMonitor, TrackingOptions


EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".mpg", ".mpeg", ".3gp", ".mts"}
MAX_FILE_BYTES = 256*1024**2
MAX_SOURCE_PIXELS = 4096*2304
MAX_WORK_PIXELS = 1920*1080
MAX_FRAMES = 3600
MAX_DURATION_S = 30.


def _working_shape(width: int, height: int, max_width: int | None) -> tuple[int, int]:
    if width <= 0 or height <= 0 or width*height > MAX_SOURCE_PIXELS or max(width, height) > 8192:
        raise ValueError("Decoded dimensions exceed the supported source resolution. "
                         "Export a clip at 4K or lower and measure the pivot in that export.")
    sw = min(width, max_width) if max_width is not None else width
    sh = max(1, round(height*sw/width))
    if sw*sh > MAX_WORK_PIXELS:
        raise ValueError("Processing resolution exceeds the pixel budget. Pass --max-width "
                         "to reduce it explicitly, keeping the bob visible at the chosen scale.")
    return sw, sh


class VideoClock:
    """Chronological, normalized time; retain the decoder observation separately."""

    def __init__(self, fps: float | None):
        self.fps = fps if fps and math.isfinite(fps) and fps > 0 else None
        self.origins: dict[str, float] = {}
        self.last_time: float | None = None

    def advance(self, millis: float, pts_ticks: float | None = None) -> tuple[float, str]:
        observations = {}
        if math.isfinite(millis) and millis >= 0:
            observations["decoder_timestamp"] = millis/1000
        if pts_ticks is not None and math.isfinite(pts_ticks) and self.fps:
            observations["decoder_pts"] = pts_ticks/self.fps
        if self.last_time is None:
            self.origins.update(observations)
            self.last_time = 0.
            return 0., next(iter(observations), "stream_start")
        for source, seconds in observations.items():
            if source in self.origins:
                t = seconds - self.origins[source]
                if t > self.last_time + 1e-9:
                    self.last_time = t
                    for alternate, reading in observations.items():
                        self.origins.setdefault(alternate, reading-t)
                    return t, source
        if self.fps is None:
            raise ValueError("Non-increasing or missing decoder timestamp and no valid FPS. "
                             "Re-encode from a source with reliable timing.")
        self.last_time += 1/self.fps
        for source, seconds in observations.items():
            self.origins.setdefault(source, seconds-self.last_time)
        return self.last_time, "fps_approximation"


class TrajectoryBuilder:
    def __init__(self, pivot: tuple[float, float], meters_per_pixel: float | None,
                 smoothing: int):
        if len(pivot) != 2 or not np.isfinite(pivot).all():
            raise ValueError("A finite manual pivot (x, y) in decoded image pixels is required.")
        if meters_per_pixel is not None and (not math.isfinite(meters_per_pixel)
                                             or meters_per_pixel <= 0):
            raise ValueError("meters_per_pixel must be a finite positive scale.")
        if isinstance(smoothing, bool) or not isinstance(smoothing, int) or smoothing < 1:
            raise ValueError("smoothing must be a positive integer window in observations.")
        self.pivot = pivot
        self.scale = meters_per_pixel
        self.radii: deque[float] = deque(maxlen=15)
        self.window: deque[float] = deque(maxlen=smoothing)
        self.previous: tuple[float, float, float] | None = None

    def add(self, time_s: float, detection: Detection) -> dict[str, Any]:
        x, y = detection.x, detection.y
        row = dict(time_s=time_s, x_px=x, y_px=y, theta_raw_rad=None, theta_rad=None,
                   x_m=None, y_m=None, radius_px=None, quality=detection.quality,
                   status=detection.status)
        if x is None or y is None:
            self.window.clear()
            self.previous = None
            return row
        dx, dy = x-self.pivot[0], y-self.pivot[1]
        radius = math.hypot(dx, dy)
        row["radius_px"] = radius
        if self.scale is not None:
            row.update(x_m=dx*self.scale, y_m=dy*self.scale)
        if radius < 1:
            row["status"] = "coincident_pivot"
        else:
            raw = math.atan2(dx, dy)
            row["theta_raw_rad"] = raw
            if len(self.radii) >= 3:
                reference = float(np.median(self.radii))
                if abs(radius-reference) > max(4., .20*reference):
                    row["status"] = "radial_outlier"
            value = raw
            if self.previous is not None:
                prev_time, prev_raw, prev_value = self.previous
                change = math.remainder(raw-prev_raw, 2*math.pi)
                if abs(change) > max(.35, 12.*(time_s-prev_time)):
                    row["status"] = "angular_outlier"
                value = prev_value + change
            if row["status"] == "ok":
                self.radii.append(radius)
                self.window.append(value)
                self.previous = time_s, raw, value
                row["theta_rad"] = sum(self.window)/len(self.window)
                return row
        self.window.clear()
        self.previous = None
        return row


def track_video(path: str | Path, pivot: tuple[float, float], *, method: str = "learned",
                max_width: int | None = None, meters_per_pixel: float | None = None,
                smoothing: int = 1, reliability: bool = False,
                tracking_options: TrackingOptions | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Video does not exist: {path}")
    if path.suffix.lower() not in EXTENSIONS:
        raise ValueError(f"Unsupported video extension {path.suffix!r}. "
                         f"Use one of {', '.join(sorted(EXTENSIONS))}.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Input exceeds the local file size limit of 256 MiB. Export a shorter clip "
                         "or reduce the encoded bitrate while preserving timestamps.")
    if method not in {"learned", "classical", "nut"}:
        raise ValueError("method must be 'learned', 'nut' or 'classical'.")
    if max_width is not None and (isinstance(max_width, bool) or not isinstance(max_width, int)
                                  or max_width < 16):
        raise ValueError("max_width must be an integer of at least 16 processing pixels.")
    builder = TrajectoryBuilder(pivot, meters_per_pixel, smoothing)
    if tracking_options and not reliability:
        raise ValueError("Enable reliability before supplying v0.2 tracking options.")
    options = (tracking_options or TrackingOptions()) if reliability else None
    model_path = None
    if method == "nut":
        from .nut import NUT_MODEL_PATH, NutDetector
        detector = NutDetector(options=options)
        model_path = NUT_MODEL_PATH
    elif method == "learned":
        detector = BobDetector(options=options)
        model_path = MODEL_PATH
    else:
        detector = ClassicalDetector()
    camera = CameraMonitor() if reliability else None
    camera_states: Counter[str] = Counter()
    consecutive = 0
    cap = cv2.VideoCapture(str(path))
    rows: list[dict[str, Any]] = []
    time_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    warnings: list[str] = []
    try:
        if not cap.isOpened():
            raise ValueError(f"Cannot open or decode {path.name}. Check its codec and integrity.")
        clock = VideoClock(cap.get(cv2.CAP_PROP_FPS))
        header_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        expected = int(round(header_count)) if math.isfinite(header_count) and header_count > 0 else None
        if expected is not None and expected > MAX_FRAMES:
            raise ValueError("Declared frame count exceeds the 3600-frame budget. Trim the clip.")
        declared_dims = (cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if all(math.isfinite(v) and v > 0 for v in declared_dims):
            _working_shape(int(declared_dims[0]), int(declared_dims[1]), max_width)
        backend = cap.getBackendName()
        read_pts = backend == "FFMPEG" and hasattr(cv2, "CAP_PROP_PTS")
        while True:
            success, frame = cap.read()
            if not success or frame is None:
                break
            if len(rows) >= MAX_FRAMES:
                raise ValueError("Decoded frame count exceeds the 3600-frame budget. Trim the clip.")
            if frame.ndim != 3 or frame.shape[2] != 3:
                raise ValueError(f"Decoder returned an unsupported pixel layout at frame {len(rows)}.")
            millis = cap.get(cv2.CAP_PROP_POS_MSEC)
            pts = cap.get(cv2.CAP_PROP_PTS) if read_pts else None
            time_s, source = clock.advance(millis, pts)
            if time_s > MAX_DURATION_S + 1e-6:
                raise ValueError("Video duration exceeds the 30-second window. Trim the free-motion "
                                 "interval or check the stream timestamps.")
            if not rows:
                h, w = frame.shape[:2]
                if not (0 <= pivot[0] < w and 0 <= pivot[1] < h):
                    raise ValueError(f"The pivot lies outside the decoded {w} by {h} image.")
                sw, sh = _working_shape(w, h, max_width)
                sx, sy = sw/w, sh/h
                scaled_pivot = ((pivot[0]+.5)*sx-.5, (pivot[1]+.5)*sy-.5)
            elif frame.shape[:2] != (h, w):
                raise ValueError("Video dimensions changed. Split and recalibrate the recording.")
            scaled = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA) if sw < w else frame
            if camera:
                camera_state, displacement, support = camera.observe(scaled)
                camera_states[camera_state] += 1
            if camera and options.quality_filter and camera_state == "camera_motion":
                result = Detection(None, None, 0., "camera_motion")
                if model_path:
                    detector.previous = None
            elif options and model_path:
                result = detector.detect(scaled, scaled_pivot, time_s)
            else:
                result = detector.detect(scaled, scaled_pivot)
            if result.x is not None and result.y is not None:
                result = Detection((result.x+.5)/sx-.5, (result.y+.5)/sy-.5,
                                   result.quality, result.status)
            row = builder.add(time_s, result)
            if camera:
                consecutive = consecutive+1 if row["theta_rad"] is not None else 0
                row.update(camera_state=camera_state,
                           camera_displacement_px=None if displacement is None else displacement/sx,
                           background_support_points=support, consecutive_accepted_frames=consecutive,
                           svm_margin=(result.quality/(1-result.quality)
                                       if model_path and result.status == "ok" else None),
                           observation_state=("accepted" if row["status"] == "ok" else
                                              "missing_or_occluded" if result.status in
                                              {"missing", "unconfirmed_motion", "unreliable"} else row["status"]))
            row.update(frame_index=len(rows), time_source=source,
                       decoder_timestamp_ms=millis if math.isfinite(millis) and millis >= 0 else None,
                       decoder_pts_fps_ticks=pts if pts is not None and math.isfinite(pts) else None)
            rows.append(row)
            time_counts[source] += 1
            status_counts[row["status"]] += 1
    finally:
        cap.release()
    if not rows:
        raise ValueError(f"No frames decoded from {path.name}. Check for an empty or corrupt stream.")
    if expected is not None and expected != len(rows):
        warnings.append("Decoded frame count disagrees with container metadata. Check for truncation "
                        "or inaccurate header counts before trusting coverage.")
    if time_counts["fps_approximation"]:
        warnings.append("Some timestamps required FPS approximation. Confirm constant frame rate "
                        "or use a source with reliable presentation timestamps.")
    if status_counts["ok"]/len(rows) < .7:
        warnings.append("Fewer than 70% of frames have accepted angles. Inspect tracking coverage.")
    radii = [row["radius_px"] for row in rows if row["radius_px"] is not None]
    radius_summary = dict(count=len(radii), median_px=None, relative_p90_p10_span=None)
    if radii:
        low, median, high = np.percentile(radii, [10, 50, 90])
        span = float((high-low)/median) if median > 0 else None
        radius_summary.update(median_px=float(median), relative_p90_p10_span=span)
        if len(radii) >= 5 and span is not None and span > .12:
            warnings.append("The bob-to-pivot radius varies substantially. Check pivot, camera "
                            "perspective, moving support, or tracking errors before interpreting angles.")
    meta = dict(input_path=str(path), method=method, backend=backend, width=w, height=h,
                processing_width=sw, processing_height=sh, max_width=max_width, fps=clock.fps,
                declared_frame_count=expected, decoded_frame_count=len(rows),
                timing_source="mixed" if len(time_counts) > 1 else next(iter(time_counts)),
                time_source_counts=dict(time_counts), status_counts=dict(status_counts),
                pivot_px=[float(v) for v in pivot], meters_per_pixel=meters_per_pixel,
                smoothing_window=smoothing, warnings=warnings, observed_radius=radius_summary,
                model_sha256=hashlib.sha256(model_path.read_bytes()).hexdigest() if model_path else None)
    if method == "learned" and options and options.hybrid_search:
        meta["search"] = dict(mode="hybrid-v1", global_frames=detector.full_searches,
                              local_attempts=detector.local_searches, recoveries=detector.recoveries)
    if camera:
        meta.update(observation_reliability_version="v0.2", camera_state_counts=dict(camera_states),
                    localization_uncertainty="No calibrated per-observation pixel uncertainty available.")
        if camera_states["camera_motion"]:
            warnings.append("Coherent background displacement from the first frame was detected. "
                            "Image angles in those frames lack a fixed pivot reference.")
        if camera_states["background_unobservable"]:
            warnings.append("Some frames lacked distributed background features for verifying camera stability.")
    return meta, rows
