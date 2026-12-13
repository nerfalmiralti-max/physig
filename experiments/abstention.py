"""Audit the frozen pendulum decision rules on synthetic development and locked cases."""

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from experiments.vision_v02 import measurement_rows, metrics, render
from physiq.analysis import analyze_rows
from physiq.io import artifact_stage, write_json
from physiq.reporting import digest, environment, future_errors
from physiq.vision import track_video


ROOT = Path(__file__).resolve().parents[1]
VIDEO = ("workshop", "low_contrast", "occlusion", "vibration")
ANGLES = ("conical", "coefficient_step", "clock_error")
SEEDS = {"development": range(726100, 726107), "locked": range(726200, 726221)}
STATES = {"supported_model": "accept", "ambiguous_models": "ambiguous",
          "unsupported_dynamics_suspected": "reject", "insufficient_observations": "reject",
          "optimization_failure": "reject"}


def matrix(rows: list[dict], *, physical: bool = False) -> dict:
    """Count all outcomes, including the forecasts retained after a veto."""
    result = {}
    for category in sorted({r["category"] for r in rows}):
        cases = [r for r in rows if r["category"] == category]
        counts = dict(accept=0, ambiguous=0, reject=0)
        forecasts = counts.copy()
        correct = 0
        for case in cases:
            outcome = STATES.get(case["state"])
            if outcome is None:
                raise ValueError(f"Unscored model status {case['state']}")
            if physical:
                interpretation = case["interpretation"]
                if interpretation in ("withheld", "geometry_compromised"):
                    outcome = "reject"
                elif interpretation not in ("hypothesis_conditional", "conditional_on_reference_and_geometry"):
                    raise ValueError(f"Unscored physical interpretation {interpretation}")
            counts[outcome] += 1
            forecasts[outcome] += int(bool(case["forecast_model"]))
            if outcome == "accept" and case["selected"] and case["selected"] == case["true_model"]:
                correct += 1
        result[category] = dict(n=len(cases), **counts, forecasts=forecasts, correct_equation=correct,
                                states=dict(Counter(r["state"] for r in cases)))
    return result


def signature() -> dict:
    files = ["docs/ABSTENTION_PROTOCOL.md", "experiments/abstention.py", "experiments/vision_v02.py",
             "configs/vision_v02.json", "physiq/models/bob_svm.json",
             *(f"physiq/{name}.py" for name in ("analysis", "calibration", "physics", "inference",
                                                "reliability", "vision", "tracker", "scene_quality",
                                                "reporting", "io"))]
    return {name: digest(ROOT / name) for name in files}


def synthetic_angles(seed: int, family: str) -> list[dict]:
    rng = np.random.default_rng(seed)
    k, amplitude = rng.uniform(7, 12), rng.uniform(.35, .75)
    t = np.arange(240)/24
    omega = math.sqrt(k)
    if family == "conical":
        x = np.sin(amplitude)*np.cos(math.sqrt(k/math.cos(amplitude))*t)
        y = math.cos(amplitude)
        angle, radius = np.arctan2(x, y), np.hypot(x, y)
    else:
        angle = amplitude*np.cos(omega*t)
        radius = np.ones_like(angle)
        if family == "coefficient_step":
            tau, new_omega = 4.5, math.sqrt(1.8*k)
            a = amplitude*math.cos(omega*tau)
            v = -amplitude*omega*math.sin(omega*tau)
            phase = new_omega*(t[t >= tau]-tau)
            angle[t >= tau] = a*np.cos(phase) + v/new_omega*np.sin(phase)
        elif family == "clock_error":
            t *= 1.05
        else:
            raise ValueError(f"Unknown angle family {family}")
    angle += rng.normal(0, .002, len(t))
    return [dict(frame_index=i, time_s=float(s), theta_rad=float(a),
                 x_px=120+90*r*math.sin(a), y_px=20+90*r*math.cos(a))
            for i, (s, a, r) in enumerate(zip(t, angle, radius, strict=True))]


