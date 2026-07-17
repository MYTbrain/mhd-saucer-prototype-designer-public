from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

import pandas as pd


RECIPE_FIELDS = (
    "design_id",
    "rank",
    "prototype_scale",
    "diameter_m",
    "scale_class",
    "scale_class_label",
    "active_area_fraction",
    "active_area_m2",
    "dry_mass_kg",
    "mass_scaling_mode",
    "test_goal",
    "calculation_mode",
    "plasma_method",
    "magnetic_system",
    "current_drive",
    "power_architecture",
    "B_T",
    "sigma_S_m",
    "delta_m",
    "eta",
    "current_path_m",
    "target_pressure_Pa",
    "pressure_Pa",
    "current_density_A_m2",
    "voltage_V",
    "current_A",
    "lift_mass_equivalent_kg",
    "b_odd_force_N",
    "total_power_kW",
    "ohmic_power_kW",
    "tethered_hover_margin_kg",
    "untethered_hover_margin_kg",
    "tethered_hover_capable",
    "untethered_hover_capable",
    "tethered_hover_gap_kg",
    "untethered_hover_gap_kg",
    "estimated_build_cost_usd",
    "cost_low_usd",
    "cost_high_usd",
    "cost_confidence",
    "cost_basis_flags",
    "hover_tier",
    "bottleneck",
    "flags",
    "authoritative_candidate_id",
    "authoritative_candidate_state",
    "authoritative_evidence_tier",
    "authoritative_reason_codes",
    "authoritative_unresolved_fields",
    "authoritative_checkout_status",
    "authoritative_force_area_m2",
    "authoritative_current_area_m2",
    "authoritative_current_path_length_m",
    "authoritative_interaction_thickness_m",
    "authoritative_current_density_low_A_m2",
    "authoritative_current_density_high_A_m2",
    "authoritative_bulk_power_low_W",
    "authoritative_bulk_power_high_W",
    "authoritative_terminal_power_low_W",
    "authoritative_terminal_power_high_W",
    "authoritative_system_power_low_W",
    "authoritative_system_power_high_W",
    "authoritative_average_power_low_W",
    "authoritative_average_power_high_W",
    "authoritative_robust_score",
    "authoritative_rank_eligible",
    "authoritative_physical_build_state",
    "authoritative_build_authorized",
    "authoritative_source_mode",
)

RECIPE_FIELD_LABELS = {
    "design_id": "Design ID",
    "rank": "Rank",
    "prototype_scale": "Prototype scale",
    "diameter_m": "Diameter (m)",
    "scale_class": "Scale class key",
    "scale_class_label": "Scale class",
    "active_area_fraction": "Active area fraction",
    "active_area_m2": "Active area (m²)",
    "dry_mass_kg": "Dry mass (kg)",
    "mass_scaling_mode": "Mass scaling",
    "test_goal": "Test goal",
    "calculation_mode": "Calculation mode",
    "plasma_method": "Plasma method",
    "magnetic_system": "Magnetic system",
    "current_drive": "Current drive",
    "power_architecture": "Power architecture",
    "B_T": "B field (T)",
    "sigma_S_m": "Conductivity σ (S/m)",
    "delta_m": "Interaction thickness δ (m)",
    "eta": "Coupling efficiency η",
    "current_path_m": "Current path (m)",
    "target_pressure_Pa": "Pressure target (Pa)",
    "pressure_Pa": "Solved pressure (Pa)",
    "current_density_A_m2": "Current density (A/m²)",
    "voltage_V": "Voltage (V)",
    "current_A": "Current (A)",
    "lift_mass_equivalent_kg": "Lift equivalent (kg)",
    "b_odd_force_N": "B-odd force, secondary diagnostic (N)",
    "total_power_kW": "Total power (kW)",
    "ohmic_power_kW": "Ohmic power (kW)",
    "tethered_hover_margin_kg": "Tethered hover margin",
    "untethered_hover_margin_kg": "Untethered hover margin",
    "tethered_hover_capable": "Tethered hover-capable",
    "untethered_hover_capable": "Untethered hover-capable",
    "tethered_hover_gap_kg": "Legacy tethered shortfall field (kg)",
    "untethered_hover_gap_kg": "Legacy untethered shortfall field (kg)",
    "estimated_build_cost_usd": "Estimated build cost (USD)",
    "cost_low_usd": "Cost range low (USD)",
    "cost_high_usd": "Cost range high (USD)",
    "cost_confidence": "Cost confidence",
    "cost_basis_flags": "Cost basis flags",
    "hover_tier": "Hover tier",
    "bottleneck": "Bottleneck",
    "flags": "Feasibility flags",
    "authoritative_candidate_id": "Authoritative candidate ID",
    "authoritative_candidate_state": "Authoritative candidate state",
    "authoritative_evidence_tier": "Authoritative evidence tier",
    "authoritative_reason_codes": "Authoritative reason codes",
    "authoritative_unresolved_fields": "Authoritative unresolved fields",
    "authoritative_checkout_status": "Provisional checkout status",
    "authoritative_force_area_m2": "Authoritative force area (m2)",
    "authoritative_current_area_m2": "Authoritative current area (m2)",
    "authoritative_current_path_length_m": "Authoritative current path (m)",
    "authoritative_interaction_thickness_m": "Authoritative interaction thickness (m)",
    "authoritative_current_density_low_A_m2": "Authoritative current density low (A/m2)",
    "authoritative_current_density_high_A_m2": "Authoritative current density high (A/m2)",
    "authoritative_bulk_power_low_W": "Authoritative bulk power low (W)",
    "authoritative_bulk_power_high_W": "Authoritative bulk power high (W)",
    "authoritative_terminal_power_low_W": "Authoritative terminal power low (W)",
    "authoritative_terminal_power_high_W": "Authoritative terminal power high (W)",
    "authoritative_system_power_low_W": "Authoritative system power low (W)",
    "authoritative_system_power_high_W": "Authoritative system power high (W)",
    "authoritative_average_power_low_W": "Authoritative average power low (W)",
    "authoritative_average_power_high_W": "Authoritative average power high (W)",
    "authoritative_robust_score": "Authoritative robust score",
    "authoritative_rank_eligible": "Authoritative rank eligible",
    "authoritative_physical_build_state": "Physical-build state",
    "authoritative_build_authorized": "Physical build authorized",
    "authoritative_source_mode": "Authoritative source mode",
}


