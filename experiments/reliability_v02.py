"""Locked paired trajectory evaluation. Run with python -m experiments.reliability_v02 --help."""

import argparse
from collections import Counter
import ctypes
import itertools
import json
import math
from pathlib import Path
import sys
from time import perf_counter, process_time

import numpy as np
from scipy.integrate import solve_ivp
from scipy.special import ellipj, ellipk

from physiq.inference import LOWER, PARAMETERS, UPPER, _harmonic_seed, _noise_scale, analyze
from physiq.io import write_csv, write_json
from physiq.physics import simulate
from physiq.reliability import _refit, assess
from physiq.reporting import digest, environment, future_errors


ROOT = Path(__file__).resolve().parents[1]


def jobs(cfg, split):
    seed = cfg[split + "_seed_start"]
    development = split == "development"
    repeats = 1 if development else cfg["replicates_per_supported_cell"]
    for model, noise, seconds, rep in itertools.product(
            cfg["models"], cfg["noise_profiles"], cfg["duration_seconds"], range(repeats)):
        yield seed, model, noise, seconds, rep, "supported"
        seed += 1
    for category, key in (("unsupported", "unsupported"), ("calibration", "calibration")):
        for family in cfg[key + "_families"]:
            for rep in range(2 if development else cfg[key + "_replicates"]):
                noise = cfg["noise_profiles"][rep % len(cfg["noise_profiles"])]
                seconds = cfg["duration_seconds"][1 + (rep // 2) % 2]
                yield seed, family, noise, seconds, rep, category
                seed += 1


def scenario(seed, family, noise, seconds, rep, category):
    rng = np.random.default_rng(seed)
    rate = int(rng.choice([16, 24, 32]))
    steps = np.r_[0., rng.uniform(.82, 1.18, round(seconds * rate) - 1)]
    t = np.cumsum(steps) * seconds / steps.sum()
    k = rng.uniform(5., 19.)
    amp = rng.uniform(.09, .3) if rep % 4 == 0 else rng.uniform(.55, 1.65)
    if category == "unsupported":
        amp = rng.uniform(.45, 1.45)
    c = rng.uniform(.045, .32)
    omega = math.sqrt(k)
    phase = rng.uniform(-.7, .7)
    strength = rng.uniform(.35, 1.)
    model = "ideal" if category == "calibration" else family
    length_amplitude = .18 * strength
    length_frequency = .72 * omega
    pulse_centres = seconds * np.array([.29, .57, .73])
    if model == "linear":
        truth = amp * np.cos(omega * t + phase)
    elif model == "ideal":
        m = math.sin(amp / 2)**2
        sn = ellipj(ellipk(m) - omega*t, m)[0]
        truth = 2 * np.arcsin(math.sin(amp / 2) * sn)
    elif model == "nonpendulum":
        truth = amp * (np.cos(omega*t + phase) + .25 * strength * np.sin(1.7*omega*t))
    else:
        def rhs(time, state):
            theta, vel = state
            acceleration = -k * math.sin(theta)
            if model == "damped":
                acceleration -= c * vel
            elif model == "forced":
                acceleration += strength * .45 * k * math.cos(.83*omega*time + phase)
            elif model == "variable_length":
                ratio = 1 + length_amplitude * math.sin(length_frequency*time)
                derivative = length_amplitude * length_frequency * math.cos(length_frequency*time)
                acceleration = acceleration / ratio - 2 * derivative / ratio * vel
            elif model == "quadratic_drag":
                acceleration -= .36 * strength * abs(vel)*vel
            elif model == "moving_pivot":
                acceleration += .35 * strength * k * math.sin(.76*omega*time) * math.cos(theta)
            elif model == "impulses":
                acceleration += strength * k * sum(sign * math.exp(-.5*((time-center)/.055)**2)
                                                    for sign, center in zip((1, -1, 1), pulse_centres))
            else:
                raise ValueError(model)
            return vel, acceleration

        solution = solve_ivp(rhs, (0, t[-1]), (amp, 0), t_eval=t, method="RK45",
                             max_step=.035 if model == "impulses" else np.inf, rtol=3e-9, atol=1e-10)
        if not solution.success:
            raise RuntimeError(solution.message)
        truth = solution.y[0]
    clock_ratio = rng.uniform(.94, 1.06) if family == "clock_error" else 1.
    projection = rng.uniform(.65, .89) if family == "projection_error" else 1.
    observed = np.arctan2(projection*np.sin(truth), np.cos(truth)) if projection != 1. else truth.copy()
    sigma = {"white_low": .004, "white_high": .035, "correlated": .023,
             "heterogeneous_outliers": .015}[noise]
    error = rng.normal(0, sigma, len(t))
    if noise == "correlated":
        for i in range(1, len(error)):
            error[i] = .80 * error[i-1] + .60 * error[i]
    elif noise == "heterogeneous_outliers":
        error *= (.4 + np.abs(truth) / amp)
        spikes = rng.random(len(t)) < .055
        error[spikes] += rng.normal(0, .18, int(sum(spikes)))
    observed += error
    if rep % 3 != 1:
        observed[rng.random(len(t)) < .06] = np.nan
    if rep % 4 == 3:
        i = rng.integers(len(t)//5, len(t)//2)
        observed[i:i+max(2, len(t)//24)] = np.nan
    return t * clock_ratio, observed, truth, {
        "true_model": model if category != "unsupported" else None,
        "true_k": float(k) if category != "unsupported" else None,
        "true_damping": float(c) if model == "damped" else 0. if category != "unsupported" else None,
        "amplitude_rad": amp, "noise_sigma_rad": sigma, "nominal_rate_hz": rate,
        "strength": strength, "clock_ratio_recorded_over_true": clock_ratio, "projection_x": projection,
        "n_frames": len(t), "missing": int(np.isnan(observed).sum())}


def crossed_phase_error(t, truth, pred, k):
    """Compare same-direction zero crossings inside the future, rejecting unmatched boundaries."""
    def crossings(y):
        index = np.flatnonzero(y[:-1] * y[1:] < 0)
        return [(t[i] - y[i] * (t[i+1] - t[i]) / (y[i+1]-y[i]), np.sign(y[i+1])) for i in index]

    actual, predicted = crossings(truth), crossings(pred)
    offsets = []
    for x, direction in actual:
        candidates = [abs(x-z) for z, d in predicted if d == direction]
        if candidates and min(candidates) * np.sqrt(k) < np.pi:
            offsets.append(min(candidates) * np.sqrt(k))
    return float(np.median(offsets)) if offsets else None


def least_squares_pair(t, y, fit):
    """A single shared harmonic start and identical selected equation isolate loss choice."""
    model = fit["forecast_model"]
    n = fit["split_indices"][0]
    t, y = t[:n], y[:n]
    mask = np.isfinite(y)
    seed = _harmonic_seed(t[mask], y[mask])
    scale = _noise_scale(t[mask], y[mask])
    amplitude = min(2.7, np.hypot(seed.theta0, seed.velocity0 / seed.omega))
    k0 = seed.omega**2 / (1 - amplitude**2/16)**2 if model != "linear" else seed.omega**2
    count = 4 if model == "damped" else 3
    start = np.clip([k0, seed.theta0, seed.velocity0, seed.damping][:count],
                    LOWER[:count]+1e-8, UPPER[:count]-1e-8)
    result = {}
    for loss in ("linear", "soft_l1"):
        start_time = perf_counter()
        try:
            trial = _refit(t, y, model, start, mask, scale, loss)
            result[loss] = float(trial.x[0])
        except (ValueError, RuntimeError, FloatingPointError):
            result[loss] = None
        result[loss + "_s"] = perf_counter() - start_time
    return result


def score_case(spec, cfg):
    seed, family, noise, seconds, rep, category = spec
    t, y, truth, settings = scenario(*spec)
    start = perf_counter()
    fit = analyze(t, y)
    elapsed_fit = perf_counter() - start
    start = perf_counter()
    reliability = assess(t, y, fit)
    elapsed_assessment = perf_counter()-start
    end = fit["split_indices"][1]
    p = fit["parameters"]
    model = fit["forecast_model"]
    pair = least_squares_pair(t, y, fit) if model and category == "supported" else {}
    interval = reliability["intervals"]["k"]
    # t_recorded = s*t_true, so k_true = k_recorded*s^2.
    clock_bound = ([interval[0] * cfg["clock_ratio_bounds"][0]**2,
                    interval[1] * cfg["clock_ratio_bounds"][1]**2]
                   if interval and family == "clock_error" else None)
    row = {"seed": seed, "family": family, "noise": noise, "duration_s": seconds,
           "replicate": rep, "category": category, **settings, "base_state": fit["status"],
           "state": reliability["state"], "reason": reliability["reason"], "base_selected": fit["selected_model"],
           "selected": reliability["selected_model"], "forecast_model": model,
           "admissible": ",".join(reliability["admissible_models"]),
           "k": p.get("k"), "damping": p.get("damping"), "fit_s": elapsed_fit, "assessment_s": elapsed_assessment,
           "k_relative_error": abs(p["k"]/settings["true_k"]-1) if p and settings["true_k"] else None,
           **{key: value for key,value in future_errors(truth, fit["prediction"], end).items()},
           "future_max_abs_rad": None, "future_peak_amplitude_error_rad": None, "future_phase_error_rad": None}
    if model:
        pred = np.asarray(fit["prediction"])[end:]
        actual = truth[end:]
        row.update(future_max_abs_rad=float(max(abs(pred-actual))),
                   future_peak_amplitude_error_rad=float(abs(max(abs(actual))-max(abs(pred)))),
                   future_phase_error_rad=crossed_phase_error(t[end:], actual, pred, p["k"]))
    for name in ("linear", "soft_l1"):
        point = pair.get(name)
        row[name+"_loss_k_relative_error"] = abs(point/settings["true_k"]-1) if point is not None else None
        row[name+"_loss_s"] = pair.get(name+"_s")
    for parameter in ("k","damping"):
        generating = settings["true_"+parameter]
        conditional = reliability["conditional_intervals"].get(model, {}).get(parameter)
        for method, bounds in (("hac", fit["uncertainty"][parameter]), ("jackknife", conditional),
                               ("envelope", reliability["intervals"][parameter]), 
                               ("clock_bound", clock_bound if parameter == "k" else None)):
            prefix = method + "_" + parameter
            row[prefix+"_lo"] = bounds[0] if bounds else None
            row[prefix+"_hi"] = bounds[1] if bounds else None
            row[prefix+"_covered"] = bounds[0] <= generating <= bounds[1] if bounds and generating is not None else None
    return row


def proportion(count, total):
    if not total:
        return {"count": count, "total": total, "rate": None, "wilson_95": None}
    p, z = count / total, 1.95996398454
    scale = 1 + z*z/total
    center = (p + z*z/(2*total))/scale
    radius = z / scale * np.sqrt(p*(1-p)/total + z*z/(4*total**2))
    return {"count": count, "total": total, "rate": p,
            "wilson_95": [max(0., center-radius), min(1., center+radius)]}


def distribution(values):
    x = [v for v in values if v is not None]
    return {"n": len(x), "mean": float(np.mean(x)) if x else None,
            "median": float(np.median(x)) if x else None, "p95": float(np.quantile(x,.95)) if x else None}


def interval_metrics(rows, prefix, parameter):
    eligible = [r for r in rows if r["true_"+parameter] is not None]
    key = prefix + "_" + parameter
    issued = [r for r in eligible if r[key+"_covered"] is not None]
    widths = [r[key+"_hi"]-r[key+"_lo"] for r in issued]
    successes = sum(r[key+"_covered"] for r in issued)
    return {"coverage": proportion(successes, len(issued)),
            "issuance": proportion(len(issued),len(eligible)),
            "covered_per_eligible": proportion(successes,len(eligible)),
            "width": distribution(widths),
            "relative_width": distribution(w/r["true_"+parameter] for w,r in zip(widths, issued)
                                           if r["true_"+parameter] > 0)}


def metrics(rows):
    n = len(rows)
    known = [r for r in rows if r["true_model"]]
    unsupported = [r for r in rows if r["category"]=="unsupported"]
    supported = [r for r in rows if r["category"]=="supported"]
    result = {"n": n, "states":dict(Counter(r["state"] for r in rows)),
              "k_relative_error":distribution(r["k_relative_error"] for r in rows),
              "damped_coefficient_absolute_error":distribution(abs(r["damping"]-r["true_damping"])
                  for r in rows if r["true_model"]=="damped" and r["damping"] is not None),
              "forecast_available":proportion(sum(bool(r["forecast_model"]) for r in rows),n)}
    for name in ("future_observed_rmse_rad","early_future_observed_rmse_rad","late_future_observed_rmse_rad",
                 "future_observed_mae_rad","future_max_abs_rad","future_peak_amplitude_error_rad","future_phase_error_rad",
                 "fit_s","assessment_s","linear_loss_k_relative_error","soft_l1_loss_k_relative_error",
                 "linear_loss_s","soft_l1_loss_s"):
        result[name.replace("_observed_", "_truth_")] = distribution(r[name] for r in rows)
    for prefix, selector, states, mismatch, ambiguous in (
            ("baseline","base_selected","base_state","model_mismatch","ambiguous"),
            ("v02","selected","state","unsupported_dynamics_suspected","ambiguous_models")):
        selected = [r for r in rows if r[selector]]
        correct = sum(r[selector]==r["true_model"] for r in selected)
        result[prefix] = {
            "decisions":proportion(len(selected),n), "ambiguity":proportion(sum(r[states]==ambiguous for r in rows),n),
            "correct_among_known":proportion(correct, len(known)),
            "incorrect_among_decisions":proportion(len(selected)-correct,len(selected)),
            "incorrect_among_all":proportion(len(selected)-correct,n),
            "unsupported_detection":proportion(sum(r[states]==mismatch for r in unsupported),len(unsupported)),
            "supported_false_rejection":proportion(sum(r[states]==mismatch for r in supported),len(supported))}
    result["intervals"] = {f"{method}_{p}": interval_metrics(rows,method,p) for method in
                           ("hac", "jackknife", "envelope", "clock_bound") for p in ("k","damping")
                           if method != "clock_bound" or p == "k"}
    return result


def peak_working_set_mib():
    if sys.platform == "win32":
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb",wintypes.DWORD),("faults",wintypes.DWORD),
                        *[(name,ctypes.c_size_t) for name in ("peak_ws","ws","qp","q","pp","p","page","peak_page")]]
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        handle = ctypes.WinDLL("kernel32").GetCurrentProcess
        handle.restype = wintypes.HANDLE
        query = ctypes.WinDLL("psapi").GetProcessMemoryInfo
        query.argtypes = [wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
        if not query(handle(),ctypes.byref(counters),counters.cb):
            raise OSError("Could not measure process peak working set.")
        return counters.peak_ws/2**20
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (2**20 if sys.platform=="darwin" else 1024)


def run(cfg_path, split, out, lock):
    cfg = json.loads(cfg_path.read_text(encoding="utf8"))
    sources = [Path(__file__).resolve(), *[ROOT/"physiq"/name for name in
               ("inference.py","physics.py","reliability.py","reporting.py","io.py")]]
    # reporting.py contains independent forecast metrics, but video/report development may
    # change other functions in it. Pin only the forecast metric implementation actually used.
    import hashlib
    import inspect
    signature = {str(p.relative_to(ROOT)): digest(p) for p in sources if p.name != "reporting.py"}
    signature["reporting.future_errors"] = hashlib.sha256(inspect.getsource(future_errors).encode()).hexdigest()
    signature["configuration"] = digest(cfg_path)
    if split == "locked":
        if not lock or json.loads(lock.read_text(encoding="utf8")).get("frozen_signature") != signature:
            raise ValueError("Locked evaluation requires the matching development manifest (--lock).")
    if out.exists():
        raise ValueError("Choose a new output path to preserve existing evidence.")
    out.mkdir(parents=True)
    write_json(out/"manifest.json", {"split":split, "config":cfg,"frozen_signature":signature,
               "environment":environment(), "lock_source":str(lock) if lock else None,
               "generator":"Independent analytic and RK45 trajectories with synthetic measurement errors"})
    wall, cpu = perf_counter(), process_time()
    rows = []
    for spec in jobs(cfg,split):
        rows.append(score_case(spec,cfg))
        if len(rows)%25==0:
            print(f"{len(rows)} scenarios scored",flush=True)
    write_csv(out/"cases.csv", rows)
    supported = [r for r in rows if r["category"]=="supported"]
    by_category = {k:metrics([r for r in rows if r["category"]==k])
                   for k in ("supported","unsupported","calibration")}
    per_family = {k:metrics([r for r in rows if r["family"]==k]) for k in sorted({r["family"] for r in rows})}
    by_noise = {noise:metrics([r for r in supported if r["noise"]==noise]) for noise in cfg["noise_profiles"]}
    by_duration = {s:metrics([r for r in supported if r["duration_s"]==s]) for s in cfg["duration_seconds"]}
    primary = by_category["supported"]
    coverage = primary["intervals"]["envelope_k"]
    values = {
        "accepted_k_coverage_min": coverage["coverage"]["rate"],
        "accepted_k_median_relative_interval_width_max":coverage["relative_width"]["median"],
        "supported_false_rejection_max":primary["v02"]["supported_false_rejection"]["rate"],
        "unsupported_detection_min":by_category["unsupported"]["v02"]["unsupported_detection"]["rate"],
        "supported_median_future_rmse_rad_max":primary["future_truth_rmse_rad"]["median"],
        "median_assessment_seconds_max":metrics(rows)["assessment_s"]["median"]}
    matched = [r for r in supported if r["envelope_k_covered"] is not None and r["hac_k_covered"] is not None]
    accepted = [r for r in supported if r["state"] in ("supported_model","ambiguous_models")]
    summary = {"split":split, "total":len(rows), "categories":by_category,"by_family":per_family,
               "supported_by_noise":by_noise,"supported_by_duration":by_duration,
               "supported_accepted":metrics(accepted),"matched_issued_supported":metrics(matched),
               "targets": {k: {"measured":values[k],"target":v,"met":values[k] is not None and
                          (values[k]>=v if k.endswith("_min") else values[k]<=v)} for k,v in cfg["targets"].items()},
               "resources":{"case_processing_wall_s":perf_counter()-wall,"process_cpu_s":process_time()-cpu,
                            "process_lifetime_peak_working_set_mib":peak_working_set_mib(),
                            "assessment_s":distribution(r["assessment_s"] for r in rows),
                            "original_fit_s":distribution(r["fit_s"] for r in rows)}}
    write_json(out/"summary.json", summary)
    print(json.dumps({"total":len(rows),"targets":summary["targets"],"resources":summary["resources"]},indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT/"configs/reliability_v02.json")
    parser.add_argument("--split", choices=["development","locked"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--lock", type=Path, help="Matching development manifest for a locked run")
    args = parser.parse_args()
    run(args.config,args.split,args.out,args.lock)
