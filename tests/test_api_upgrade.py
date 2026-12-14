"""Service admission, diagnostics and physical references over the real ASGI boundary."""

import asyncio
import hashlib
import json
import logging
import math
from pathlib import Path
import subprocess
import sys

import pytest

from backend import app as api
from experiments.tracking_shift_probe import render


ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "frontend/public/sample.webm"
QUERY = b"pivot_x=0.5026178010471204&pivot_y=0.13286713286713286"
LARGE_ANGLE = b"pivot_x=0.5022421524663677&pivot_y=0.12269938650306748"
CALIBRATION = b"x-physiq-calibration"
CLOCK = {"source": "independent", "reference": "separate timer", "recorded_duration_s": 5,
         "reference_duration_s": 5.1, "relative_bound": .001}


async def call(body=b"", query=QUERY, headers=(), method="POST", receive=None):
    messages = []
    scope = {"type": "http", "method": method, "path": "/health" if method == "GET" else "/analyze",
             "query_string": query, "headers": [(b"origin", api.ORIGINS[0].encode()),
                                                (b"content-type", b"video/webm"), *headers]}

    async def upload():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        messages.append(message)

    await api.app(scope, receive or upload, send)
    start, raw = messages[0], messages[-1]["body"]
    return start["status"], dict(start["headers"]), json.loads(raw) if method != "OPTIONS" else raw


def test_shared_upload_budget_expires_and_never_spends_a_busy_slot(monkeypatch):
    now = [2.]
    monkeypatch.setattr(api, "budget", api.UploadBudget(2, 60, lambda: now[0]))

    async def exercise():
        async with api.slot:
            assert (await call())[0] == 429
        assert (await call(query=QUERY+b"&method=unsupported"))[0] == 422
        for _ in range(2):
            assert (await call(b"invalid"))[0] == 415
        now[0] += 10.5
        status, headers, data = await call(b"invalid")
        assert status == 429 and headers[b"retry-after"] == b"50"
        assert headers[b"x-request-id"] and "limit" in data["detail"]
        assert (await call(method="GET"))[2]["busy"] is False
        now[0] = 62.
        assert (await call(b"invalid"))[0] == 415

    asyncio.run(exercise())


def events(caplog):
    return [json.loads(item.message) for item in caplog.records if item.name == "uvicorn.error.physiq"]


def test_health_revision_is_validated_and_model_ids_match_artifacts(monkeypatch):
    monkeypatch.setenv("PHYSIQ_REVISION", "4bc35a0")
    monkeypatch.setenv("RENDER_GIT_COMMIT", "PRIVATE_TOKEN")
    status, _, body = asyncio.run(call(method="GET"))
    assert status == 200 and body["backend_revision"] == "4bc35a0"
    for method, name in (("learned", "bob_svm.json"), ("nut", "nut_v1.json")):
        path = ROOT / "physiq/models" / name
        assert body["model_sha256"][method] == hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.delenv("PHYSIQ_REVISION")
    assert asyncio.run(call(method="GET"))[2]["backend_revision"] is None
    monkeypatch.setenv("RENDER_GIT_COMMIT", "a" * 40)
    assert asyncio.run(call(method="GET"))[2]["backend_revision"] == "a" * 40


