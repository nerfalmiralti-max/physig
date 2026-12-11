"""Stream a single short recording into a disposable scientific worker."""

import asyncio
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse
from starlette.routing import Route

MAX_BYTES = 32 * 1024**2
UPLOAD_SECONDS = 60
PROCESS_SECONDS = 120
ROOT = Path(__file__).resolve().parents[1]
ORIGINS = [url.strip() for url in os.getenv(
    "PHYSIQ_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",") if url.strip()]
slot = asyncio.Lock()


def coordinates(request):
    params = request.query_params
    try:
        point = [float(params[k]) for k in ("pivot_x", "pivot_y")]
        if not all(0 <= value <= 1 for value in point):
            raise ValueError
        size = []
        if "expected_width" in params or "expected_height" in params:
            size = [int(params[k]) for k in ("expected_width", "expected_height")]
            if not all(1 <= value <= 8192 for value in size):
                raise ValueError
    except (KeyError, ValueError):
        raise HTTPException(422, "Select a pivot within the decoded video and supply a valid image size.") from None
    return [*point, *size]


async def store_video(request, directory):
    path = directory / "upload"
    total = 0
    with path.open("xb") as output:
        async with asyncio.timeout(UPLOAD_SECONDS):
            async for chunk in request.stream():
                total += len(chunk)
                if total > MAX_BYTES:
                    raise HTTPException(413, "Upload a clip of at most 32 MiB.")
                output.write(chunk)
    if not total:
        raise HTTPException(422, "The uploaded video is empty.")
    with path.open("rb") as stream:
        header = stream.read(16)
    if header[:4] == b"RIFF" and header[8:12] == b"AVI ":
        suffix = ".avi"
    elif header[4:8] == b"ftyp":
        suffix = ".mp4"
    elif header[:4] == bytes.fromhex("1a45dfa3"):
        suffix = ".webm"
    else:
        raise HTTPException(415, "Use an MP4, MOV, WebM, MKV or AVI video.")
    return path.rename(path.with_suffix(suffix))


def typed_cell(value):
    if not value:
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except ValueError:
        return value


def run_science(video, coordinates):
    started = time.perf_counter()
    env = {**os.environ, "MPLBACKEND": "Agg", "OPENBLAS_NUM_THREADS": "1",
           "OPENCV_FFMPEG_CAPTURE_OPTIONS": "protocol_whitelist;file|format_whitelist;mov,avi,matroska,webm",
           "OPENCV_FFMPEG_THREADS": "1"}
    try:
        result = subprocess.run(
            [sys.executable, "-m", "backend.worker", str(video), *map(str, coordinates)],
            cwd=ROOT, env=env, timeout=PROCESS_SECONDS, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Analysis exceeded 120 seconds. Trim or downsize the clip.") from None
    if result.returncode:
        error = video.parent / "error.json"
        if result.returncode == 2 and error.exists():
            raise HTTPException(422, json.loads(error.read_text(encoding="utf-8"))["detail"])
        raise HTTPException(500, "The analysis worker stopped unexpectedly. Try a shorter clip.")
    folder = video.parent / "result"
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    memory = folder / "worker-peak-kib"
    report["service_measurements"] = {
        "worker_elapsed_s": time.perf_counter() - started,
        "worker_peak_rss_mib": int(memory.read_text(encoding="ascii")) / 1024 if memory.exists() else None,
    }
    with (folder / "trajectory.csv").open(encoding="utf-8", newline="") as stream:
        trajectory = [{key: typed_cell(value) for key, value in row.items()} for row in csv.DictReader(stream)]
    return {"report": report, "trajectory": trajectory}


async def analyze(request: Request):
    if request.headers.get("origin") is not None and request.headers["origin"] not in ORIGINS:
        raise HTTPException(403, "This website is not configured to submit recordings.")
    point = coordinates(request)
    media = request.headers.get("content-type", "").split(";")[0].lower()
    if not media.startswith("video/") and media != "application/octet-stream":
        raise HTTPException(415, "Send the video as the request body.")
    size = request.headers.get("content-length")
    if size is not None:
        if not size.isascii() or not size.isdigit():
            raise HTTPException(400, "Invalid content length.")
        if len(size) > 12 or int(size) > MAX_BYTES:
            raise HTTPException(413, "Upload a clip of at most 32 MiB.")
    if slot.locked():
        raise HTTPException(429, "Another clip is being processed. Try again shortly.", headers={"Retry-After": "10"})
    async with slot:
        with tempfile.TemporaryDirectory(prefix="physiq-") as tmp:
            try:
                video = await store_video(request, Path(tmp))
            except TimeoutError:
                raise HTTPException(408, "Upload timed out. Try a shorter clip.") from None
            except ClientDisconnect:
                raise HTTPException(400, "The video upload was interrupted.") from None
            task = asyncio.create_task(asyncio.to_thread(run_science, video, point))
            try:
                data = await asyncio.shield(task)
            except asyncio.CancelledError:
                # The worker owns open files until it exits or reaches its deadline.
                await task
                raise
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


async def health(request):
    return JSONResponse({"status": "ok", "max_upload_bytes": MAX_BYTES})


async def error_response(request, exc):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


app = CORSMiddleware(Starlette(routes=[Route("/health", health), Route("/analyze", analyze, methods=["POST"])],
                                exception_handlers={HTTPException: error_response}),
                     allow_origins=ORIGINS, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
