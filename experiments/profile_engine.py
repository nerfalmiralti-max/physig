"""One instrumented synthetic pipeline per fresh Python process. Inclusive timings overlap."""
import time
start = time.perf_counter()
cpu = time.process_time()

import argparse
from collections import defaultdict
from contextlib import contextmanager
import json
from pathlib import Path
import os
import tempfile
import subprocess
import sys

os.environ.update(OPENBLAS_NUM_THREADS="1", OPENCV_FFMPEG_THREADS="1")
stats = defaultdict(lambda: [0, 0., 0.])


@contextmanager
def measure(label):
    t, c = time.perf_counter(), time.process_time()
    try:
        yield
    finally:
        record = stats[label]
        record[0] += 1
        record[1] += time.perf_counter()-t
        record[2] += time.process_time()-c


def instrument(module, name, label):
    original = getattr(module, name)

    def wrapped(*args, **kwargs):
        with measure(label):
            return original(*args, **kwargs)

    setattr(module, name, wrapped)


def profile(hybrid):
    with measure("scientific_imports"):
        import cv2
        from backend.resources import rss
        from physiq import analysis, tracker, scene_quality, vision, reporting, inference, reliability
    cv2.setNumThreads(1)
    path = Path('artifacts/engine-v3/clips/p10.mp4')
    original = cv2.VideoCapture

    class TimedCapture:
        def __init__(self, *args):
            with measure("open_container"):
                self.video = original(*args)

        def __getattr__(self, key):
            return getattr(self.video, key)

        def read(self):
            with measure("decode"):
                return self.video.read()

    cv2.VideoCapture = TimedCapture
    for module, name, label in [
        (cv2, "GaussianBlur", "gaussian"), (cv2, "resize", "all_resizes"),
        (cv2, "cvtColor", "color"), (tracker, "_candidates", "pyramid_dog"),
        (tracker.BobDetector, "__init__", "svm_load"), (tracker.BobDetector, "detect", "detect"),
        (tracker, "_patch_features", "features"), (tracker, "_refine", "refine"),
        (tracker.StationaryScene, "changed", "motion_check"),
        (tracker, "motion_proposals", "motion_proposals"),
        (scene_quality.CameraMonitor, "observe", "camera"),
        (vision.TrajectoryBuilder, "add", "angular_history"),
        (analysis, "analyze", "fit"), (analysis, "assess", "adequacy"),
        (inference, "_intervals", "fit_intervals"), (reliability, "_jackknife", "jackknife"),
        (reporting, "write_csv", "write_csv"), (reporting, "write_json", "write_json"),
    ]:
        instrument(module, name, label)
    if hasattr(tracker.BobDetector, "_score"):
        instrument(tracker.BobDetector, "_score", "svm_score")
    if hasattr(tracker.BobDetector, "_local"):
        instrument(tracker.BobDetector, "_local", "local_search")
    with measure("probe"):
        cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
        assert cap.get(cv2.CAP_PROP_FRAME_WIDTH) == 720
        cap.release()
    options = scene_quality.TrackingOptions(hybrid_search=hybrid)
    with measure("track"):
        meta, rows = vision.track_video(path, (361,449), reliability=True, max_width=480, tracking_options=options)
    with measure("analysis"):
        rows, fit = analysis.analyze_rows(rows, meta)
    with measure("report_and_temporary_directory"):
        with tempfile.TemporaryDirectory() as tmp:
            report = reporting.export_report(Path(tmp), meta, rows, fit, render_plots=False)
            with measure("json_response"):
                json.dumps(report, allow_nan=False)
    return dict(hybrid=hybrid, sha256=reporting.digest(path), frames=len(rows), search=meta.get("search"),
                decision=report["scientific_decision"]["model_status"],
                rmse=report["evaluation"]["future_observed_rmse_rad"],
                final_rss_mib=round(rss(os.getpid())/2**20, 2),
                wall=time.perf_counter()-start, cpu=time.process_time()-cpu,
                stages={key:dict(calls=n,wall=round(w,6),cpu=round(c,6)) for key,(n,w,c) in stats.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hybrid", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    with measure("empty_python_wall_only"):
        subprocess.run([sys.executable, "-c", "pass"], check=True)
    data = profile(args.hybrid)
    print("PROFILE", json.dumps(data))
    if args.out:
        with args.out.open("x", encoding="utf8") as out:
            json.dump(data, out, indent=2)
