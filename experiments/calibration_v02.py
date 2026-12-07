"""Independent synthetic clock, image geometry and metrology experiments."""

import argparse
import math
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.stats import binomtest

from physiq.calibration import apply_calibration, interpret_calibration, load_calibration
from physiq.inference import analyze
from physiq.io import write_csv, write_json
from physiq.physics import simulate
from physiq.reporting import digest, environment


SEED = 734021
CLOCK_ERRORS = (-.10, -.05, -.02, -.01, 0., .01, .02, .05, .10)
COVERAGE_TRIALS = 40


def _rmse(a, b) -> float:
    return float(np.sqrt(np.mean((np.asarray(a)-np.asarray(b))**2)))


def _angular_rows(t, angles):
    return [{"time_s": float(ti), "theta_rad": float(a)} for ti, a in zip(t, angles, strict=True)]


def _reference(t):
    solution = solve_ivp(lambda _, z: (z[1], -8.4*math.sin(z[0])-.17*z[1]),
                         (0., t[-1]), [1.12, -.21], t_eval=t, method="Radau", rtol=2e-11, atol=2e-12)
    if not solution.success:
        raise RuntimeError(solution.message)
    return solution.y[0]


def clock_sweep(t, physical, observed):
    original = analyze(t, observed, fixed_model="damped")
    base = original["parameters"]
    cases = []
    for error in CLOCK_ERRORS:
        factor = 1+error
        distorted = t*factor
        fit = analyze(distorted, observed, fixed_model="damped")
        pars = fit["parameters"]
        result = {"distortion": error, "status": fit["status"], "model": fit["forecast_model"]}
        cases.append(result)
        if not pars:
            continue
        start = fit["split_indices"][1]
        prediction = np.array(fit["prediction"])[start:]
        absolute = simulate("damped", t, **pars)[start:]
        c = load_calibration({"clock": {"recorded_duration_s": float(distorted[-1]),
            "reference_duration_s": float(t[-1]), "reference": "synthetic independent elapsed time",
            "relative_bound": .01}})
        rows, meta = apply_calibration(_angular_rows(distorted, observed), c)
        corrected = analyze([r["time_s"] for r in rows], observed, fixed_model="damped")
        corrected_calibration = interpret_calibration(corrected, rows, c, meta)
        interval_k = fit["uncertainty"]["k"]
        interval_c = fit["uncertainty"]["damping"]
        result.update(
            k=pars["k"], damping=pars["damping"], natural_frequency_rad_s=math.sqrt(pars["k"]),
            k_relative_to_scaling_law=pars["k"]/(base["k"]/factor**2)-1,
            damping_relative_to_scaling_law=pars["damping"]/(base["damping"]/factor)-1,
            frequency_relative_to_scaling_law=math.sqrt(pars["k"]/base["k"])*factor-1,
            k_interval=interval_k, k_interval_width=interval_k[1]-interval_k[0],
            damping_interval=interval_c, damping_interval_width=interval_c[1]-interval_c[0],
            k_interval_covers_physical=bool(interval_k[0] <= 8.4 <= interval_k[1]),
            same_frame_truth_rmse_rad=_rmse(prediction, physical[start:]),
            same_frame_measurement_rmse_rad=_rmse(prediction, observed[start:]),
            fixed_physical_time_truth_rmse_rad=_rmse(absolute, physical[start:]),
            known_ratio_corrected_parameters=corrected["parameters"],
            corrected_future_truth_rmse_rad=_rmse(corrected["prediction"][start:], physical[start:]),
            corrected_clock_sensitivity=corrected_calibration["clock_sensitivity"])
    return cases


