"""Stream a single short recording into a disposable scientific worker."""

import asyncio
import csv
from collections import deque
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

from .measurements import HEADER, parse_measurements
from .resources import sample

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse
from starlette.routing import Route

MAX_BYTES = 32 * 1024**2
UPLOAD_SECONDS = 60
PROCESS_SECONDS = 120
WORKER_RSS_MIB = 384
ROOT = Path(__file__).resolve().parents[1]
MODELS = {"learned": "bob_svm.json", "nut": "nut_v1.json"}
ORIGINS = [url.strip() for url in os.getenv(
    "PHYSIQ_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",") if url.strip()]
slot = asyncio.Lock()
log = logging.getLogger("uvicorn.error.physiq")


class UploadBudget:
    """Single-worker sliding window. Never use untrusted IP forwarding headers."""
    def __init__(self, maximum, window, clock=time.monotonic):
        self.maximum = maximum
        self.window = window
        self.clock = clock
        self.starts = deque()

    def admit(self):
        now = self.clock()
        while self.starts and self.starts[0] <= now - self.window:
            self.starts.popleft()
        if len(self.starts) >= self.maximum:
            return max(1, math.ceil(self.starts[0] + self.window - now))
        self.starts.append(now)
        return 0


# Shared circuit breaker for the single container. Local demonstrations use loopback.
budget = UploadBudget(8, 60) if os.getenv("PHYSIQ_UPLOAD_BUDGET") == "on" else None


def revision() -> str | None:
    for key in ("RENDER_GIT_COMMIT", "PHYSIQ_REVISION"):
        value = os.getenv(key, "")
        if re.fullmatch(r"[a-fA-F0-9]{7,12}|[a-fA-F0-9]{40}|[a-fA-F0-9]{64}", value):
            return value.lower()
    return None


def model_hash(method: str) -> str | None:
    # Keep the HTTP process independent of native vision and numerical imports.
    try:
        return hashlib.sha256((ROOT / "physiq/models" / MODELS[method]).read_bytes()).hexdigest()
    except OSError:
        return None


def search_mode() -> str:
    return "hybrid" if os.getenv("PHYSIQ_SEARCH", "hybrid") == "hybrid" else "global"


def coordinates(request):
    params = request.query_params
    try:
        if any(len(params.getlist(k)) > 1 for k in ("pivot_x", "pivot_y", "expected_width", "expected_height")):
            raise ValueError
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


async def store_video(request, directory, trace):
    path = directory / "upload"
    total = 0
    with path.open("xb") as output:
        async with asyncio.timeout(UPLOAD_SECONDS):
            async for chunk in request.stream():
                total += len(chunk)
                trace["bytes_received"] = total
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


async def run_science(video, coordinates, request, trace):
    started = time.perf_counter()
    trace["worker_stage"] = "startup"
    inherited = {name: os.environ[name] for name in
                 ("PATH", "SYSTEMROOT", "WINDIR", "LANG", "LD_LIBRARY_PATH") if name in os.environ}
    env = {**inherited, "MPLBACKEND": "Agg", "OPENBLAS_NUM_THREADS": "1",
           "PHYSIQ_SEARCH": search_mode(), "PHYSIQ_METHOD": trace["method"],
           "TMPDIR": str(video.parent), "TEMP": str(video.parent), "TMP": str(video.parent),
           "PYTHONDONTWRITEBYTECODE": "1",
           "OPENCV_FFMPEG_CAPTURE_OPTIONS": "protocol_whitelist;file|format_whitelist;mov,avi,matroska,webm",
           "OPENCV_FFMPEG_THREADS": "1"}
    python = sys.executable
    if sys.platform == "win32" and sys.prefix != sys.base_prefix:
        # As in multiprocessing.popen_spawn_win32, avoid a second process behind
        # the virtual environment launcher. The PID we sample and kill owns decoding.
        env["__PYVENV_LAUNCHER__"] = python
        python = sys._base_executable
    result = await asyncio.create_subprocess_exec(
        python, "-m", "backend.worker", str(video), *map(str, coordinates),
        cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    peaks = {}
    try:
        async with asyncio.timeout(PROCESS_SECONDS):
            while result.returncode is None:
                if await request.is_disconnected():
                    raise HTTPException(400, "Connection interrupted. Reconnect and retry.")
                sample(peaks, result.pid)
                if peaks.get("worker_sampled_peak_rss_mib", 0) > WORKER_RSS_MIB:
                    raise HTTPException(503, "Analysis exceeded the memory budget. Reduce the video resolution.")
                await asyncio.sleep(.1)
    except TimeoutError:
        raise HTTPException(504, "Analysis exceeded 120 seconds. Trim or downsize the clip.") from None
    finally:
        if result.returncode is None:
            try:
                result.kill()
            except ProcessLookupError:
                pass
        await result.wait()
        trace.update(peaks, worker_exit=result.returncode, worker_elapsed_s=time.perf_counter()-started)
        info = video.parent / "probe.json"
        if info.is_file():
            try:
                details = json.loads(info.read_text(encoding="utf-8"))
                fields = ("width", "height", "fps", "rotation", "worker_stage", "stage_wall_s",
                          "stage_cpu_s", "model_sha256", "decoded_frame_count", "tracking_coverage",
                          "timing_source", "time_source_counts")
                trace.update({key: details[key] for key in fields if key in details})
            except (OSError, ValueError):
                pass
    if result.returncode:
        error = video.parent / "error.json"
        if result.returncode == 2 and error.exists():
            raise HTTPException(422, json.loads(error.read_text(encoding="utf-8"))["detail"])
        raise HTTPException(500, "The analysis worker stopped unexpectedly. Try a shorter clip.")
    trace["stage"] = "report"
    return await asyncio.to_thread(read_result, video.parent / "result", trace, peaks)


def read_result(folder, trace, peaks):
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    memory = folder / "worker-peak-kib"
    report["service_measurements"] = {
        **peaks, "worker_elapsed_s": trace["worker_elapsed_s"],
        **{k: trace[k] for k in ("backend_revision", "model_sha256", "stage_wall_s", "stage_cpu_s",
                                 "tracking_coverage", "worker_exit", "bytes_received", "upload_s") if k in trace},
        "worker_peak_rss_mib": int(memory.read_text(encoding="ascii")) / 1024 if memory.exists() else None,
    }
    with (folder / "trajectory.csv").open(encoding="utf-8", newline="") as stream:
        trajectory = [{key: typed_cell(value) for key, value in row.items()} for row in csv.DictReader(stream)]
    trace.update({key: report["input"].get(key) for key in
                  ("width", "height", "decoded_frame_count", "fps", "timing_source")})
    trace["decision"] = report["scientific_decision"]["model_status"]
    return {"report": report, "trajectory": trajectory}


async def analyze(request: Request):
    started = time.perf_counter()
    trace = dict(request_id=uuid4().hex, stage="validation", bytes_received=0, outcome="interrupted",
                 backend_revision=revision())
    try:
        response = await process(request, trace)
        trace["outcome"] = "report"
    except HTTPException as exc:
        trace["outcome"] = {400:"interrupted", 403:"origin", 408:"upload_timeout", 413:"too_large",
                            415:"invalid_video", 422:"invalid_input", 429:"busy",
                            503:"memory_limit", 504:"worker_timeout"}.get(exc.status_code, "worker_error")
        if exc.status_code == 429 and trace["stage"] == "rate_limit":
            trace["outcome"] = "rate_limit"
        response = await error_response(request, exc)
    except Exception as exc:
        trace.update(outcome="internal_error", failure_type=type(exc).__name__)
        response = JSONResponse({"detail":"Processing failed. Retry or share the request ID for support."},
                                status_code=500)
    finally:
        trace["elapsed_s"] = round(time.perf_counter()-started, 4)
        log.info("%s", json.dumps(trace))
    response.headers["X-Request-ID"] = trace["request_id"]
    response.headers["Cache-Control"] = "no-store"
    return response


async def process(request, trace):
    if request.headers.get("origin") is not None and request.headers["origin"] not in ORIGINS:
        raise HTTPException(403, "This website is not configured to submit recordings.")
    point = coordinates(request)
    method = request.query_params.get("method", "learned")
    if method not in MODELS or len(request.query_params.getlist("method")) > 1:
        raise HTTPException(422, "Use a single tracking method, learned or nut.")
    calibration_headers = request.headers.getlist(HEADER)
    try:
        measurements = parse_measurements(calibration_headers)
    except (ValueError, RecursionError, OverflowError):
        raise HTTPException(422, "Invalid X-Physiq-Calibration. Check measurement fields, units and bounds.") from None
    trace.update(method=method, model_sha256=model_hash(method))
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
        if budget is not None and (delay := budget.admit()):
            trace["stage"] = "rate_limit"
            raise HTTPException(429, "Shared upload limit reached. Retry after the indicated delay.",
                                headers={"Retry-After": str(delay)})
        with tempfile.TemporaryDirectory(prefix="physiq-") as tmp:
            try:
                trace["stage"] = "upload"
                start = time.perf_counter()
                video = await store_video(request, Path(tmp), trace)
                trace["upload_s"] = time.perf_counter() - start
            except TimeoutError:
                raise HTTPException(408, "Upload timed out. Try a shorter clip.") from None
            except ClientDisconnect:
                raise HTTPException(400, "The video upload was interrupted.") from None
            if measurements:
                (video.parent / "measurements.json").write_text(calibration_headers[0], encoding="ascii")
            trace["stage"] = "worker"
            log.info("%s", json.dumps({"request_id":trace["request_id"], "stage":"worker",
                                      "bytes_received":trace["bytes_received"]}))
            data = await run_science(video, point, request, trace)
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


async def health(request):
    return JSONResponse({"status": "ok", "max_upload_bytes": MAX_BYTES, "busy": slot.locked(),
                         "backend_revision": revision(), "search": search_mode(),
                         "uploads_per_minute": budget.maximum if budget else None,
                         "model_sha256": {method: model_hash(method) for method in MODELS}},
                        headers={"Cache-Control": "no-store"})


async def error_response(request, exc):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


app = CORSMiddleware(Starlette(routes=[Route("/health", health), Route("/analyze", analyze, methods=["POST"])],
                                exception_handlers={HTTPException: error_response}),
                     allow_origins=ORIGINS, allow_methods=["GET", "POST"], allow_headers=["Content-Type", HEADER],
                     expose_headers=["X-Request-ID", "Retry-After"])