def find_candidate_by_design_id(
    candidates: pd.DataFrame, design_id: object
) -> dict[str, Any]:
    if candidates.empty or "design_id" not in candidates:
        return {}
    selected = candidates[candidates["design_id"].astype(str) == str(design_id)].head(1)
    return selected.iloc[0].to_dict() if not selected.empty else {}


def _json_safe(value: object) -> object:
    if value is None:
        return None
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (str, int, bool)):
        return value
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    return str(value)


def candidate_recipe_payload(
    candidate: Mapping[str, object] | pd.Series,
) -> dict[str, object]:
    values = (
        candidate.to_dict() if isinstance(candidate, pd.Series) else dict(candidate)
    )
    for prefix in ("tethered", "untethered"):
        margin_key = f"{prefix}_hover_margin_kg"
        gap_key = f"{prefix}_hover_gap_kg"
        capable_key = f"{prefix}_hover_capable"
        margin = _finite(values.get(margin_key))
        gap = _finite(values.get(gap_key))
        if margin is None and gap is not None:
            margin = -gap
        if gap is None and margin is not None:
            gap = -margin
        values[margin_key] = margin
        values[gap_key] = gap
        values[capable_key] = margin is not None and margin >= 0.0
    return {field: _json_safe(values.get(field)) for field in RECIPE_FIELDS}


def candidate_recipe_display_items(
    recipe: Mapping[str, object],
) -> list[tuple[str, object]]:
    hidden_legacy_fields = {"tethered_hover_gap_kg", "untethered_hover_gap_kg"}
    items: list[tuple[str, object]] = []
    for field in RECIPE_FIELDS:
        if field in hidden_legacy_fields:
            continue
        value = recipe.get(field)
        if field in {"tethered_hover_margin_kg", "untethered_hover_margin_kg"}:
            value = _margin_text(value)
        items.append((RECIPE_FIELD_LABELS[field], value))
    return items


def _finite(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _margin_text(value: object) -> str:
    margin = _finite(value)
    if margin is None:
        return "Unavailable"
    if math.isclose(margin, 0.0, rel_tol=0.0, abs_tol=1.0e-12):
        return "0 kg: hover threshold"
    if margin > 0:
        return f"+{margin:,.3g} kg spare"
    return f"{abs(margin):,.3g} kg short"


def candidate_recipe_json(candidate: Mapping[str, object] | pd.Series) -> str:
    return json.dumps(
        candidate_recipe_payload(candidate), indent=2, sort_keys=False, allow_nan=False
    )