def evaluate(seed: int, family: str, config: dict, folder: Path) -> dict:
    result = dict(seed=seed, family=family, true_model=None, category="unsafe")
    if family in VIDEO:
        clip = folder / f"{seed}.avi"
        settings, truth = render(clip, config, dict(profile=family, seed=seed, width=240, height=160))
        meta, rows = track_video(clip, tuple(settings["pivot_px"]), method="learned", reliability=True)
        recorded, reference = settings["recorded_duration_s"], settings["reference_duration_s"]
        result.update(video_sha256=digest(clip), true_model=settings["model"],
                      category="unsafe" if family == "vibration" else "supported")
    else:
        rows = synthetic_angles(seed, family)
        meta = {"pivot_px": [120, 20]}
        recorded = reference = rows[-1]["time_s"]
        if family == "clock_error":
            result["true_model"] = "linear"
    calibration = dict(geometry="frontoparallel_assumed",
                       clock=dict(recorded_duration_s=recorded, reference_duration_s=reference,
                                  reference="Synthetic reference clock"))
    _, fit = analyze_rows(rows, meta, calibration=calibration)
    decision = fit["scientific_decision"]
    result.update(state=decision["model_status"], interpretation=decision["physical_interpretation"],
                  reason=decision["reason"], selected=decision["model"], forecast_model=fit["forecast_model"],
                  geometry=decision["geometry"], clock=decision["clock"],
                  residual_diagnostics=fit["reliability"]["diagnostics"])
    if family in VIDEO:
        result["tracking"] = metrics(measurement_rows(rows, truth, config["localization_tolerance_native_px"]))
        errors = future_errors([r["theta_truth_rad"] for r in truth], fit["prediction"], fit["split_indices"][1])
        result["future_truth_rmse_rad"] = errors["future_observed_rmse_rad"]
    return result


def historical(split: str) -> dict:
    base = ROOT / "artifacts"
    folder = base / f"reliability-v02-{split}"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    dev = json.loads((base / "reliability-v02-development/manifest.json").read_text(encoding="utf8"))
    if manifest["split"] != split or manifest["frozen_signature"] != dev["frozen_signature"]:
        raise ValueError("The historical manifests disagree.")
    path = folder / "cases.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    first = manifest["config"][split+"_seed_start"]
    n = 52 if split == "development" else 300
    if [int(row["seed"]) for row in rows] != list(range(first, first+n)):
        raise ValueError("Unexpected historical seed sequence.")
    return {"csv_sha256": digest(path), "model": matrix(rows)}


def run(split: str, out: Path, lock: Path | None) -> None:
    frozen = signature()
    if split == "locked":
        dev = json.loads(lock.read_text(encoding="utf8")) if lock else {}
        if dev.get("split") != "development" or dev.get("signature") != frozen:
            raise ValueError("Locked evaluation requires the matching development lock.")
    config = json.loads((ROOT / "configs/vision_v02.json").read_text(encoding="utf8"))
    cv2.setNumThreads(1)
    with artifact_stage(out, directory=True) as stage, TemporaryDirectory() as tmp:
        families = VIDEO + ANGLES
        cases = [evaluate(seed, families[i % len(families)], config, Path(tmp))
                 for i, seed in enumerate(SEEDS[split])]
        if signature() != frozen:
            raise ValueError("Source files changed during evaluation.")
        write_json(stage / "cases.json", cases)
        write_json(stage / "summary.json", dict(historical=historical(split), model=matrix(cases),
                                                physical=matrix(cases, physical=True)))
        write_json(stage / "manifest.json", dict(split=split, signature=frozen, environment=environment(),
                                                 development_sha256=digest(lock) if lock else None,
                                                 cases_sha256=digest(stage / "cases.json")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SEEDS, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--lock", type=Path)
    args = parser.parse_args()
    run(args.split, args.out, args.lock)