def coverage_experiment():
    cases = []
    for seed in range(SEED+100, SEED+100+COVERAGE_TRIALS):
        rng = np.random.default_rng(seed)
        t = np.linspace(0, rng.uniform(8, 12), 220)
        k, amplitude, phase = rng.uniform(6.5, 11), rng.uniform(.17, .40), rng.uniform(-1, 1)
        physical_per_recorded = rng.uniform(.95, 1.05)
        sigma = rng.uniform(.003, .015)
        y = amplitude*np.cos(math.sqrt(k)*t+phase) + rng.normal(0, sigma, len(t))
        cfg = load_calibration({"clock": {"recorded_duration_s": 1., "reference_duration_s": 1.,
                               "reference": "assumed nominal scale +/-5 percent", "source": "assumed",
                               "relative_bound": .05}})
        rows, meta = apply_calibration(_angular_rows(t/physical_per_recorded, y), cfg)
        fit = analyze([r["time_s"] for r in rows], y, fixed_model="linear")
        enriched = interpret_calibration(fit, rows, cfg, meta)
        nominal = fit["uncertainty"]["k"]
        bounded = enriched["clock_sensitivity"].get("conditional_interval_envelopes", {}).get("k")
        cases.append({"seed": seed, "physical_seconds_per_recorded_second": physical_per_recorded,
                      "true_k": k, "noise_sd_rad": sigma, "status": fit["status"],
                      "local_interval": nominal, "bounded_envelope": bounded})
    summary = {}
    for label in ("local_interval", "bounded_envelope"):
        issued = [c for c in cases if c[label] is not None]
        hits = sum(c[label][0] <= c["true_k"] <= c[label][1] for c in issued)
        widths = [c[label][1]-c[label][0] for c in issued]
        wilson = binomtest(hits, len(issued)).proportion_ci(method="wilson") if issued else None
        summary[label] = {"issued": len(issued), "covered": hits, "total": len(cases),
                          "mean_width": float(np.mean(widths)) if widths else None,
                          "median_width": float(np.median(widths)) if widths else None,
                          "coverage_wilson_95": [wilson.low, wilson.high] if wilson else None}
    return {"design": "Linear analytic trajectories; one independent uniform correction factor per record. Fit uses only nominal times and angular observations.", "summary": summary, "cases": cases}


def geometry_experiment(t, physical):
    # The true planar radius is 100 px, representing an independently measured effective length of 0.8 m.
    x, y = 100*np.sin(physical), 100*np.cos(physical)
    pivot = [120., 35.]
    u, v = x+40, y-15  # lens center offset from pivot
    lens = 1+.14*(u*u+v*v)/100**2
    pivot_lens = 1+.14*(40**2+15**2)/100**2
    tilt = math.radians(35)
    perspective = 1/(1+x*math.sin(tilt)/460)
    roll = math.radians(4)
    depth = 1+.13*np.sin(2.2*t)
    patterns = {
        "planar_reference": (x, y, pivot, .008, .8),
        "pivot_x_plus_9px": (x, y, [pivot[0]+9, pivot[1]], .008, .8),
        "foreshortening_x_25pct": (.75*x, y, pivot, .008, .8),
        "pinhole_tilt_35deg": (x*math.cos(tilt)*perspective, y*perspective, pivot, .008, .8),
        "camera_roll_4deg": (x*math.cos(roll)+y*math.sin(roll), y*math.cos(roll)-x*math.sin(roll),
                             pivot, .008, .8),
        "off_center_radial_distortion": (u*lens-40*pivot_lens, v*lens+15*pivot_lens, pivot, .008, .8),
        "varying_out_of_plane_tilt": (x*np.cos(.55*np.sin(2.2*t))/depth, y/depth, pivot, .008, .8),
        "reference_distance_plus_10pct": (x, y, pivot, .0088, .8),
        "external_length_plus_10pct": (x, y, pivot, .008, .88),
    }
    results = {}
    for name, (u, v, nominal_pivot, scale, length) in patterns.items():
        px = u+pivot[0]
        py = v+pivot[1]
        angles = np.arctan2(px-nominal_pivot[0], py-nominal_pivot[1])
        cfg = load_calibration({"pivot_px": nominal_pivot, "geometry": "frontoparallel_assumed",
            "reference_distance_m": scale*50, "reference_distance_px": 50,
            "reference_distance_bound_m": .001, "reference_distance_bound_px": .3,
            "length_m": length, "length_source": "measured", "length_bound_m": .002,
            "clock": {"recorded_duration_s": 12., "reference_duration_s": 12.,
                      "relative_bound": .002, "reference": "independent synthetic timer"},
            "pivot_bound_px": 1. if name == "planar_reference" else None,
            "position_bound_px": .5 if name == "planar_reference" else None})
        raw = [dict(row, x_px=float(a), y_px=float(b)) for row, a, b in
               zip(_angular_rows(t, angles), px, py, strict=True)]
        rows, meta = apply_calibration(raw, cfg)
        fit = analyze(t, angles)
        interpreted = interpret_calibration(fit, rows, cfg, meta)
        start = fit["split_indices"][1]
        results[name] = dict(geometry=meta["geometry"], status=fit["status"],
            selected_model=fit["selected_model"], forecast_model=fit["forecast_model"],
            k=fit["parameters"].get("k"), image_angle_truth_rmse_rad=_rmse(angles, physical),
            center_x_m_truth_rmse=_rmse([r["x_m"] for r in rows], x*.008),
            future_physical_truth_rmse_rad=_rmse(fit["prediction"][start:], physical[start:]) if fit["forecast_model"] else None,
            future_image_rmse_rad=_rmse(fit["prediction"][start:], angles[start:]) if fit["forecast_model"] else None,
            derived=interpreted["derived"], coordinate_sensitivity=interpreted["coordinate_sensitivity"])
    return results