def test_busy_worker_accepts_health_and_cancellation_cleans_then_retries(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(api.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("PHYSIQ_SEARCH", "global")
    caplog.set_level(logging.INFO)

    async def scenario():
        running = asyncio.Event()
        sent = False

        async def receive():
            nonlocal sent
            if sent:
                running.set()
                await asyncio.Event().wait()
            sent = True
            return {"type": "http.request", "body": VIDEO.read_bytes(), "more_body": False}

        first = asyncio.create_task(call(receive=receive))
        try:
            await asyncio.wait_for(running.wait(), timeout=5)
            status, _, health = await asyncio.wait_for(call(method="GET"), timeout=1)
            assert status == 200 and health["busy"] and health["search"] == "global"
            status, headers, _ = await call()
            assert status == 429 and int(headers[b"retry-after"]) > 0
        finally:
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
        assert events(caplog)[-1]["worker_exit"] != 0
        assert list(tmp_path.iterdir()) == []
        assert (await call(method="GET"))[2]["busy"] is False
        return await call(VIDEO.read_bytes())

    status, headers, payload = asyncio.run(scenario())
    assert status == 200 and list(tmp_path.iterdir()) == []
    report = payload["report"]
    last = events(caplog)[-1]
    assert last["request_id"] == headers[b"x-request-id"].decode()
    assert last["model_sha256"] == report["input"]["model_sha256"]
    assert last["tracking_coverage"] == sum(row["theta_rad"] is not None for row in payload["trajectory"]) / 201
    assert last["worker_stage"] == "complete"
    metrics = report["service_measurements"]
    for stage in ("imports", "probe", "tracking", "calibration_fit_assessment", "export"):
        assert metrics["stage_wall_s"][stage] > 0 and metrics["stage_cpu_s"][stage] >= 0
    assert metrics["stage_wall_s"] == last["stage_wall_s"]
    assert metrics["tracking_coverage"] == last["tracking_coverage"]


def test_probe_rejection_traces_stage_without_leaking_measurements(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(api.tempfile, "tempdir", str(tmp_path))
    caplog.set_level(logging.INFO)
    status, _, error = asyncio.run(call(VIDEO.read_bytes(), QUERY + b"&expected_width=10&expected_height=15",
                                       [(CALIBRATION, json.dumps({"clock": CLOCK}).encode())]))
    assert status == 422 and "dimension" in error["detail"].lower()
    assert events(caplog)[-1]["worker_stage"] == "probe"
    assert "separate timer" not in caplog.text and list(tmp_path.iterdir()) == []


@pytest.mark.skipif(not sys.platform.startswith(("linux", "win32")), reason="RSS sampling unavailable")
def test_worker_memory_trip_terminates_process_and_releases_files(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(api.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(api, "WORKER_RSS_MIB", .001, raising=False)
    caplog.set_level(logging.INFO)
    status, _, _ = asyncio.run(call(VIDEO.read_bytes()))
    assert status == 503 and events(caplog)[-1]["outcome"] == "memory_limit"
    assert events(caplog)[-1]["worker_exit"] != 0
    assert not list(tmp_path.iterdir()) and not api.slot.locked()


def test_nut_method_uses_its_own_learned_artifact(tmp_path):
    video = tmp_path / "nut.avi"
    render(video, "metal_nut_proxy")
    status, _, payload = asyncio.run(call(video.read_bytes(), LARGE_ANGLE + b"&method=nut"))
    assert status == 200
    info = payload["report"]["input"]
    assert info["method"] == "nut"
    assert info["model_sha256"] == hashlib.sha256((ROOT / "physiq/models/nut_v1.json").read_bytes()).hexdigest()
    assert sum(r["theta_rad"] is not None for r in payload["trajectory"]) >= 90


@pytest.mark.parametrize("query,headers", [
    (QUERY + b"&pivot_x=1", []),
    (QUERY + b"&method=classical", []),
    (QUERY + b"&method=learned&method=nut", []),
    (QUERY, [(CALIBRATION, b"{}"), (CALIBRATION, b"{}")]),
    (QUERY, [(CALIBRATION, b'{"length_m":1,"length_m":2}')]),
    (QUERY, [(CALIBRATION, b'{"length_m":1,"length_bound_m":1}')]),
    (QUERY, [(CALIBRATION, b'{"length_source":"measured"}')]),
    (QUERY, [(CALIBRATION, b'{"length_m":true}')]),
    (QUERY, [(CALIBRATION, b'{"clock":{"source":"independent"}}')]),
    (QUERY, [(CALIBRATION, json.dumps({"clock": {**CLOCK, "reference_duration_s": 1e200}}).encode())]),
    (QUERY, [(CALIBRATION, json.dumps({"clock": {**CLOCK, "relative_bound": 1}}).encode())]),
    (QUERY, [(CALIBRATION, b'{"reference_distance_px":100}')]),
    (QUERY, [(CALIBRATION, b'{"meters_per_pixel":1e-300}')]),
    (QUERY, [(CALIBRATION, b'{"vertical_rad":1e999}')]),
    (QUERY, [(CALIBRATION, b'{"vertical_rad":NaN}')]),
    (QUERY, [(CALIBRATION, b'{"vertical_bound_rad":0.1}')]),
    (QUERY, [(CALIBRATION, b'{"geometry":["violated"]}')]),
    (QUERY, [(CALIBRATION, b'{"geometry":{"state":"unverified"}}')]),
    (QUERY, [(CALIBRATION, b'{"clock":[]}')]),
    (QUERY, [(CALIBRATION, b'{"gravity_reference":{"reference":"test","value_m_s2":[]}}')]),
    (QUERY, [(CALIBRATION, b'{"length_m":{},"length_source":"measured"}')]),
    (QUERY, [(CALIBRATION, b'{"release_method":"USERSECRET"}')]),
    (QUERY, [(CALIBRATION, b'{"pivot_px":[1,2]}')]),
    (QUERY, [(CALIBRATION, b'{"fixed_model":"ideal"}')]),
    (QUERY, [(CALIBRATION, b'"../../USERSECRET"')]),
    (QUERY, [(CALIBRATION, b"[" * 1500)]),
    (QUERY, [(CALIBRATION, b" " * 4096 + b"{}")]),
])
def test_rejects_ambiguous_or_unsafe_options_before_reading_upload(query, headers, caplog):
    caplog.set_level(logging.INFO)
    status, _, payload = asyncio.run(call(b"USERSECRET", query, headers))
    assert status == 422 and events(caplog)[-1]["bytes_received"] == 0
    assert "USERSECRET" not in payload["detail"] and "USERSECRET" not in caplog.text


def test_allowed_origins_can_send_calibration_without_opening_other_headers():
    preflight = [(b"access-control-request-method", b"POST")]
    for name, want in [(CALIBRATION, 200), (b"x-unrelated", 400)]:
        headers = [*preflight, (b"access-control-request-headers", name)]
        assert asyncio.run(call(headers=headers, method="OPTIONS"))[0] == want


def test_worker_rejects_malformed_private_calibration_before_decoder(tmp_path):
    (tmp_path / "measurements.json").write_text('{"clock":["USERSECRET"]}', encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "backend.worker", str(tmp_path / "upload.mp4"), ".5", ".1"],
                            cwd=ROOT, capture_output=True, timeout=45)
    assert result.returncode == 2
    assert json.loads((tmp_path / "probe.json").read_text())["worker_stage"] == "measurements"
    error = json.loads((tmp_path / "error.json").read_text())
    assert "measurement" in error["detail"].lower() and "USERSECRET" not in error["detail"]


def test_vertical_correction_preserves_continuity_across_image_wraps_and_resets_after_a_gap():
    from backend.measurements import correct_vertical

    rows = [{"theta_rad": theta} for theta in (3., 3.2, None, -3.)]
    correct_vertical(rows, -3.1)
    assert rows[0]["theta_rad"] == pytest.approx(6.1 - math.tau)
    assert rows[1]["theta_rad"] - rows[0]["theta_rad"] == pytest.approx(.2)
    assert rows[2]["theta_rad"] is None and rows[3]["theta_rad"] == pytest.approx(.1)


def test_duration_reference_cannot_repair_missing_frame_times():
    from backend.measurements import describe_references

    summary = {"warnings": [], "timing": {"fallback_frames": 1},
               "derived": {"gravity_m_s2": {"value": 9.8, "reference_origin": "measured"}}}
    fit = {"calibration": summary, "scientific_decision": {}}
    describe_references([], fit, {"clock": CLOCK, "gravity_reference": {"value_m_s2": 9.8}})
    assert summary["derived"]["gravity_m_s2"] is None and summary["gravity_comparison"] is None
    assert fit["scientific_decision"]["physical_interpretation"] == "withheld"


def test_calibrated_large_angle_clock_vertical_length_and_independent_comparison(tmp_path, caplog):
    video = tmp_path / "large.avi"
    render(video, "large_angle")
    caplog.set_level(logging.INFO)
    measurements = {"length_m": 1.1, "length_source": "measured", "length_bound_m": .002,
                    "clock": CLOCK, "geometry": "frontoparallel_assumed",
                    "reference_distance_m": .5, "reference_distance_px": 50,
                    "reference_distance_bound_m": .001, "reference_distance_bound_px": 1,
                    "vertical_rad": .0005, "vertical_bound_rad": .001,
                    "pivot_bound_px": .3, "position_bound_px": .6,
                    "initial_angle_rad": .1, "release_method": "manual",
                    "gravity_reference": {"value_m_s2": 9.8, "bound_m_s2": .01, "reference": "local survey"}}
    status, _, data = asyncio.run(call(video.read_bytes(), LARGE_ANGLE,
                                      [(CALIBRATION, json.dumps(measurements).encode())]))
    assert status == 200
    report, rows = data["report"], data["trajectory"]
    assert rows[-1]["recorded_time_s"] == 5 and rows[-1]["time_s"] == pytest.approx(5.1)
    obs = rows[0]
    assert obs["theta_rad"] == pytest.approx(obs["theta_raw_rad"] - .0005)
    assert obs["x_m"] == pytest.approx(.01 * (obs["x_px"] - 112))
    assert obs["vertical_and_image_bound_rad"] == pytest.approx(.001 + math.asin(.9 / obs["radius_px"]))
    assert report["input"]["measurements"] == measurements
    assert report["scientific_decision"]["model_status"] == "supported_model"
    assert report["parameters"]["theta0"] == pytest.approx(1.32, abs=.02)
    assert report["parameters"]["k"] == pytest.approx(9 / 1.02**2, rel=.01)
    calibration = report["calibration"]
    low, high = report["reliability"]["intervals"]["k"]
    gravity = calibration["derived"]["gravity_m_s2"]
    assert calibration["derived"]["length_m"] is None
    assert gravity["value"] == pytest.approx(report["parameters"]["k"] * 1.1)
    assert gravity["range"] == pytest.approx([low * 1.098 / 1.001**2, high * 1.102 / .999**2])
    contrast = calibration["gravity_comparison"]
    assert contrast["difference_m_s2"] == pytest.approx(gravity["value"] - 9.8)
    assert contrast["difference_range_m_s2"] == pytest.approx([gravity["range"][0] - 9.81,
                                                             gravity["range"][1] - 9.79])
    assert "separate timer" not in caplog.text and "local survey" not in caplog.text


def test_ambiguous_motion_retains_forecast_but_withholds_gravity():
    measurements = {"length_m": 1, "length_source": "measured", "geometry": "frontoparallel_assumed",
                    "clock": {**CLOCK, "reference_duration_s": 5},
                    "gravity_reference": {"value_m_s2": 9.8, "reference": "independent estimate"}}
    status, _, data = asyncio.run(call(VIDEO.read_bytes(), headers=[(CALIBRATION, json.dumps(measurements).encode())]))
    report = data["report"]
    assert status == 200 and report["scientific_decision"]["clock"] == "externally_referenced"
    assert report["scientific_decision"]["model_status"] == "ambiguous_models"
    assert report["scientific_decision"]["forecast_available"] is True
    assert report["calibration"]["derived"]["gravity_m_s2"] is None
    assert report["calibration"]["gravity_comparison"] is None
