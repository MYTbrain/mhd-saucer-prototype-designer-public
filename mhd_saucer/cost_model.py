from __future__ import annotations

import math
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
import yaml


COST_ASSUMPTIONS_PATH = (
    Path(__file__).resolve().parents[1] / "presets" / "cost_assumptions.yaml"
)
COST_MODEL_MODE_LABELS = {
    "rough_default_estimates": "Rough default estimates",
    "optimistic_surplus_build": "Optimistic / surplus build",
    "conservative_custom_fabrication": "Conservative / custom fabrication",
    "disabled": "Disable cost model",
}
COST_REQUIRED_FIELDS = (
    "estimated_build_cost_usd",
    "cost_low_usd",
    "cost_high_usd",
    "cost_confidence",
    "cost_basis_flags",
    "cost_per_lift_kg",
    "lift_kg_per_1000_usd",
)


@lru_cache(maxsize=1)
def load_cost_assumptions(path: Path = COST_ASSUMPTIONS_PATH) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    return dict(payload.get("cost_assumptions", {}))


def _finite_nonnegative(value: object, fallback: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return float(fallback)
    if not math.isfinite(number) or number < 0:
        return float(fallback)
    return number


def _candidate_text(
    candidate: Mapping[str, object], key: str, fallback: str = "current"
) -> str:
    value = str(candidate.get(key, fallback) or fallback).strip()
    return value or fallback


def _disabled_cost_result() -> dict[str, object]:
    return {
        "estimated_build_cost_usd": float("nan"),
        "cost_low_usd": float("nan"),
        "cost_high_usd": float("nan"),
        "cost_confidence": "disabled",
        "cost_basis_flags": "COST_MODEL_DISABLED",
        "cost_per_lift_kg": float("nan"),
        "lift_kg_per_dollar": float("nan"),
        "lift_kg_per_1000_usd": float("nan"),
        "power_kW_per_1000_usd": float("nan"),
        "cost_structure_usd": float("nan"),
        "cost_field_system_usd": float("nan"),
        "cost_power_system_usd": float("nan"),
        "cost_electrodes_drive_usd": float("nan"),
        "cost_plasma_system_usd": float("nan"),
        "cost_instrumentation_usd": float("nan"),
        "cost_thermal_cryogenic_usd": float("nan"),
        "cost_tether_external_usd": float("nan"),
        "cost_contingency_usd": float("nan"),
    }


def estimate_candidate_cost(
    candidate: Mapping[str, object],
    *,
    mode: str = "rough_default_estimates",
    contingency_factor: float | None = None,
    surplus_discount_factor: float = 1.0,
    custom_fabrication_multiplier: float = 1.0,
    assumptions: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Estimate rough build cost for relative candidate comparison, not procurement."""
    if mode == "disabled":
        return _disabled_cost_result()

    configured = dict(assumptions or load_cost_assumptions())
    base = dict(configured.get("base", {}))
    modes = dict(configured.get("modes", {}))
    mode_values = dict(modes.get(mode, modes.get("rough_default_estimates", {})))

    dry_mass = _finite_nonnegative(candidate.get("dry_mass_kg"))
    diameter_m = _finite_nonnegative(candidate.get("diameter_m"))
    field_mass = _finite_nonnegative(
        candidate.get("field_system_mass_kg", candidate.get("field_mass_kg"))
    )
    current_drive_mass = _finite_nonnegative(candidate.get("current_drive_mass_kg"))
    instrumentation_mass = _finite_nonnegative(candidate.get("instrumentation_mass_kg"))
    thermal_mass = _finite_nonnegative(candidate.get("thermal_mass_kg"))
    onboard_power_mass = _finite_nonnegative(candidate.get("onboard_power_mass_kg"))
    active_area = _finite_nonnegative(candidate.get("active_area_m2"))
    total_power_kW = _finite_nonnegative(candidate.get("total_power_kW"))
    duration_s = _finite_nonnegative(candidate.get("duration_s"), 5.0)
    tether_length_m = _finite_nonnegative(candidate.get("tether_length_m"), 3.0)
    lift_kg = _finite_nonnegative(candidate.get("lift_mass_equivalent_kg"))

    magnetic_system = _candidate_text(candidate, "magnetic_system")
    current_drive = _candidate_text(candidate, "current_drive")
    plasma_method = _candidate_text(candidate, "plasma_method")
    power_architecture = _candidate_text(candidate, "power_architecture")
    flags_text = str(candidate.get("flags", "") or "")
    idealized = (
        bool(candidate.get("idealized_used", False))
        or "ideal" in magnetic_system
        or "ideal" in current_drive
        or "ideal" in plasma_method
    )
    idealized = idealized or "IDEALIZED" in flags_text.upper()

    fabrication = _finite_nonnegative(custom_fabrication_multiplier, 1.0)
    discount = min(max(_finite_nonnegative(surplus_discount_factor, 1.0), 0.05), 1.5)
    structure_cost = (
        dry_mass
        * _finite_nonnegative(base.get("dry_structure_cost_per_kg_usd"), 180.0)
        * _finite_nonnegative(base.get("fabrication_multiplier"), 2.0)
        * fabrication
    )

    basis_flags = ["ROUGH_ORDER_OF_MAGNITUDE"]
    if diameter_m > 4.0:
        basis_flags.append("LARGE_SCALE_COST_EXTRAPOLATION")
    generic_field_rate = _finite_nonnegative(
        base.get("generic_field_system_cost_per_kg_usd"), 300.0
    )
    if magnetic_system == "ndfeb_halbach":
        field_cost = (
            field_mass
            * _finite_nonnegative(base.get("ndfeb_magnet_cost_per_kg_usd"), 120.0)
            * fabrication
        )
    elif magnetic_system == "resistive_coil":
        field_cost = field_mass * _finite_nonnegative(
            base.get("copper_coil_cost_per_kg_usd"), 35.0
        )
        field_cost *= (
            _finite_nonnegative(base.get("resistive_coil_fabrication_multiplier"), 3.0)
            * fabrication
        )
    elif magnetic_system == "pulsed_copper_coil":
        field_cost = field_mass * _finite_nonnegative(
            base.get("copper_coil_cost_per_kg_usd"), 35.0
        )
        field_cost *= (
            _finite_nonnegative(base.get("pulsed_copper_coil_multiplier"), 6.0)
            * fabrication
        )
        basis_flags.append("PULSED_POWER_COST_PROXY")
    elif magnetic_system == "hts_superconducting":
        field_cost = field_mass * _finite_nonnegative(
            base.get("hts_rebco_proxy_cost_per_kg_usd"), 6000.0
        )
        basis_flags.append("HTS_COST_PROXY")
    elif "ideal" in magnetic_system:
        field_cost = _finite_nonnegative(
            base.get("idealized_placeholder_cost_usd"), 10000.0
        )
    else:
        field_cost = field_mass * generic_field_rate * fabrication
        basis_flags.append("GENERIC_FIELD_COST_PROXY")

    electrode_cost = _finite_nonnegative(
        base.get("electrode_channel_base_cost_usd"), 6000.0
    )
    electrode_cost += active_area * _finite_nonnegative(
        base.get("electrode_channel_cost_per_m2_usd"), 9000.0
    )
    if current_drive == "segmented_electrodes":
        electrode_cost *= _finite_nonnegative(
            base.get("segmented_electrode_multiplier"), 1.8
        )
    elif current_drive == "inductive_drive":
        electrode_cost *= _finite_nonnegative(
            base.get("inductive_drive_multiplier"), 2.5
        )
    electrode_cost += current_drive_mass * 600.0
    electrode_cost *= fabrication

    plasma_costs = dict(base.get("plasma_system_base_cost_usd", {}))
    plasma_cost = _finite_nonnegative(
        plasma_costs.get(plasma_method, plasma_costs.get("current", 20000.0))
    )

    power_electronics_cost = total_power_kW * _finite_nonnegative(
        base.get("power_electronics_cost_per_kW_usd"), 300.0
    )
    tether_external_cost = 0.0
    source_cost = 0.0
    if power_architecture.startswith("tethered"):
        tether_external_cost = total_power_kW * _finite_nonnegative(
            base.get("external_supply_cost_per_kW_usd"), 180.0
        )
        tether_external_cost += tether_length_m * _finite_nonnegative(
            base.get("tether_cable_cost_per_m_usd"), 180.0
        )
        basis_flags.append("EXTERNAL_POWER_COST_INCLUDED")
    elif power_architecture == "hybrid_tether_capacitor":
        tether_external_cost = total_power_kW * _finite_nonnegative(
            base.get("external_supply_cost_per_kW_usd"), 180.0
        )
        tether_external_cost += tether_length_m * _finite_nonnegative(
            base.get("tether_cable_cost_per_m_usd"), 180.0
        )
        pulse_energy_kJ = total_power_kW * max(duration_s, 0.001)
        source_cost = pulse_energy_kJ * _finite_nonnegative(
            base.get("pulsed_capacitor_cost_per_kJ_usd"), 120.0
        )
        basis_flags.extend(["EXTERNAL_POWER_COST_INCLUDED", "PULSED_POWER_COST_PROXY"])
    elif power_architecture == "onboard_battery":
        source_cost = onboard_power_mass * _finite_nonnegative(
            base.get("battery_system_cost_per_kg_usd"), 500.0
        )
    elif power_architecture in {"onboard_pulse", "hybrid_tether_capacitor"}:
        pulse_energy_kJ = total_power_kW * max(duration_s, 0.001)
        source_cost = pulse_energy_kJ * _finite_nonnegative(
            base.get("pulsed_capacitor_cost_per_kJ_usd"), 120.0
        )
        basis_flags.append("PULSED_POWER_COST_PROXY")
    elif "ideal" in power_architecture:
        source_cost = _finite_nonnegative(
            base.get("idealized_placeholder_cost_usd"), 10000.0
        )
    power_system_cost = power_electronics_cost + source_cost

    instrumentation_cost = _finite_nonnegative(
        base.get("instrumentation_control_base_cost_usd"), 18000.0
    )
    instrumentation_cost += instrumentation_mass * _finite_nonnegative(
        base.get("instrumentation_cost_per_kg_usd"), 1200.0
    )
    thermal_cryogenic_cost = thermal_mass * _finite_nonnegative(
        base.get("thermal_support_cost_per_kg_usd"), 900.0
    )
    if magnetic_system == "hts_superconducting":
        thermal_cryogenic_cost += _finite_nonnegative(
            base.get("cryogenic_support_base_cost_usd"), 85000.0
        )
        thermal_cryogenic_cost += field_mass * _finite_nonnegative(
            base.get("cryogenic_support_cost_per_kg_usd"), 1800.0
        )

    if idealized:
        basis_flags.append("IDEALIZED_COST")
    subtotal = sum(
        [
            structure_cost,
            field_cost,
            power_system_cost,
            electrode_cost,
            plasma_cost,
            instrumentation_cost,
            thermal_cryogenic_cost,
            tether_external_cost,
        ]
    )
    mode_multiplier = _finite_nonnegative(mode_values.get("mode_multiplier"), 1.0)
    adjusted_subtotal = subtotal * mode_multiplier * discount
    contingency = (
        _finite_nonnegative(contingency_factor, 1.3)
        if contingency_factor is not None
        else 1.3
    )
    contingency_cost = adjusted_subtotal * max(0.0, contingency - 1.0)
    estimated_cost = adjusted_subtotal + contingency_cost
    low_cost = estimated_cost * _finite_nonnegative(
        mode_values.get("low_range_multiplier"), 0.55
    )
    high_cost = estimated_cost * _finite_nonnegative(
        mode_values.get("high_range_multiplier"), 1.9
    )

    confidence = str(mode_values.get("confidence", "low"))
    if idealized or diameter_m > 4.0:
        confidence = "very low" if diameter_m > 4.0 else "low"
    cost_per_lift = (
        estimated_cost / lift_kg if estimated_cost > 0 and lift_kg > 0 else float("nan")
    )
    lift_per_dollar = (
        lift_kg / estimated_cost
        if estimated_cost > 0 and lift_kg >= 0
        else float("nan")
    )
    lift_per_1000 = (
        lift_per_dollar * 1000.0 if math.isfinite(lift_per_dollar) else float("nan")
    )
    power_per_1000 = (
        total_power_kW / (estimated_cost / 1000.0)
        if estimated_cost > 0
        else float("nan")
    )
    return {
        "estimated_build_cost_usd": max(0.0, estimated_cost),
        "cost_low_usd": max(0.0, low_cost),
        "cost_high_usd": max(0.0, high_cost),
        "cost_confidence": confidence,
        "cost_basis_flags": ", ".join(dict.fromkeys(basis_flags)),
        "cost_per_lift_kg": cost_per_lift,
        "lift_kg_per_dollar": lift_per_dollar,
        "lift_kg_per_1000_usd": lift_per_1000,
        "power_kW_per_1000_usd": power_per_1000,
        "cost_structure_usd": structure_cost * mode_multiplier * discount,
        "cost_field_system_usd": field_cost * mode_multiplier * discount,
        "cost_power_system_usd": power_system_cost * mode_multiplier * discount,
        "cost_electrodes_drive_usd": electrode_cost * mode_multiplier * discount,
        "cost_plasma_system_usd": plasma_cost * mode_multiplier * discount,
        "cost_instrumentation_usd": instrumentation_cost * mode_multiplier * discount,
        "cost_thermal_cryogenic_usd": thermal_cryogenic_cost
        * mode_multiplier
        * discount,
        "cost_tether_external_usd": tether_external_cost * mode_multiplier * discount,
        "cost_contingency_usd": contingency_cost,
    }


def apply_cost_model_to_candidates(
    candidates: pd.DataFrame,
    *,
    mode: str = "rough_default_estimates",
    contingency_factor: float | None = None,
    surplus_discount_factor: float = 1.0,
    custom_fabrication_multiplier: float = 1.0,
    assumptions: Mapping[str, object] | None = None,
) -> pd.DataFrame:
    if candidates.empty:
        result = candidates.copy()
        for field in COST_REQUIRED_FIELDS:
            result[field] = pd.Series(
                dtype=object
                if field in {"cost_confidence", "cost_basis_flags"}
                else float
            )
        return result
    estimates = [
        estimate_candidate_cost(
            row,
            mode=mode,
            contingency_factor=contingency_factor,
            surplus_discount_factor=surplus_discount_factor,
            custom_fabrication_multiplier=custom_fabrication_multiplier,
            assumptions=assumptions,
        )
        for row in candidates.to_dict(orient="records")
    ]
    result = candidates.copy()
    estimate_df = pd.DataFrame(estimates, index=result.index)
    for column in estimate_df:
        result[column] = estimate_df[column]
    return result


def cost_breakdown_rows(candidate: Mapping[str, object]) -> pd.DataFrame:
    fields = {
        "Structure / fabrication": "cost_structure_usd",
        "Field system": "cost_field_system_usd",
        "Power electronics / source": "cost_power_system_usd",
        "Electrodes / current drive": "cost_electrodes_drive_usd",
        "Plasma / seed system": "cost_plasma_system_usd",
        "Instrumentation / controls": "cost_instrumentation_usd",
        "Thermal / cryogenic": "cost_thermal_cryogenic_usd",
        "Tether / external supply": "cost_tether_external_usd",
        "Contingency": "cost_contingency_usd",
    }
    return pd.DataFrame(
        [
            {"component": label, "cost_usd": _finite_nonnegative(candidate.get(field))}
            for label, field in fields.items()
        ]
    )
