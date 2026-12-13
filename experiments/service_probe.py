"""Bounded loopback test against an already running scientific service."""
import argparse
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
import struct
import time
from urllib.parse import urlencode

FOLDER = Path("frontend/test-results/codecs")
SAMPLE = Path("frontend/public/sample.webm")
ORIGIN = "http://127.0.0.1:3000"


def submit(label, data, mime, geometry, allowed=(200,)):
    width, height, x, y = geometry
    query = urlencode(dict(pivot_x=x / (width-1), pivot_y=y / (height-1),
                           expected_width=width, expected_height=height))
    conn = HTTPConnection("127.0.0.1", 8000, timeout=150)
    start = time.monotonic()
    try:
        conn.request("POST", "/analyze?"+query, data, {"Content-Type": mime, "Origin": ORIGIN})
        res = conn.getresponse()
        body = json.loads(res.read())
        assert res.getheader("Access-Control-Allow-Origin") == ORIGIN
        assert res.getheader("X-Request-ID")
    finally:
        conn.close()
    record = dict(label=label, status=res.status, seconds=round(time.monotonic()-start, 3), size=len(data))
    if res.status == 200:
        report = body["report"]
        assert report["input"]["method"] == "learned"
        assert report["input"]["sha256"] == hashlib.sha256(data).hexdigest()
        assert len(body["trajectory"]) == report["input"]["decoded_frame_count"]
        assert [report["input"][k] for k in ("width","height")] == [width,height]
        record.update(frames=len(body["trajectory"]), decision=report["scientific_decision"]["model_status"],
                      rmse=report["evaluation"]["future_observed_rmse_rad"], runtime=report["runtime_s"],
                      resources=report["service_measurements"])
    else:
        record.update(detail=body["detail"])
    print(json.dumps(record), flush=True)
    assert res.status in allowed, record
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", action="store_true")
    args = parser.parse_args()
    sample = SAMPLE.read_bytes()
    small = (192, 144, 96, 19)
    portrait = (720, 1280, 362, 446)
    if args.container:
        first = submit("webm", sample, "video/webm", small)
        assert first["frames"] == 201 and first["rmse"] < .003
        for seconds in (5, 10):
            outcome = submit(f"portrait-{seconds}", (FOLDER/f"p{seconds}.mp4").read_bytes(),
                             "video/mp4", portrait, (200, 504) if seconds == 10 else (200,))
            if outcome["status"] == 504:
                print("::warning::10 s portrait exceeded the worker deadline. Release remains restricted.")
            else:
                assert outcome["frames"] == 30*seconds
    else:
        # Pad a valid MP4 with a legal free-space box, leaving timestamps and frames unchanged.
        clip = (FOLDER/"mp4-h264-720-30.mp4").read_bytes()
        extra = 32*1024**2 - len(clip)
        full = clip + struct.pack(">I4s", extra, b"free") + bytes(extra-8)
        submit("exactly-32-MiB", full, "video/mp4", (1280,720,642,97))
        submit("invalid-container", b"bad", "video/mp4", small, (415,))
        submit("invalid-codec", b"\x00\x00\x00\x18ftypisom", "video/mp4", small, (422,))
        submit("empty", b"", "video/mp4", small, (422,))
    submit("recovery", sample, "video/webm", small)
