"""Audit regressions at the CLI boundary and across the held-out split."""

import csv
import json

import numpy as np
import pytest

from physiq.cli import main


def observation_file(path, future):
    t = np.arange(160) / 16
    angles = 0.15 * np.cos(3 * t)
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time_s", "theta_rad"])
        for i, (time, angle) in enumerate(zip(t, angles, strict=True)):
            writer.writerow([time, future(i, angle) if i >= 128 else angle])
    return path


@pytest.mark.parametrize(("future", "expected"), [
    (lambda i, angle: None, "unobserved"),
    (lambda i, angle: None if i > 128 else angle, "partial"),
    (lambda i, angle: angle + 1., "above_target"),
])
def test_cli_separates_model_fit_from_future_test(tmp_path, monkeypatch, capsys, future, expected):
    path = observation_file(tmp_path / "observed.csv", future)
    monkeypatch.setattr("sys.argv", ["physiq", "fit", str(path), "--fixed-model", "linear",
                                    "--out", str(tmp_path / "fit")])
    assert main() == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["status"] == "ok"
    assert summary["future_test_status"] == expected
    report = json.loads((tmp_path / "fit/report.json").read_text())
    assert report["evaluation"]["future_test_status"] == expected
    assert report["evaluation"]["future_frame_count"] == 32


def test_fit_never_overwrites_input_with_its_export(tmp_path, monkeypatch, capsys):
    source = observation_file(tmp_path / "trajectory.csv", lambda i, a: a)
    original = source.read_bytes()
    monkeypatch.setattr("sys.argv", ["physiq", "fit", str(source), "--out", str(tmp_path)])
    assert main() == 2
    assert source.read_bytes() == original
    assert "input" in json.loads(capsys.readouterr().err)["message"].lower()


def test_simulation_includes_requested_end_even_between_samples(tmp_path, monkeypatch):
    path = tmp_path / "simulation.csv"
    monkeypatch.setattr("sys.argv", ["physiq", "simulate", "--model", "linear", "--k", "4",
                                    "--theta0", "1", "--duration", ".26", "--hz", "10", "--out", str(path)])
    assert main() == 0
    with path.open() as f:
        rows = list(csv.DictReader(f))
    np.testing.assert_allclose([float(r["time_s"]) for r in rows], [0., .1, .2, .26])
    assert float(rows[-1]["simulation_rad"]) == pytest.approx(np.cos(.52))


def test_invalid_simulation_budget_fails_before_allocation(tmp_path, monkeypatch, capsys):
    path = tmp_path / "simulation.csv"
    monkeypatch.setattr("sys.argv", ["physiq", "simulate", "--model", "linear", "--k", "4",
                                    "--theta0", "1", "--duration", "1e300", "--hz", "1e300", "--out", str(path)])
    assert main() == 2
    assert json.loads(capsys.readouterr().err)["status"] == "error"
    assert not path.exists()
