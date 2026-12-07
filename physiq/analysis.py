"""Scientific analysis of a timestamped series, independent of local file I/O."""

from typing import TypedDict

from .calibration import Calibration, apply_calibration, interpret_calibration, load_calibration
from .inference import analyze
from .physics import simulate
from .reliability import assess


class Decision(TypedDict):
    fit_status: str
    model_status: str
    model: str | None
    forecast_available: bool
    clock: str
    geometry: str
    physical_interpretation: str
    reason: str


def analyze_rows(rows: list[dict], metadata: dict, *, calibration: dict | Calibration | None = None,
                 fixed_model: str | None = None) -> tuple[list[dict], dict]:
    cfg = calibration if isinstance(calibration, Calibration) else load_calibration(calibration)
    rows, metrology = apply_calibration(rows, cfg, metadata)
    times = [r["time_s"] for r in rows]
    angles = [r["theta_rad"] for r in rows]
    fit = analyze(times, angles, fixed_model=fixed_model)
    reliability = assess(times, angles, fit)
    fit["reliability"] = reliability
    fit["candidate_selection_before_adequacy"] = fit["selected_model"]
    fit["candidate_status_before_adequacy"] = fit["status"]
    accepted = reliability["admissible_models"]
    if accepted and fit["forecast_model"] not in accepted:
        preferred = min(accepted, key=lambda name: fit["candidates"][name]["validation_median_abs"])
        candidate = fit["candidates"][preferred]
        fit.update(forecast_model=preferred, parameters=candidate["parameters"],
                   prediction=simulate(preferred, times, **candidate["parameters"]).tolist(),
                   uncertainty=candidate["uncertainty"], k_meaning=candidate["k_meaning"])
    fit["selected_model"] = reliability["selected_model"]
    state = reliability["state"]
    if state == "unsupported_dynamics_suspected":
        fit.update(status="model_mismatch", reason=reliability["reason"])
    elif state == "supported_model":
        fit.update(status="ok", reason=reliability["reason"])
    val_end = fit["split_indices"][1]
    camera_moved = any(r.get("camera_state") == "camera_motion" for r in rows[:val_end])
    if camera_moved:
        metrology["geometry"]["state"] = "violated"
        fit["warnings"].append("Background motion before the forecast compromises the fixed-pivot geometry.")
    summary = interpret_calibration(fit, rows, cfg, metrology)
    fit["calibration"] = summary
    fit["measurement_metadata"] = metrology
    geometry = summary["geometry"]["state"]
    clock = summary["time_state"]
    if state in ("unsupported_dynamics_suspected", "insufficient_observations", "optimization_failure"):
        interpretation = "withheld"
    elif geometry in ("violated", "suspect_radius_variation"):
        interpretation = "geometry_compromised"
    elif clock != "externally_referenced":
        interpretation = "recorded_time_scale_only"
    elif geometry != "frontoparallel_assumed":
        interpretation = "projection_unverified"
    elif state != "supported_model":
        interpretation = "hypothesis_conditional"
    else:
        interpretation = "conditional_on_reference_and_geometry"
    decision: Decision = {"fit_status": fit["candidate_status_before_adequacy"], "model_status": state,
                          "model": reliability["selected_model"], "forecast_available": bool(fit["forecast_model"]),
                          "clock": clock, "geometry": geometry, "physical_interpretation": interpretation,
                          "reason": reliability["reason"]}
    fit["scientific_decision"] = decision
    return rows, fit
