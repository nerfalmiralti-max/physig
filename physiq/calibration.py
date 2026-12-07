"""Measured clock ratios, image geometry and conditional calibration sensitivities."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import asdict, dataclass, fields
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from .physics import simulate


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number.")
    return float(value)


def _positive(value: Any, name: str) -> None:
    if _number(value, name) <= 0:
        raise ValueError(f"{name} must be positive.")


def _bound(value: Any, name: str, maximum: float | None = None) -> None:
    if value is not None:
        value = _number(value, name)
        if value < 0 or maximum is not None and value >= maximum:
            raise ValueError(f"{name} must be nonnegative and keep the quantity strictly positive.")


@dataclass(frozen=True)
class ClockReference:
    recorded_duration_s: float
    reference_duration_s: float
    reference: str
    relative_bound: float | None = None
    source: str = "independent"

    def __post_init__(self):
        _positive(self.recorded_duration_s, "clock.recorded_duration_s")
        _positive(self.reference_duration_s, "clock.reference_duration_s")
        if not isinstance(self.reference, str) or not self.reference.strip():
            raise ValueError("Describe the independent timing reference or stated assumption.")
        if self.source not in ("independent", "assumed"):
            raise ValueError("clock.source must be independent or assumed.")
        _positive(self.ratio, "clock duration ratio")
        _bound(self.relative_bound, "clock.relative_bound", 1.)

    @property
    def ratio(self) -> float:
        return self.reference_duration_s / self.recorded_duration_s


@dataclass(frozen=True)
class Calibration:
    clock: ClockReference | None = None
    pivot_px: tuple[float, float] | None = None
    position_bound_px: float | None = None
    pivot_bound_px: float | None = None
    meters_per_pixel: float | None = None
    meters_per_pixel_bound: float | None = None
    reference_distance_m: float | None = None
    reference_distance_px: float | None = None
    reference_distance_bound_m: float | None = None
    reference_distance_bound_px: float | None = None
    length_m: float | None = None
    length_bound_m: float | None = None
    length_source: str = "supplied_unverified"
    gravity_m_s2: float | None = None
    gravity_bound_m_s2: float | None = None
    gravity_source: str = "supplied_unverified"
    geometry: str = "unverified"

    def __post_init__(self):
        if self.clock is not None and not isinstance(self.clock, ClockReference):
            raise ValueError("clock must contain a valid duration reference.")
        if self.pivot_px is not None:
            if not isinstance(self.pivot_px, (list, tuple)) or len(self.pivot_px) != 2:
                raise ValueError("pivot_px requires two full-resolution pixel coordinates.")
            object.__setattr__(self, "pivot_px", tuple(_number(v, "pivot_px") for v in self.pivot_px))
        if self.geometry not in ("unverified", "frontoparallel_assumed", "violated"):
            raise ValueError("geometry must be unverified, frontoparallel_assumed or violated.")
        for name in ("length_source", "gravity_source"):
            if getattr(self, name) not in ("measured", "assumed", "supplied_unverified"):
                raise ValueError(f"{name} must be measured, assumed or supplied_unverified.")
        for value, bound in (("meters_per_pixel", "meters_per_pixel_bound"),
                             ("reference_distance_m", "reference_distance_bound_m"),
                             ("reference_distance_px", "reference_distance_bound_px"),
                             ("length_m", "length_bound_m"), ("gravity_m_s2", "gravity_bound_m_s2")):
            nominal, error = getattr(self, value), getattr(self, bound)
            if error is not None and nominal is None:
                raise ValueError(f"{bound} requires {value}.")
            if nominal is not None:
                _positive(nominal, value)
                _bound(error, bound, nominal)
        for name in ("position_bound_px", "pivot_bound_px"):
            _bound(getattr(self, name), name)
        if (self.reference_distance_m is None) != (self.reference_distance_px is None):
            raise ValueError("Supply both reference_distance_m and reference_distance_px.")
        if self.reference_distance_px is not None:
            if self.meters_per_pixel is not None:
                raise ValueError("Use one image scale source: meters_per_pixel or reference distances.")
            scale = self.reference_distance_m / self.reference_distance_px
            _positive(scale, "reference distance ratio")
            object.__setattr__(self, "meters_per_pixel", scale)


def load_calibration(source: str | Path | Mapping | None = None) -> Calibration:
    if isinstance(source, (str, Path)):
        path = Path(source)
        if path.stat().st_size > 64 * 1024:
            raise ValueError("Calibration JSON exceeds 64 KiB.")
        source = json.loads(path.read_text(encoding="utf-8-sig"))
        if source is None:
            raise ValueError("Calibration JSON must contain an object.")
    if source is None:
        return Calibration()
    if not isinstance(source, Mapping):
        raise ValueError("Calibration JSON must contain an object.")
    data = dict(source)
    unknown = data.keys() - {field.name for field in fields(Calibration)}
    if unknown:
        raise ValueError(f"Unknown calibration fields: {sorted(unknown)}.")
    try:
        if data.get("clock") is not None:
            data["clock"] = ClockReference(**data["clock"])
        return Calibration(**data)
    except TypeError as exc:
        raise ValueError(f"Invalid calibration configuration: {exc}") from exc


def _raw_summary(rows: Sequence[dict], key: str) -> dict:
    data = np.array([row.get(key) for row in rows], dtype=float)
    finite = np.isfinite(data)
    steps = np.diff(data[finite])
    return {"available": int(finite.sum()), "missing": int((~finite).sum()),
            "duplicates": int(np.sum(steps == 0)), "backward_steps": int(np.sum(steps < 0))}


def _timing(rows: Sequence[dict], times: np.ndarray, metadata: Mapping) -> dict:
    delta = np.diff(times)
    median = float(np.median(delta)) if len(delta) else None
    fps = metadata.get("fps")
    counts = Counter(row.get("time_source", "supplied_timestamp") for row in rows)
    p10, p90 = np.percentile(delta, [10, 90]) if len(delta) else (None, None)
    indices = [row["frame_index"] for row in rows if row.get("frame_index") is not None]
    index_steps = np.diff(indices)
    return {"decoder_timestamp_ms": _raw_summary(rows, "decoder_timestamp_ms"),
            "decoder_pts_fps_ticks": _raw_summary(rows, "decoder_pts_fps_ticks"),
            "source_counts": dict(counts), "fallback_frames": counts["fps_approximation"],
            "nominal_fps": fps, "median_recorded_dt_s": median,
            "p10_recorded_dt_s": p10, "p90_recorded_dt_s": p90,
            "normalized_gap_steps": int(sum(delta > 1.5*median)) if median else 0,
            "frame_index_skipped": int(np.maximum(index_steps - 1, 0).sum()),
            "nominal_fps_inconsistent": bool(abs(1/(median*fps) - 1) > .10)
            if median and fps and fps > 0 else None,
            "interval_variation_flag": bool((p90-p10)/median > .1) if median else None,
            "interpretation": "Gaps can reflect variable sampling or loss. Decode indices count emitted frames."}


def _scale_range(cfg: Calibration) -> list[float] | None:
    if cfg.reference_distance_m is not None:
        dm, dp = cfg.reference_distance_bound_m, cfg.reference_distance_bound_px
        if dm is None or dp is None:
            return None
        return [(cfg.reference_distance_m-dm) / (cfg.reference_distance_px+dp),
                (cfg.reference_distance_m+dm) / (cfg.reference_distance_px-dp)]
    if cfg.meters_per_pixel_bound is not None:
        return [cfg.meters_per_pixel-cfg.meters_per_pixel_bound,
                cfg.meters_per_pixel+cfg.meters_per_pixel_bound]
    return None


def _angle_bound(radius: float, displacement: float | None) -> float | None:
    # Tangent to the uncertainty disk from the nominal pivot.
    return math.asin(displacement/radius) if displacement is not None and radius > displacement else None


def _coordinate_range(value: float, displacement: float, scale: list[float]) -> tuple[float, float]:
    endpoints = [factor*(value+offset) for factor in scale for offset in (-displacement, displacement)]
    return min(endpoints), max(endpoints)


def apply_calibration(rows: Sequence[dict], cfg: Calibration,
                      metadata: Mapping | None = None) -> tuple[list[dict], dict]:
    """Preserve acquisition fields; apply a positive elapsed-time scale and report image geometry."""
    metadata = metadata or {}
    times = np.array([r["time_s"] for r in rows], dtype=float)
    if not len(times) or not np.isfinite(times).all() or np.any(np.diff(times) <= 0):
        raise ValueError("Supply finite strictly increasing normalized timestamps in seconds.")
    timing = _timing(rows, times, metadata)
    clock = cfg.clock
    calibrated_times = (times-times[0])*clock.ratio if clock else times
    if not np.isfinite(calibrated_times).all() or np.any(np.diff(calibrated_times) <= 0):
        raise ValueError("Clock calibration gives non-finite or indistinguishable timestamps.")
    pivot = metadata.get("pivot_px") if metadata.get("pivot_px") is not None else cfg.pivot_px
    scale = cfg.meters_per_pixel if cfg.meters_per_pixel is not None else metadata.get("meters_per_pixel")
    scale_range = _scale_range(cfg)
    displacement = (cfg.position_bound_px+cfg.pivot_bound_px
                    if cfg.position_bound_px is not None and cfg.pivot_bound_px is not None else None)
    converted, radii = [], []
    train_end = int(.6*len(rows))
    for i, source in enumerate(rows):
        row = dict(source)
        row.update(recorded_time_s=float(times[i]), time_s=float(calibrated_times[i]),
                   pivot_angle_bound_rad=None, position_angle_bound_rad=None, image_angle_bound_rad=None,
                   x_m_low=None, x_m_high=None, y_m_low=None, y_m_high=None)
        if "x_px" in row:
            for key in ("radius_px", "x_m", "y_m"):
                row.setdefault(key, None)
        if pivot is not None and row.get("x_px") is not None and row.get("y_px") is not None:
            x, y = row["x_px"]-pivot[0], row["y_px"]-pivot[1]
            radius = math.hypot(x, y)
            row["radius_px"] = radius
            if i < train_end:
                radii.append(radius)
            row["pivot_angle_bound_rad"] = _angle_bound(radius, cfg.pivot_bound_px)
            row["position_angle_bound_rad"] = _angle_bound(radius, cfg.position_bound_px)
            row["image_angle_bound_rad"] = _angle_bound(radius, displacement)
            if scale is not None:
                row.update(x_m=x*scale, y_m=y*scale)
            if scale_range and displacement is not None:
                row["x_m_low"], row["x_m_high"] = _coordinate_range(x, displacement, scale_range)
                row["y_m_low"], row["y_m_high"] = _coordinate_range(y, displacement, scale_range)
        converted.append(row)
    span = None
    if len(radii) >= 5 and np.median(radii) > 0:
        p10, p50, p90 = np.percentile(radii, [10, 50, 90])
        span = float((p90-p10)/p50)
    time_state = ("temporal_calibration_unverified" if clock is None else
                  "externally_referenced" if clock.source == "independent" else "clock_scale_assumed")
    geometry_state = cfg.geometry
    if geometry_state != "violated" and span is not None and span > .12:
        geometry_state = "suspect_radius_variation"
    warnings = []
    if time_state != "externally_referenced":
        warnings.append("Absolute frequency, damping and restoring coefficients depend on an unverified clock.")
    if geometry_state != "frontoparallel_assumed":
        warnings.append("Physical angles require a stationary, level camera normal to the swing plane.")
    if timing["normalized_gap_steps"] or timing["nominal_fps_inconsistent"]:
        warnings.append("The selected time steps contain a gap or disagree with nominal FPS. Inspect raw timestamps.")
    calibration_meta = {
        "time_state": time_state, "clock": asdict(clock) if clock else None,
        "physical_seconds_per_recorded_second": clock.ratio if clock else None, "timing": timing,
        "geometry": {"state": geometry_state, "declared_assumption": cfg.geometry,
                     "pivot_px": list(pivot) if pivot is not None else None,
                     "training_radius_count": len(radii), "training_relative_p90_p10_span": span,
                     "smoothing_observations": metadata.get("smoothing_window", 1)},
        "spatial": {"meters_per_pixel": scale, "scale_range_m_per_px": scale_range,
                    "input_length_m": cfg.length_m, "input_length_origin": cfg.length_source,
                    "input_gravity_m_s2": cfg.gravity_m_s2, "input_gravity_origin": cfg.gravity_source},
        "warnings": warnings}
    return converted, calibration_meta


def _scaled_interval(interval: Sequence[float], bound: float, exponent: int) -> list[float]:
    values = [end / factor**exponent for end in interval for factor in (1-bound, 1+bound)]
    return [min(values), max(values)]


def _fixed_time_forecast(fit: dict, rows: Sequence[dict], bound: float) -> dict:
    elapsed = np.array([r["time_s"] for r in rows]) - rows[0]["time_s"]
    future = elapsed[fit["split_indices"][1]:]
    if not len(future):
        return {"state": "no_future_horizon"}
    pars = fit["parameters"]
    # Avoid a many-cycle extrapolation if a near-unit lower clock bound is supplied.
    if future[-1] * max(math.sqrt(pars["k"]), abs(pars["damping"])) / (1-bound) > 10000:
        return {"state": "outside_integration_budget"}
    def at(factor: float) -> np.ndarray:
        times, inverse = np.unique(np.r_[0., future/factor], return_inverse=True)
        return simulate(fit["forecast_model"], times, **pars)[inverse[1:]]
    center, low, high = at(1.), at(1-bound), at(1+bound)
    return {"state": "two_clock_endpoint_scenarios", "future_points": len(future),
            "max_endpoint_shift_rad": float(np.max(np.abs(np.r_[low-center, high-center]))),
            "at_last_elapsed_s": float(future[-1]), "last_nominal_rad": float(center[-1]),
            "last_low_clock_rad": float(low[-1]), "last_high_clock_rad": float(high[-1])}


def _coordinate_sensitivity(fit: dict, rows: Sequence[dict], cfg: Calibration, metadata: dict) -> dict:
    """Directional refits of a coherent localization error with fixed acceptance and clock."""
    from .inference import analyze

    geometry = metadata["geometry"]
    pivot = geometry["pivot_px"]
    amounts = [v for v in (cfg.pivot_bound_px, cfg.position_bound_px) if v is not None]
    limit = fit["split_indices"][1]
    if (not amounts or not max(amounts) or pivot is None or
            not any(r.get("x_px") is not None for r in rows[:limit])):
        return {"state": "unavailable", "scenarios": []}
    # An image translation of the bob and an opposite pivot error are equivalent in atan2.
    delta = sum(amounts)
    window = int(geometry["smoothing_observations"])
    times = [r["time_s"] for r in rows]
    records = []
    for dx, dy in [(delta, 0.), (-delta, 0.), (0., delta), (0., -delta)]:
        shifts: deque[float] = deque(maxlen=window)
        angles = []
        for idx, row in enumerate(rows):
            if idx >= limit or any(row.get(key) is None for key in ("theta_rad", "x_px", "y_px")):
                shifts.clear()
                angles.append(None)
                continue
            x, y = row["x_px"]-pivot[0], row["y_px"]-pivot[1]
            if math.hypot(x+dx, y+dy) < 1:
                angles.append(None)
                shifts.clear()
                continue
            shifts.append(math.remainder(math.atan2(x+dx, y+dy)-math.atan2(x, y), 2*math.pi))
            angles.append(row["theta_rad"] + sum(shifts)/len(shifts))
        candidate = analyze(times, angles, fixed_model=fit["forecast_model"])
        shift = None
        if candidate["forecast_model"] and limit < len(rows):
            diff = np.subtract(candidate["prediction"][limit:], fit["prediction"][limit:])
            shift = float(np.max(np.abs(diff)))
        records.append({"relative_center_shift_px": [dx, dy], "status": candidate["status"],
                        "k": candidate["parameters"].get("k"), "damping": candidate["parameters"].get("damping"),
                        "max_future_shift_rad": shift})
    return {"state": "four_directional_refits", "net_displacement_px": delta,
            "position_bound_px": cfg.position_bound_px, "pivot_bound_px": cfg.pivot_bound_px,
            "interpretation": "Coherent translations with fixed acceptance and forecast model. Independent frame errors and arbitrary directions can have different effects.",
            "scenarios": records}


def interpret_calibration(fit: dict, rows: Sequence[dict], cfg: Calibration, metadata: dict) -> dict:
    """Add physics interpretation without tuning fits or accessing future angle labels."""
    model, pars = fit["forecast_model"], fit["parameters"]
    derived = {"gravity_m_s2": None, "length_m": None}
    config = asdict(cfg)
    if cfg.reference_distance_px is not None:
        # The resolved scale lives in spatial metadata. Preserve the original source for replay.
        del config["meters_per_pixel"]
    report = {**metadata, "configuration": config, "conditional_on_model": model,
              "derived": derived, "clock_sensitivity": {"state": "unknown_clock_bound"},
              "coordinate_sensitivity": {"state": "unavailable", "scenarios": []},
              "parameter_state": "no_identified_fit",
              "uncertainty_scope": "User bounds are deterministic. Image projection error and framewise localization distributions are unknown."}
    if not model or not pars:
        return report
    model_suspect = fit.get("reliability", {}).get("state") == "unsupported_dynamics_suspected"
    if model_suspect:
        report["parameter_state"] = "unsupported_dynamics_suspected"
        return report
    clock_verified = metadata["time_state"] == "externally_referenced"
    report["parameter_state"] = "externally_timed_model_coefficients" if clock_verified else "scale_dependent_estimate"
    report["natural_frequency_rad_s"] = math.sqrt(pars["k"])
    intervals = fit["uncertainty"]
    reliability = fit.get("reliability", {})
    improved = (reliability.get("conditional_intervals") or {}).get(model)
    if improved is None and fit["status"] == "ok":
        improved = reliability.get("intervals")
    if improved is not None:
        intervals = improved
    b = cfg.clock.relative_bound if cfg.clock is not None else None
    k_range = None
    if b is not None:
        point_ranges = {key: _scaled_interval([pars[key]], b, exp)
                        for key, exp in (("k", 2), ("damping", 1), ("velocity0", 1))}
        point_ranges["natural_frequency_rad_s"] = [math.sqrt(v) for v in point_ranges["k"]]
        statistical = {key: _scaled_interval(intervals[key], b, exp) if intervals.get(key) is not None else None
                       for key, exp in (("k", 2), ("damping", 1))}
        k_range = statistical["k"]
        report["clock_sensitivity"] = {"state": "bounded_clock_ratio", "relative_bound": b,
            "point_ranges": point_ranges, "conditional_interval_envelopes": statistical,
            "fixed_elapsed_forecast": _fixed_time_forecast(fit, rows, b),
            "same_recorded_frame_angle_shift_rad": 0.,
            "interpretation": "Same-frame invariance is analytical for a fixed equation and unconstrained rescaling. Fixed elapsed predictions are endpoint scenarios, not confidence limits."}
    report["coordinate_sensitivity"] = _coordinate_sensitivity(fit, rows, cfg, metadata)
    if not (clock_verified and fit["status"] == "ok" and model in {"ideal", "damped"}
            and metadata["geometry"]["state"] == "frontoparallel_assumed"):
        return report
    # Products/quotients of positive intervals. Unspecified component bounds stay unknown.
    for name, nominal, bound, source in (
        ("gravity_m_s2", cfg.length_m, cfg.length_bound_m, cfg.length_source),
        ("length_m", cfg.gravity_m_s2, cfg.gravity_bound_m_s2, cfg.gravity_source),
    ):
        if nominal is None or source == "supplied_unverified":
            continue
        product = name == "gravity_m_s2"
        envelope = None
        if bound is not None and k_range is not None and k_range[0] > 0:
            low, high = nominal - bound, nominal + bound
            envelope = [k_range[0]*low, k_range[1]*high] if product else [low/k_range[1], high/k_range[0]]
        derived[name] = {"value": pars["k"]*nominal if product else nominal/pars["k"],
                         "range": envelope, "reference_origin": source,
                         "interpretation": "Conditional on the point-pendulum model, external reference and assumed geometry. Range combines fit, clock and reference only."}
    return report
