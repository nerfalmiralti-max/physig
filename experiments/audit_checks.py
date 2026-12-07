"""Run as python -m experiments.audit_checks --out artifacts/audit_checks.json."""

import argparse
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from physiq.inference import analyze
from physiq.io import write_json
from physiq.reporting import digest, future_errors
from physiq.synthetic import reference
from physiq.tracker import MODEL_PATH, BobDetector, _training_samples


def run() -> dict:
    # New analytic reference and controlled clock/projection perturbations.
    t = np.arange(241) / 20
    k = 9.
    theta = reference("ideal", t, k, 0., 1.25)
    rng = np.random.default_rng(7721)
    noisy = theta + rng.normal(0., .003, len(t))
    clean_fit = analyze(t, noisy)
    cases = {}
    for label, clock, obs in (("baseline", t, noisy), ("slow_clock", 1.05 * t, noisy),
                              ("foreshortened_x", t, np.arctan2(.75 * np.sin(noisy), np.cos(noisy)))):
        fit = clean_fit if label == "baseline" else analyze(clock, obs)
        end = fit["split_indices"][1]
        cases[label] = {"status": fit["status"], "selected_model": fit["selected_model"],
                        "forecast_model": fit["forecast_model"], "k": fit["parameters"].get("k"),
                        "k_conditional_interval": fit["uncertainty"]["k"],
                        "warnings": fit["warnings"],
                        "future_error_against_measurement": future_errors(obs, fit["prediction"], end),
                        "future_error_against_physical_angle": future_errors(theta, fit["prediction"], end)}
    end = clean_fit["split_indices"][1]
    altered = noisy.copy()
    altered[end:] += .60
    shifted_fit = analyze(t, altered)
    frozen = ("selected_model", "parameters", "prediction", "uncertainty", "candidates")
    leakage = {"same_estimates_after_heldout_shift": {key: clean_fit[key] == shifted_fit[key] for key in frozen},
               "shift_rad": .60, "heldout_start_index": end,
               "before": future_errors(noisy, clean_fit["prediction"], end),
               "after": future_errors(altered, shifted_fit["prediction"], end)}

    # The null permutes held-out labels. This tests same-generator discrimination
    # separately from video localization and does not retrain or modify weights.
    x, labels = _training_samples(90017, 1000)
    detector = BobDetector()
    scores = x @ detector.weights + detector.bias
    ranks = rankdata(scores)
    n_pos, n_neg = int(sum(labels > 0)), int(sum(labels < 0))
    def auc(y: np.ndarray) -> float:
        return float((sum(ranks[y > 0]) - n_pos*(n_pos+1)/2) / (n_pos*n_neg))
    rng = np.random.default_rng(10021)
    null_aucs = [auc(rng.permutation(labels)) for _ in range(199)]
    learned = {"test": "balanced new patches from training generator; label permutation null",
               "seed": 90017, "positive": n_pos, "negative": n_neg,
               "model_sha256": digest(MODEL_PATH), "auc": auc(labels),
               "accuracy_at_trained_boundary": float(np.mean((scores > 0) == (labels > 0))),
               "permutations": 199, "permutation_seed": 10021,
               "null_auc_median": float(np.median(null_aucs)),
               "null_auc_95th_percentile": float(np.percentile(null_aucs, 95))}
    return {"synthetic_only": True, "true_k": k, "angle_noise_seed": 7721,
            "clock_stretch": 1.05, "expected_k_under_stretched_clock": k / 1.05**2,
            "projection_x_scale": .75, "calibration": cases, "leakage": leakage,
            "learned_patch_discrimination": learned}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    write_json(parser.parse_args().out, run())
