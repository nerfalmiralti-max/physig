"""Isolated 480 x 853 development timing. Excludes encoding, decoding and camera checks."""

import argparse
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

import cv2
import numpy as np

from experiments.tracking_shift_probe import PIVOT, background, draw
from physiq.io import artifact_stage, write_json
from physiq.nut import NutDetector, NUT_MODEL_PATH
from physiq.reporting import digest, environment


def measure(out: Path) -> None:
    cv2.setNumThreads(1)
    rng = np.random.default_rng(580011)
    wall = np.full((853, 480, 3), 196, np.uint8)
    for x, y in rng.integers((0, 0), (480, 853), size=(520, 2)):
        cv2.rectangle(wall, (x, y), (x+6, y+6), (132,)*3, -1)
    small = background("metal_nut_proxy")
    pivot = (2*PIVOT[0]+16.5, 2*PIVOT[1]+160.5)
    runs = []
    for _ in range(3):
        detector = NutDetector()
        clock = cpu = 0.
        errors = []
        for i in range(101):
            theta = .75*np.cos(3*i/30)
            position = (round(PIVOT[0]+100*np.sin(theta)), round(PIVOT[1]+100*np.cos(theta)))
            patch = draw(small, position, "metal_nut_proxy", 10)
            frame = wall.copy()
            frame[160:488, 16:464] = cv2.resize(patch, (448, 328), interpolation=cv2.INTER_LINEAR)
            start, tick = perf_counter(), process_time()
            result = detector.detect(frame, pivot, i/30)
            cpu += process_time()-tick
            clock += perf_counter()-start
            if result.status == "ok":
                errors.append(np.hypot(result.x-(2*position[0]+16.5), result.y-(2*position[1]+160.5)))
        runs.append(dict(wall_s=clock, cpu_s=cpu, accepted=len(errors),
                         within_4px=int(np.sum(np.asarray(errors) <= 4))))
    record = dict(scope="Synthetic development detector only. No decoder, camera monitor, fitting or network.",
                  frames=101, width=480, height=853, detector="nut-v1", threads=1, runs=runs,
                  median_ms_per_frame=median(r["wall_s"] for r in runs)*1000/101,
                  model_sha256=digest(NUT_MODEL_PATH), source_sha256=digest(Path(__file__)),
                  environment=environment())
    with artifact_stage(out, directory=False) as destination:
        write_json(destination, record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    measure(parser.parse_args().out)
