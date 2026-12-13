"""Bounded HTTP measurements. Import the scientific engine only in the child."""

import json
import math


HEADER = "X-Physiq-Calibration"
SCALE_FIELDS = {"meters_per_pixel": "meters_per_pixel_bound",
                "reference_distance_m": "reference_distance_bound_m",
                "reference_distance_px": "reference_distance_bound_px",
                "length_m": "length_bound_m"}
ENGINE_FIELDS = {*SCALE_FIELDS, *SCALE_FIELDS.values(), "geometry", "length_source",
                 "pivot_bound_px", "position_bound_px", "clock"}
TRIAL_FIELDS = {"vertical_rad", "vertical_bound_rad", "initial_angle_rad", "initial_angle_bound_rad",
                "release_method", "gravity_reference"}


def _unique(pairs: list[tuple]) -> dict:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Repeated measurement.")
    return data


def _number(value, low=0., high=1e6):
    if type(value) not in (float, int) or not low <= value <= high:
        raise ValueError("Measurement outside the service range.")
    return value


def _reference(item):
    ref = item.get("reference")
    if not isinstance(ref, str) or not ref.strip() or len(ref) > 96 or not ref.isprintable():
        raise ValueError("Supply a short reference description.")


def parse_measurements(headers: list[str]) -> dict:
    """Reject malformed options before any upload or heavy import. Never accept a user file path."""
    if not headers:
        return {}
    if len(headers) != 1 or not headers[0].isascii() or len(headers[0]) > 4096:
        raise ValueError("Expected one bounded ASCII JSON header.")
    data = json.loads(headers[0], object_pairs_hook=_unique)
    if not isinstance(data, dict) or data.keys() - ENGINE_FIELDS - TRIAL_FIELDS:
        raise ValueError("Unsupported measurement.")
    if data.get("geometry", "unverified") not in ("unverified", "frontoparallel_assumed", "violated"):
        raise ValueError("Invalid geometry.")
    if "length_source" in data and ("length_m" not in data or data["length_source"] != "measured"):
        raise ValueError("Specify measured length in metres.")
    if "release_method" in data and data["release_method"] not in ("manual", "automatic", "other"):
        raise ValueError("Invalid release method.")
    if ("reference_distance_m" in data) != ("reference_distance_px" in data) or (
            "meters_per_pixel" in data and "reference_distance_m" in data):
        raise ValueError("Supply one complete scale reference.")
    for name, bound in SCALE_FIELDS.items():
        if name in data or bound in data:
            if _number(data.get(bound, 0)) >= _number(data.get(name), 1e-9):
                raise ValueError("The bound must keep the measurement positive.")
    for key in ("position_bound_px", "pivot_bound_px"):
        if key in data:
            _number(data[key], high=8192)
    for key in ("vertical", "initial_angle"):
        if key + "_rad" in data or key + "_bound_rad" in data:
            _number(data.get(key + "_rad"), -math.pi, math.pi)
            _number(data.get(key + "_bound_rad", 0), high=math.pi)
    if "clock" in data:
        clock = data["clock"]
        allowed = {"recorded_duration_s", "reference_duration_s", "reference", "source", "relative_bound"}
        if not isinstance(clock, dict) or clock.keys() - allowed or clock.get("source") != "independent":
            raise ValueError("Specify an independent clock.")
        _reference(clock)
        ratio = _number(clock.get("reference_duration_s"), 1e-9) / _number(clock.get("recorded_duration_s"), 1e-9)
        if not 1/64 <= ratio <= 2 or _number(clock.get("relative_bound", 0)) >= 1:
            raise ValueError("Invalid clock scale or bound.")
    if "gravity_reference" in data:
        ref = data["gravity_reference"]
        if not isinstance(ref, dict) or ref.keys() - {"reference", "bound_m_s2", "value_m_s2"}:
            raise ValueError("Invalid external gravity reference.")
        _reference(ref)
        if _number(ref.get("bound_m_s2", 0)) >= _number(ref.get("value_m_s2"), 1e-9):
            raise ValueError("Gravity bounds must be positive at both endpoints.")
    return data


def correct_vertical(rows: list[dict], vertical: float) -> None:
    """Choose the first angle branch after each gap, preserving all subsequent unwrapped changes."""
    offset = None
    for row in rows:
        theta = row["theta_rad"]
        if theta is None:
            offset = None
            continue
        if offset is None:
            offset = theta - math.remainder(theta - vertical, math.tau)
        row["theta_rad"] = theta - offset


def describe_references(rows: list[dict], fit: dict, measurements: dict) -> None:
    """Compare a supplied reference only after inference. Never use it to fit k or infer length."""
    summary = fit["calibration"]
    if "vertical_rad" in measurements:
        bound = measurements.get("vertical_bound_rad")
        for row in rows:
            image = row["image_angle_bound_rad"]
            row["vertical_and_image_bound_rad"] = (
                min(math.pi, image + bound) if image is not None and bound is not None else None)
        summary["warnings"].append("Vertical uncertainty applies to individual angles. Parameter ranges "
                                   "are conditional on the supplied vertical and projection.")
    if summary["timing"]["fallback_frames"] and "clock" in measurements:
        summary["derived"]["gravity_m_s2"] = None
        summary["warnings"].append("A duration reference cannot repair missing per-frame timestamps. "
                                   "Gravity is withheld because FPS fallback was used.")
        fit["scientific_decision"]["physical_interpretation"] = "withheld"
    reference = measurements.get("gravity_reference")
    gravity = summary["derived"]["gravity_m_s2"]
    if not reference:
        return
    summary["gravity_comparison"] = None
    if gravity is None or gravity["reference_origin"] != "measured":
        return
    value, bound = reference["value_m_s2"], reference.get("bound_m_s2")
    difference_range = None
    if gravity["range"] is not None and bound is not None:
        low, high = gravity["range"]
        difference_range = [low - value - bound, high - value + bound]
    summary["gravity_comparison"] = {
        "difference_m_s2": gravity["value"] - value, "difference_range_m_s2": difference_range,
        "interpretation": "Conditional k times measured length minus the supplied external reference. "
                          "The range combines fit, clock, length and reference limits only."}
