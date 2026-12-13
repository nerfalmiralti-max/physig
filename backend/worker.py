"""Run native decoding and scientific analysis in a one-request child process."""

import json
import math
import os
from pathlib import Path
import sys
import time

from .measurements import ENGINE_FIELDS, correct_vertical, describe_references, parse_measurements


class Stages:
    """Publish the active stage before each operation, even if the worker is killed."""

    def __init__(self):
        self.wall = {}
        self.cpu = {}
        self.details = {"stage_wall_s": self.wall, "stage_cpu_s": self.cpu}

    def start(self, name: str, **fields):
        wall, cpu = time.perf_counter(), time.process_time()
        previous = self.details.get("worker_stage")
        if previous:
            self.wall[previous] = wall - self.wall_start
            self.cpu[previous] = cpu - self.cpu_start
        self.details.update(worker_stage=name, **fields)
        temp = Path("probe.tmp")
        temp.write_text(json.dumps(self.details, allow_nan=False), encoding="utf-8")
        temp.replace("probe.json")
        self.wall_start, self.cpu_start = wall, cpu


def main():
    source = Path(sys.argv[1])
    os.chdir(source.parent)
    video = source.name
    stages = Stages()
    stages.start("imports")
    import cv2
    from physiq.analysis import analyze_rows
    from physiq.calibration import load_calibration
    from physiq.reporting import digest, export_report
    from physiq.scene_quality import TrackingOptions
    from physiq.vision import MAX_SOURCE_PIXELS, track_video

    cv2.setNumThreads(1)
    u, v = map(float, sys.argv[2:4])
    method = os.getenv("PHYSIQ_METHOD", "learned")
    stages.start("measurements")
    try:
        source_data = Path("measurements.json")
        measurements = parse_measurements([source_data.read_text(encoding="ascii")] if source_data.exists() else [])
        cfg = load_calibration({key: value for key, value in measurements.items() if key in ENGINE_FIELDS})
        stages.start("probe")
        cap = cv2.VideoCapture(video, cv2.CAP_FFMPEG)
        try:
            if not cap.isOpened():
                raise ValueError("Could not decode the video. Export an MP4 or WebM clip.")
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            rotation = cap.get(cv2.CAP_PROP_ORIENTATION_META)
            stages.details.update(
                width=width, height=height, fps=fps if math.isfinite(fps) else None,
                rotation=rotation if math.isfinite(rotation) else None)
        finally:
            cap.release()
        if min(width, height) <= 0 or max(width, height) > 8192 or width * height > MAX_SOURCE_PIXELS:
            raise ValueError("Unsupported decoded image dimensions. Downsize the clip.")
        if sys.argv[4:] and tuple(map(int, sys.argv[4:])) != (width, height):
            raise ValueError("Browser and decoder dimensions disagree. Export the video with rotation applied.")
        options = {}
        if method == "learned":
            options["tracking_options"] = TrackingOptions(hybrid_search=os.getenv("PHYSIQ_SEARCH") == "hybrid")
        stages.start("tracking")
        metadata, rows = track_video(video, (u * (width-1), v * (height-1)), method=method,
                                     meters_per_pixel=cfg.meters_per_pixel, max_width=480,
                                     reliability=True, **options)
        stages.start("input_digest", tracking_coverage=sum(row["theta_rad"] is not None for row in rows) / len(rows),
                     **{k: metadata[k] for k in ("decoded_frame_count", "model_sha256",
                                                 "timing_source", "time_source_counts")})
        metadata.update(path=video, sha256=digest(Path(video)))
        stages.start("calibration_fit_assessment")
        if measurements:
            metadata["measurements"] = measurements
            if "vertical_rad" in measurements:
                correct_vertical(rows, measurements["vertical_rad"])
        rows, fit = analyze_rows(rows, metadata, calibration=cfg)
        if measurements:
            describe_references(rows, fit, measurements)
        stages.start("export")
        fit["runtime_s"] = {"input_and_tracking": stages.wall["tracking"],
                            "calibration_fit_assessment": stages.wall["calibration_fit_assessment"]}
        # Outputs stay in the private request directory until the parent has reaped this process.
        export_report(Path("result"), metadata, rows, fit, render_plots=False)
        if sys.platform.startswith("linux"):
            import resource

            # Linux reports resident high-water mark in KiB for this one-shot process.
            peak_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            Path("result/worker-peak-kib").write_text(str(peak_kib), encoding="ascii")
        stages.start("complete")
    except (ValueError, RecursionError, OverflowError, cv2.error) as exc:
        stage = stages.details["worker_stage"]
        if isinstance(exc, ValueError) and stage == "probe":
            detail = str(exc)
        elif stage == "tracking":
            detail = "Cannot track this clip. Check its codec, resolution, timestamps and 30-second limit."
        else:
            detail = "Cannot analyze this recording. Check the video and measurement data."
        stages.start(stage)
        Path("error.json").write_text(json.dumps({"detail": detail}), encoding="utf-8")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
