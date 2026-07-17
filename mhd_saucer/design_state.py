"""Pure helpers for canonical current-design state and cache identity."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any


CURRENT_DESIGN_SIGNATURE_KEYS = (
    "diameter",
    "active_fraction",
    "dry_mass",
    "instrumentation_mass",
    "plasma_mass",
    "current_drive_mass",
    "margin_fraction",
    "target_pressure",
    "entered_current_density",
    "entered_total_current",
    "B",
    "sigma",
    "delta",
    "eta",
    "current_path",
    "duration",
    "specific_energy",
    "specific_power",
    "electronics_specific_power",
    "tether_length",
    "tether_resistance",
    "tether_linear_mass",
    "tether_supported_fraction",
    "force_noise",
    "emi_penalty",
    "max_current_density",
    "max_current",
    "max_voltage",
    "max_ohmic_power",
    "max_total_power",
    "max_gross_mass",
    "calculation_mode",
    "power_key",
    "plasma_key",
    "magnetic_key",
    "current_key",
    "test_goal_key",
    "optimization_target",
    "mass_scaling_mode",
    "diameter_exploration_range",
    "custom_max_diameter_m",
    "use_log_diameter_axis",
)

LIVE_CANDIDATE_FIELD_MAP = {
    "diameter_m": "diameter",
    "active_area_fraction": "active_fraction",
    "dry_mass_kg": "dry_mass",
    "instrumentation_mass_kg": "instrumentation_mass",
    "plasma_system_mass_kg": "plasma_mass",
    "current_drive_mass_kg": "current_drive_mass",
    "target_pressure_Pa": "target_pressure",
    "B_T": "B",
    "sigma_S_m": "sigma",
    "delta_m": "delta",
    "eta": "eta",
    "current_path_m": "current_path",
    "duration_s": "duration",
}


def _hashable(value: Any) -> Any:
    if isinstance(value, Mapping):
        return tuple(sorted((str(key), _hashable(item)) for key, item in value.items()))
    if isinstance(value, (list, tuple, set)):
        return tuple(_hashable(item) for item in value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return str(value)
        return round(value, 12)
    return value


def current_design_signature(
    values: Mapping[str, object],
) -> tuple[tuple[str, object], ...]:
    return tuple(
        (key, _hashable(values.get(key))) for key in CURRENT_DESIGN_SIGNATURE_KEYS
    )


def candidate_live_control_values(candidate: Mapping[str, object]) -> dict[str, object]:
    controls: dict[str, object] = {}
    for candidate_key, canonical_key in LIVE_CANDIDATE_FIELD_MAP.items():
        value = candidate.get(candidate_key)
        try:
            numeric = float(value)
        except (TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(numeric):
            controls[canonical_key] = numeric
    return controls


def candidate_differs_from_live(
    candidate: Mapping[str, object],
    live_values: Mapping[str, object],
    *,
    rel_tol: float = 1e-9,
) -> bool:
    compared = False
    for candidate_key, canonical_key in LIVE_CANDIDATE_FIELD_MAP.items():
        if candidate_key not in candidate or canonical_key not in live_values:
            continue
        try:
            candidate_value = float(candidate[candidate_key])
            live_value = float(live_values[canonical_key])
        except (TypeError, ValueError, OverflowError):
            continue
        if not math.isfinite(candidate_value) or not math.isfinite(live_value):
            continue
        compared = True
        if not math.isclose(
            candidate_value, live_value, rel_tol=rel_tol, abs_tol=rel_tol
        ):
            return True
    return not compared
