"""Controlled video compatibility checks for the loopback PHYSIQ service.

Run from the repository root. The generated files stay in ignored test output.
Only pass the bundled synthetic clip to these fixture transformations.
"""

import hashlib
import json
import subprocess
from pathlib import Path

import cv2


OUTPUT = Path("artifacts/codec-probe")
TEMP = Path("frontend/test-results/codecs")
SOURCE = Path("frontend/public/sample.webm")


def save(name, data):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / name).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def describe(path, x, y, width, height, codec):
    mime = {".mov": "video/quicktime", ".mp4": "video/mp4", ".webm": "video/webm"}
    raw = path.read_bytes()
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    try:
        if not cap.isOpened():
            raise ValueError(f"Could not open {path}")
        orientation = cap.get(cv2.CAP_PROP_ORIENTATION_META)
        fps = cap.get(cv2.CAP_PROP_FPS)
        times = []
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame.shape[:2] != (height, width):
                raise ValueError(f"Unexpected orientation or dimensions in {path}")
            times.append(cap.get(cv2.CAP_PROP_POS_MSEC))
    finally:
        cap.release()
    steps = sorted(set(round(b - a, 5) for a, b in zip(times, times[1:])))
    if not steps or min(steps) <= 0:
        raise ValueError(f"Invalid decoded timestamps in {path}")
    return dict(id=path.stem, path=path.as_posix(), mime=mime[path.suffix], width=width,
                height=height, x=x, y=y, codec=codec, bytes=len(raw), signature=raw[:12].hex(),
                sha256=hashlib.sha256(raw).hexdigest(), rotation_opencv_deg=orientation,
                fps_opencv=fps, frames=len(times), last_pts_ms=times[-1], steps_ms=steps)


def generate():
    TEMP.mkdir(parents=True, exist_ok=True)
    ffmpeg = next((TEMP / "tools").rglob("ffmpeg*.exe"), "ffmpeg")

    def encode(*args):
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *args], check=True)

    manifest = [describe(SOURCE, 96, 19, 192, 144, "vp8")]
    manifest[0]["id"] = "webm-vp8"
    # Width, height, scaled content width, output frame rate, duration in seconds.
    # Integer, even padding avoids chroma alignment shifts on 4:2:0 video.
    for name, w, h, sw, fps, seconds in [
        ("mp4-h264-720-30.mp4", 1280, 720, 960, 30, 5),
        ("mov-h264-rot90-720-30.mov", 720, 1280, 704, 30, 5),
        ("mp4-hevc-720-24.mp4", 1280, 720, 960, 24, 5),
        ("mp4-h264-vfr.mp4", 640, 360, 480, None, 8),
        ("mp4-h264-portrait.mp4", 720, 1280, 704, 30, 5),
        ("mp4-h264-portrait-long.mp4", 720, 1280, 704, 30, 10),
        ("mp4-h264-1080-60.mp4", 1920, 1080, 1440, 60, 5),
        ("mp4-h264-2160-24.mp4", 3840, 2160, 2880, 24, 1),
    ]:
        path = TEMP / name
        sh = sw * 3 // 4
        left, top = (w - sw) // 2, (h - sh) // 2
        rotate = "rot90" in name
        hevc = "hevc" in name
        clock = f"fps={fps}" if fps else r"select=not(eq(mod(n\,4)\,2))"
        filters = f"{clock},scale={sw}:{sh},pad={w}:{h}:{left}:{top},setsar=1"
        if rotate:
            filters += ",transpose=clock"
        codec = ["-c:v", "libx265", "-tag:v", "hvc1", "-x265-params", "pools=2:log-level=error"] if hevc else ["-c:v", "libx264"]
        intermediate = TEMP / "sideways.mov"
        encode("-i", SOURCE, "-t", str(seconds), "-an", "-vf", filters,
               "-fps_mode", "cfr" if fps else "vfr", *codec, "-threads", "2",
               "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-crf", "20",
               intermediate if rotate else path)
        if rotate:
            encode("-display_rotation", "90", "-i", intermediate, "-c", "copy", path)
        x = (96 + .5) * sw / 192 - .5 + left
        y = (19 + .5) * sh / 144 - .5 + top
        row = describe(path, x, y, w, h, "hevc" if hevc else "h264")
        if rotate and row["rotation_opencv_deg"] % 180 != 90:
            raise ValueError("Missing quarter-turn display metadata")
        if not fps and len(row["steps_ms"]) < 2:
            raise ValueError("VFR timestamps lost")
        manifest.append(row)
        print(name, row["frames"], row["steps_ms"], flush=True)
    save("manifest.json", manifest)
    encode("-f", "lavfi", "-i", "color=c=black:s=192x144:r=2", "-t", "31",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", TEMP/"too-long.mp4")


if __name__ == "__main__":
    generate()
