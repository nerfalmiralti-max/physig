"""Correlate browser errors and private service logs using the actual ASGI endpoint."""

import asyncio
import json
import logging
from pathlib import Path
import sys
import uuid

from backend import app as api

VIDEO = Path(__file__).resolve().parents[1] / "frontend/public/sample.webm"
ORIGIN = api.ORIGINS[0].encode()


async def submit(body=b"", *, receive=None, origin=ORIGIN, method="POST", headers=()):
    sent = []
    scope = {
        "type": "http", "method": method, "path": "/analyze",
        "query_string": b"pivot_x=0.5026178010471204&pivot_y=0.13286713286713286&private=USERSECRET",
        "headers": [(b"origin", origin), (b"content-type", b"video/webm"),
                    (b"x-request-id", b"USERSECRET"), (b"authorization", b"USERSECRET"), *headers],
    }

    async def upload():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        sent.append(message)

    await api.app(scope, receive or upload, send)
    return sent[0]["status"], dict(sent[0]["headers"]), sent[-1]["body"]


def events(caplog):
    return [json.loads(item.message) for item in caplog.records if item.name == "uvicorn.error.physiq"]


def test_preflight_and_private_failure_correlation(caplog):
    caplog.set_level(logging.INFO)
    headers = [(b"access-control-request-method", b"POST"), (b"access-control-request-headers", b"content-type")]
    status, response, _ = asyncio.run(submit(method="OPTIONS", headers=headers))
    assert status == 200 and response[b"access-control-allow-origin"] == ORIGIN
    status, response, _ = asyncio.run(submit(method="OPTIONS", headers=headers, origin=b"https://untrusted.invalid"))
    assert status == 400 and b"access-control-allow-origin" not in response
    ids = set()
    for _ in range(2):
        status, response, payload = asyncio.run(submit(b"USERSECRET"))
        assert status == 415 and json.loads(payload)["detail"]
        assert response[b"access-control-allow-origin"] == ORIGIN
        assert b"x-request-id" in response[b"access-control-expose-headers"].lower()
        request_id = response[b"x-request-id"].decode()
        ids.add(uuid.UUID(request_id))
        last = events(caplog)[-1]
        assert last["request_id"] == request_id and last["outcome"] == "invalid_video"
        assert last["bytes_received"] == 10 and last["elapsed_s"] >= 0
    assert len(ids) == 2
    assert "USERSECRET" not in caplog.text


def test_disconnect_after_upload_interrupts_worker_and_allows_retry(tmp_path, caplog, monkeypatch):
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(api.tempfile, "tempdir", str(tmp_path))
    uploaded = False

    async def receive():
        nonlocal uploaded
        if uploaded:
            return {"type": "http.disconnect"}
        uploaded = True
        return {"type": "http.request", "body": VIDEO.read_bytes(), "more_body": False}

    status, _, _ = asyncio.run(submit(receive=receive))
    assert status == 400
    last = events(caplog)[-1]
    assert last["outcome"] == "interrupted" and last["worker_exit"] != 0
    assert not list(tmp_path.iterdir())
    assert asyncio.run(submit())[0] == 422


def test_upload_deadline_and_internal_error_recover(tmp_path, caplog, monkeypatch):
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(api, "UPLOAD_SECONDS", .01)

    async def stalled():
        await asyncio.Event().wait()

    status, headers, _ = asyncio.run(submit(receive=stalled))
    assert status == 408 and headers[b"access-control-allow-origin"] == ORIGIN
    assert events(caplog)[-1]["outcome"] == "upload_timeout"
    with monkeypatch.context() as patch:
        patch.setattr(api.tempfile, "tempdir", str(tmp_path / "USERSECRET" / "missing"))
        status, headers, body = asyncio.run(submit())
        assert status == 500 and headers[b"access-control-allow-origin"] == ORIGIN
        assert headers[b"x-request-id"] and json.loads(body)["detail"]
        assert b"USERSECRET" not in body and "USERSECRET" not in caplog.text
    assert asyncio.run(submit())[0] == 422


def test_analysis_reports_sampled_combined_rss_and_scientific_state(caplog):
    caplog.set_level(logging.INFO)
    status, headers, body = asyncio.run(submit(VIDEO.read_bytes()))
    assert status == 200 and headers[b"access-control-allow-origin"] == ORIGIN
    report = json.loads(body)["report"]
    measurements = report["service_measurements"]
    if sys.platform.startswith(("linux", "win32")):
        assert measurements["combined_sampled_peak_rss_mib"] > measurements["worker_sampled_peak_rss_mib"] > 10
        assert measurements["parent_sampled_peak_rss_mib"] > 0
    assert report["input"]["decoded_frame_count"] == 201
    last = events(caplog)[-1]
    assert last["request_id"] == headers[b"x-request-id"].decode()
    assert last["worker_exit"] == 0 and last["decision"] == report["scientific_decision"]["model_status"]
    assert last["width"] == 192 and last["height"] == 144 and last["fps"] > 0
    assert last["decoded_frame_count"] == 201 and last["timing_source"] == report["input"]["timing_source"]
    assert last["bytes_received"] == VIDEO.stat().st_size
    assert report["input"]["sha256"] not in caplog.text and "USERSECRET" not in caplog.text


def test_web_export_matches_offline_science_without_discarded_images(tmp_path):
    from physiq.cli import parser, run
    status, _, data = asyncio.run(submit(VIDEO.read_bytes()))
    assert status == 200
    online = json.loads(data)["report"]
    out = tmp_path / "full"
    run(parser().parse_args(["analyze", str(VIDEO), "--pivot", "96", "19",
                             "--max-width", "480", "--out", str(out)]))
    offline = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert (out / "diagnostics.png").is_file()
    assert online["artifact_sha256"] == {"trajectory.csv": offline["artifact_sha256"]["trajectory.csv"]}
    for key in ("parameters", "scientific_decision", "uncertainty", "evaluation", "candidates", "reliability"):
        assert online[key] == offline[key]
