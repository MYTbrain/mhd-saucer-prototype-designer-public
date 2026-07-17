"""Diameter exploration policy and readable scale classifications."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping


PROTOTYPE_RANGE = "Prototype range: 0.3-4 m"
INCLUDE_10M_REFERENCE = "Include 10 m reference"
LARGE_SCALE_RANGE = "Large-scale extrapolation: 0.3-20 m"
EXTREME_SCALE_RANGE = "Extreme extrapolation: 0.3-100 m"
CUSTOM_MAX_RANGE = "Custom max diameter"

DIAMETER_EXPLORATION_OPTIONS = (
    PROTOTYPE_RANGE,
    INCLUDE_10M_REFERENCE,
    LARGE_SCALE_RANGE,
    EXTREME_SCALE_RANGE,
    CUSTOM_MAX_RANGE,
)
DIAMETER_MILESTONES_M = (0.3, 0.5, 1.0, 2.0, 4.0, 10.0, 20.0, 50.0, 100.0)
DIAMETER_MODE_MAX_M = {
    PROTOTYPE_RANGE: 4.0,
    INCLUDE_10M_REFERENCE: 10.0,
    LARGE_SCALE_RANGE: 20.0,
    EXTREME_SCALE_RANGE: 100.0,
}


@dataclass(frozen=True)
class ScaleClassification:
    key: str
    label: str
    outside_prototype_range: bool
    extrapolation: bool


def diameter_max_for_mode(mode: str, custom_max_m: float = 4.0) -> float:
    if mode != CUSTOM_MAX_RANGE:
        return DIAMETER_MODE_MAX_M.get(mode, 4.0)
    try:
        custom = float(custom_max_m)
    except (TypeError, ValueError, OverflowError):
        return 4.0
    if not math.isfinite(custom):
        return 4.0
    return min(100.0, max(0.3, custom))


def diameter_grid_for_max(max_diameter_m: float) -> tuple[float, ...]:
    maximum = diameter_max_for_mode(CUSTOM_MAX_RANGE, max_diameter_m)
    values = [diameter for diameter in DIAMETER_MILESTONES_M if diameter <= maximum]
    if not any(
        math.isclose(value, maximum, rel_tol=1e-9, abs_tol=1e-9) for value in values
    ):
        values.append(maximum)
    return tuple(sorted(set(values)))


def diameter_grid_for_mode(mode: str, custom_max_m: float = 4.0) -> tuple[float, ...]:
    return diameter_grid_for_max(diameter_max_for_mode(mode, custom_max_m))


def classify_scale(diameter_m: object) -> ScaleClassification:
    try:
        diameter = float(diameter_m)
    except (TypeError, ValueError, OverflowError):
        diameter = float("nan")
    if not math.isfinite(diameter) or diameter <= 0:
        return ScaleClassification("unavailable", "Scale unavailable", True, True)
    if diameter < 0.3:
        return ScaleClassification("bench_coupon", "Bench / coupon", True, False)
    if diameter < 2.0:
        return ScaleClassification(
            "prototype", "Prototype / test article", False, False
        )
    if diameter <= 4.0:
        return ScaleClassification(
            "large_prototype", "Large prototype / test article", False, False
        )
    if diameter <= 10.0:
        return ScaleClassification("scaling_reference", "Scaling reference", True, True)
    if diameter <= 20.0:
        return ScaleClassification(
            "large_scale_extrapolation", "Large-scale extrapolation", True, True
        )
    return ScaleClassification(
        "extreme_extrapolation", "Extreme scaling extrapolation", True, True
    )


def scale_warning_flags(diameter_m: object) -> tuple[str, ...]:
    classification = classify_scale(diameter_m)
    if not classification.outside_prototype_range:
        return ()
    return (
        "OUTSIDE_PRIMARY_PROTOTYPE_RANGE",
        "EXTRAPOLATION_ONLY",
        "NOT_A_BUILD_RECOMMENDATION",
        "SCALING_ASSUMPTIONS_DOMINANT",
    )


def scale_keys_within_maximum(
    prototype_scales: Mapping[str, Mapping[str, object]],
    max_diameter_m: float,
) -> list[str]:
    maximum = diameter_max_for_mode(CUSTOM_MAX_RANGE, max_diameter_m)
    keys: list[str] = []
    for key, record in prototype_scales.items():
        try:
            diameter = float(record.get("diameter_m", 0.0))
        except (TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(diameter) and diameter <= maximum:
            keys.append(str(key))
    return keys