def run(out: Path) -> None:
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("Choose a fresh calibration experiment output directory.")
    out.mkdir(parents=True, exist_ok=True)
    t = np.arange(241)/20
    physical = _reference(t)
    observed = physical+np.random.default_rng(SEED).normal(0, .004, len(t))
    sweep = clock_sweep(t, physical, observed)
    coverage = coverage_experiment()
    geometry = geometry_experiment(t, physical)
    evaluated = [r for r in sweep if r.get("k") is not None]
    baseline = next(r for r in evaluated if r["distortion"] == 0.)
    max_relative_error = max(abs(r[key]) for r in evaluated for key in
        ("k_relative_to_scaling_law", "damping_relative_to_scaling_law", "frequency_relative_to_scaling_law"))
    max_rmse_change = max(abs(r["same_frame_truth_rmse_rad"]-baseline["same_frame_truth_rmse_rad"]) for r in evaluated)
    checks = dict(usable=len(evaluated), attempted=len(sweep), max_relative_scaling_error=max_relative_error,
                  max_same_frame_truth_rmse_change_rad=max_rmse_change,
                  scaling_target_met=len(evaluated) == 9 and max_relative_error <= .002,
                  forecast_invariance_target_met=len(evaluated) == 9 and max_rmse_change <= .0002)
    paths = ["physiq/calibration.py", "physiq/physics.py", "physiq/inference.py",
             "experiments/calibration_v02.py", "docs/CALIBRATION.md"]
    write_json(out/"summary.json", {"kind": "synthetic_controlled_experiment", "seed": SEED,
        "true_k": 8.4, "true_damping": .17, "environment": environment(),
        "source_sha256": {p: digest(Path(p)) for p in paths}, "checks": checks,
        "clock_sweep": sweep, "geometry": geometry, "clock_coverage": coverage})
    write_csv(out/"clock_sweep.csv", [{k: v for k, v in r.items() if not isinstance(v, (list, dict))} for r in sweep])
    from matplotlib.figure import Figure
    fig = Figure(figsize=(9, 4), layout="constrained")
    coeff, forecast = fig.subplots(1, 2)
    e = [100*r["distortion"] for r in evaluated]
    coeff.plot(e, [r["k"] for r in evaluated], "o-", label="Fitted k")
    coeff.axhline(8.4, color="gray", linestyle="--", label="Physical k")
    coeff.set(xlabel="Recorded clock stretch (%)", ylabel="Restoring coefficient (s⁻²)")
    forecast.plot(e, [r["fixed_physical_time_truth_rmse_rad"] for r in evaluated], "o-", label="Physical-time query")
    forecast.plot(e, [r["same_frame_truth_rmse_rad"] for r in evaluated], "s-", label="Same recorded frames")
    forecast.set(xlabel="Recorded clock stretch (%)", ylabel="Held-out angular RMSE (rad)")
    coeff.legend()
    forecast.legend()
    fig.savefig(out/"clock_sensitivity.png", dpi=150)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args().out)
