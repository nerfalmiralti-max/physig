"""Run native decoding, model fitting and plotting outside the HTTP process."""

import json
import math
import os
from pathlib import Path
import sys

import cv2

from physiq.cli import parser, run
from physiq.vision import MAX_SOURCE_PIXELS


def main():
    source = Path(sys.argv[1])
    os.chdir(source.parent)
    video = source.name
    u, v = map(float, sys.argv[2:4])
    try:
        cap = cv2.VideoCapture(video, cv2.CAP_FFMPEG)
        try:
            if not cap.isOpened():
                raise ValueError("Could not decode the video. Export an MP4 or WebM clip.")
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            rotation = cap.get(cv2.CAP_PROP_ORIENTATION_META)
            Path("probe.json").write_text(json.dumps(dict(
                width=width, height=height, fps=fps if math.isfinite(fps) else None,
                rotation=rotation if math.isfinite(rotation) else None)), encoding="utf-8")
        finally:
            cap.release()
        if min(width, height) <= 0 or max(width, height) > 8192 or width * height > MAX_SOURCE_PIXELS:
            raise ValueError("Unsupported decoded image dimensions. Downsize the clip.")
        if sys.argv[4:] and tuple(map(int, sys.argv[4:])) != (width, height):
            raise ValueError("Browser and decoder dimensions disagree. Export the video with rotation applied.")
        args = parser().parse_args(["analyze", video, "--pivot", str(u * (width - 1)),
                                    str(v * (height - 1)), "--max-width", "480", "--out", "result"])
        # The HTTP response carries JSON and CSV rows only. Render plots in the browser.
        run(args, render_plots=False)
        if sys.platform.startswith("linux"):
            import resource

            # Linux reports resident high-water mark in KiB for this one-shot process.
            peak_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            Path("result/worker-peak-kib").write_text(str(peak_kib), encoding="ascii")
    except (ValueError, cv2.error) as exc:
        detail = str(exc) if isinstance(exc, ValueError) else "The decoder could not read this clip."
        Path("error.json").write_text(json.dumps({"detail": detail}), encoding="utf-8")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
