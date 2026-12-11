"""HTTP interface checks using the same raw file body sent by the browser."""

import asyncio
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
QUERY = b"pivot_x=0.5026178010471204&pivot_y=0.13286713286713286"


async def exchange(app, query=QUERY, body=b"", headers=(), method="POST", path="/analyze"):
    messages = []
    scope = {"type": "http", "method": method, "scheme": "http", "path": path,
             "root_path": "", "query_string": query, "headers": list(headers),
             "http_version": "1.1", "server": ("localhost", 8000)}

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(event):
        messages.append(event)

    await app(scope, receive, send)
    return messages[0], messages[-1]["body"]


def test_real_upload_matches_scientific_engine():
    from backend.app import app
    media = (ROOT / "artifacts/demo.avi").read_bytes()
    start, payload = asyncio.run(exchange(app, QUERY + b"&expected_width=192&expected_height=144",
                                          media, [(b"content-type", b"video/avi")]))
    assert start["status"] == 200, payload
    data = json.loads(payload)
    report = data["report"]
    assert report["service_measurements"]["worker_elapsed_s"] > 0
    peak = report["service_measurements"]["worker_peak_rss_mib"]
    if sys.platform.startswith("linux"):
        assert peak > 0
    else:
        assert peak is None
    assert report["input"]["sha256"] == hashlib.sha256(media).hexdigest()
    assert report["input"]["pivot_px"] == pytest.approx([96, 19])
    assert report["input"]["method"] == "learned"
    assert len(data["trajectory"]) == report["input"]["decoded_frame_count"] == 201
    assert report["evaluation"]["future_observed_count"] > 0
    assert report["scientific_decision"]
    assert data["trajectory"][-1]["segment"] == "future"
    assert isinstance(data["trajectory"][-1]["simulation_rad"], float)


@pytest.mark.parametrize(("query", "media", "body", "extra", "status"), [
    (b"pivot_x=nan&pivot_y=0", b"video/mp4", b"clip", [], 422),
    (QUERY, b"text/plain", b"clip", [], 415),
    (QUERY, b"video/mp4", b"", [], 422),
    (QUERY, b"video/mp4", b"clip", [(b"content-length", b"40000000")], 413),
    (QUERY, b"video/mp4", b"clip", [(b"origin", b"https://unknown.example")], 403),
    (QUERY, b"video/mp4", b"not a container", [], 415),
])
def test_upload_rejections(query, media, body, extra, status):
    from backend.app import app
    result, payload = asyncio.run(exchange(app, query, body, [(b"content-type", media), *extra]))
    assert result["status"] == status, payload
    assert json.loads(payload)["detail"]


def test_dimension_mismatch_and_recovery():
    from backend.app import app
    media = (ROOT / "artifacts/demo.avi").read_bytes()
    headers = [(b"content-type", b"application/octet-stream")]
    result, payload = asyncio.run(exchange(app, QUERY + b"&expected_width=144&expected_height=192",
                                            media, headers))
    assert result["status"] == 422 and "dimension" in json.loads(payload)["detail"].lower()
    result, payload = asyncio.run(exchange(app, method="GET", path="/health"))
    assert result["status"] == 200 and json.loads(payload)["status"] == "ok"


def test_concurrent_upload_is_rejected_while_health_remains_available():
    from backend.app import app

    async def scenario():
        waiting, finish = asyncio.Event(), asyncio.Event()
        scope = {"type": "http", "method": "POST", "scheme": "http", "path": "/analyze",
                 "query_string": QUERY, "headers": [(b"content-type", b"video/avi")]}
        events = []

        async def receive():
            waiting.set()
            await finish.wait()
            return {"type": "http.disconnect"}

        async def send(event):
            events.append(event)

        first = asyncio.create_task(app(scope, receive, send))
        try:
            await asyncio.wait_for(waiting.wait(), timeout=3)
            busy, _ = await exchange(app, body=b"clip", headers=scope["headers"])
            assert busy["status"] == 429
            health, _ = await exchange(app, method="GET", path="/health")
            assert health["status"] == 200
        finally:
            finish.set()
            await first
        assert events[0]["status"] == 400
        retried, _ = await exchange(app, body=b"", headers=scope["headers"])
        assert retried["status"] == 422

    asyncio.run(scenario())


def test_decode_timeout_releases_private_files_and_slot(tmp_path, monkeypatch):
    from backend import app as service
    monkeypatch.setattr(service.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(service, "PROCESS_SECONDS", 0.001)
    clip = (ROOT / "artifacts/demo.avi").read_bytes()
    result, _ = asyncio.run(exchange(service.app, body=clip, headers=[(b"content-type", b"video/avi")]))
    assert result["status"] == 504
    assert list(tmp_path.iterdir()) == []
    retried, _ = asyncio.run(exchange(service.app, body=b"", headers=[(b"content-type", b"video/avi")]))
    assert retried["status"] == 422
